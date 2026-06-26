"""pending 消息 → order_lines / 取消软删（规则优先，LLM 兜底）。"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analyzer.cancel import (
    CancelIntent,
    apply_cancel,
    is_cancel_message,
    is_modify_message,
    parse_cancel,
    parse_mixed_cancel_reorder,
    parse_modify,
)
from analyzer.llm import analyze_message, is_llm_enabled
from analyzer.prefilter import is_plausible_order_line, should_analyze_with_llm
from analyzer.quantity import coerce_to_catalog_unit, normalize_unit, store_quantity
from analyzer.text_clean import strip_at_mentions
from analyzer.context import (
    build_product_context,
    infer_missing_product,
    is_quantity_only_text,
    is_verb_only_product,
)
from analyzer.syntax import count_qty_unit_spans
from analyzer.rules import is_rules_incomplete, looks_like_order, parse_order_text
from analyzer.confidence import bucket_from_score
from analyzer.trust import (
    PARSE_SOURCE_LLM,
    PARSE_SOURCE_RULE,
    REVIEW_AUTO_OK,
    REVIEW_PENDING,
    AUTO_REVIEW_CONFIDENCE,
)
from shared.integrations.cursor_agent_client import CursorAgentError
from shared.integrations.wechat_history import has_voice_transcript
from shared.models.message import Message
from shared.models.order_line import OrderLine
from shared.models.product_catalog import ProductCatalog
from shared.models.subscription import ChatSubscription
from shared.services.stats_service import StatsService

log = logging.getLogger("analyzer")


@dataclass
class AnalyzerRunResult:
    scanned: int
    parsed: int
    skipped: int
    failed: int
    order_lines: int
    cancelled: int


class AnalyzerPipeline:
    def __init__(
        self,
        db: Session,
        *,
        use_llm_fallback: bool = True,
        requeue_recent_on_run: bool = False,
    ):
        self.db = db
        self.use_llm_fallback = use_llm_fallback
        self.requeue_recent_on_run = requeue_recent_on_run
        self.stats = StatsService(db)

    def requeue_skipped_orders(self) -> int:
        rows = list(
            self.db.execute(
                select(Message).where(Message.parse_status.in_(("skipped", "failed")))
            ).scalars()
        )
        n = 0
        for msg in rows:
            if not self._is_analyzable(msg):
                continue
            if should_analyze_with_llm(msg.content) or is_cancel_message(msg.content):
                msg.parse_status = "pending"
                n += 1
        self.db.commit()
        return n

    def requeue_missed_orders(
        self,
        *,
        chat_ids: list[uuid.UUID] | None = None,
        limit: int = 200,
    ) -> int:
        q = select(Message).where(Message.parse_status.in_(("skipped", "failed")))
        if chat_ids:
            q = q.where(Message.chat_id.in_(chat_ids))
        q = q.order_by(Message.sent_at.desc()).limit(limit)
        rows = list(self.db.execute(q).scalars())
        n = 0
        for msg in rows:
            if not self._is_analyzable(msg):
                continue
            if not looks_like_order(msg.content):
                continue
            has_line = self.db.execute(
                select(OrderLine.id)
                .where(
                    OrderLine.message_id == msg.id,
                    OrderLine.deleted_at.is_(None),
                )
                .limit(1)
            ).first()
            if has_line:
                continue
            msg.parse_status = "pending"
            n += 1
        if n:
            self.db.commit()
        return n

    def requeue_recent_skipped(self, *, days: int = 1, limit: int = 50) -> int:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        rows = list(
            self.db.execute(
                select(Message)
                .where(
                    Message.parse_status.in_(("skipped", "failed")),
                    Message.sent_at >= since,
                )
                .order_by(Message.sent_at.desc())
                .limit(limit)
            ).scalars()
        )
        n = 0
        for msg in rows:
            if not self._is_analyzable(msg):
                continue
            if not looks_like_order(msg.content):
                continue
            has_line = self.db.execute(
                select(OrderLine.id)
                .where(
                    OrderLine.message_id == msg.id,
                    OrderLine.deleted_at.is_(None),
                )
                .limit(1)
            ).first()
            if has_line:
                continue
            msg.parse_status = "pending"
            n += 1
        if n:
            self.db.commit()
        return n

    def process_pending(
        self,
        *,
        limit: int = 500,
        chat_ids: list[uuid.UUID] | None = None,
        sent_after: datetime | None = None,
        sent_before: datetime | None = None,
        requeue_missed: bool = True,
    ) -> AnalyzerRunResult:
        if requeue_missed:
            missed = self.requeue_missed_orders(
                chat_ids=chat_ids,
                limit=min(50, max(limit, 1)),
            )
            if missed:
                log.info("自动重排队漏解析消息 %s 条", missed)
        if self.requeue_recent_on_run and self.use_llm_fallback and is_llm_enabled(self.db):
            requeued = self.requeue_recent_skipped()
            if requeued:
                log.info("近1天漏单重排队 %s 条", requeued)
        q = (
            select(Message)
            .where(Message.parse_status == "pending")
            .order_by(Message.sent_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        if chat_ids:
            q = q.where(Message.chat_id.in_(chat_ids))
        if sent_after is not None:
            q = q.where(Message.sent_at >= sent_after)
        if sent_before is not None:
            q = q.where(Message.sent_at <= sent_before)
        messages = list(self.db.execute(q).scalars())
        parsed = skipped = failed = lines = cancelled = 0
        touched_users: set[uuid.UUID] = set()

        for msg in messages:
            try:
                n, c, users, status = self._process_one(msg)
                lines += n
                cancelled += c
                touched_users |= users
                if status == "parsed":
                    parsed += 1
                elif status == "skipped":
                    skipped += 1
                elif status == "failed":
                    failed += 1
                self.db.commit()
            except Exception as exc:
                self.db.rollback()
                log.warning("解析失败 msg=%s: %s", msg.id, exc)
                msg.parse_status = "failed"
                failed += 1
                try:
                    self.db.commit()
                except Exception:
                    self.db.rollback()

        for uid in touched_users:
            self.stats.mark_stale(uid)
        return AnalyzerRunResult(
            scanned=len(messages),
            parsed=parsed,
            skipped=skipped,
            failed=failed,
            order_lines=lines,
            cancelled=cancelled,
        )

    def queue_reparse_in_range(
        self,
        *,
        chat_ids: list[uuid.UUID],
        date_from,
        date_to,
        user_id: uuid.UUID | None = None,
    ) -> tuple[int, int]:
        """软删订单行并将消息置 pending。返回 (删除行数, 排队消息数)。"""
        if not chat_ids:
            return 0, 0

        start, end = self.stats._range_bounds(date_from, date_to)
        now = datetime.now(timezone.utc)

        lines = list(
            self.db.execute(
                select(OrderLine).where(
                    OrderLine.chat_id.in_(chat_ids),
                    OrderLine.deleted_at.is_(None),
                    OrderLine.message_at >= start,
                    OrderLine.message_at <= end,
                )
            ).scalars()
        )
        for line in lines:
            line.deleted_at = now
            if user_id:
                line.deleted_by = user_id
            line.delete_reason = "重跑解析"

        msgs = list(
            self.db.execute(
                select(Message).where(
                    Message.chat_id.in_(chat_ids),
                    Message.sent_at >= start,
                    Message.sent_at <= end,
                )
            ).scalars()
        )
        queued = 0
        for msg in msgs:
            if not self._is_analyzable(msg):
                continue
            msg.parse_status = "pending"
            queued += 1

        self.db.commit()
        log.info(
            "重跑排队 chats=%s %s~%s queued=%s deleted_lines=%s",
            len(chat_ids),
            date_from,
            date_to,
            queued,
            len(lines),
        )
        return len(lines), queued

    def reparse_in_range(
        self,
        *,
        chat_ids: list[uuid.UUID],
        date_from,
        date_to,
        user_id: uuid.UUID | None = None,
    ) -> tuple[AnalyzerRunResult, int, int]:
        """按查询范围软删订单行并重跑解析（规则优先）。返回 (结果, 删除行数, 排队消息数)。"""
        deleted, queued = self.queue_reparse_in_range(
            chat_ids=chat_ids,
            date_from=date_from,
            date_to=date_to,
            user_id=user_id,
        )
        if not queued:
            return AnalyzerRunResult(0, 0, 0, 0, 0, 0), deleted, 0

        result = self.process_pending(limit=min(max(queued, 50), 2000), chat_ids=chat_ids)
        if user_id:
            self.stats.mark_stale(user_id)
        return result, deleted, queued

    def _is_analyzable(self, msg: Message) -> bool:
        if msg.msg_type == "text":
            return True
        if msg.msg_type == "voice":
            return has_voice_transcript(msg.content)
        return False

    def _process_one(self, msg: Message) -> tuple[int, int, set[uuid.UUID], str]:
        if not self._is_analyzable(msg):
            msg.parse_status = "skipped"
            return 0, 0, set(), "skipped"

        if not should_analyze_with_llm(msg.content):
            msg.parse_status = "skipped"
            return 0, 0, set(), "skipped"

        rule_result = self._try_rules(msg)
        if rule_result is not None:
            return rule_result

        if looks_like_order(msg.content) and self.use_llm_fallback and is_llm_enabled(self.db):
            try:
                return self._process_with_llm(msg)
            except CursorAgentError as exc:
                log.info("LLM 解析失败 msg=%s: %s", msg.id, exc)
            except Exception as exc:
                log.warning("LLM 异常 msg=%s: %s", msg.id, exc)
            msg.parse_status = "failed"
            return 0, 0, set(), "failed"

        msg.parse_status = "skipped"
        return 0, 0, set(), "skipped"

    def _try_rules(self, msg: Message) -> tuple[int, int, set[uuid.UUID], str] | None:
        """规则路径；返回 None 表示规则未产出、应尝试 LLM。"""
        users = self._subscriber_users(msg.chat_id)
        buyer = msg.sender_nickname
        content = msg.content

        mixed_cancel, reorder_text = parse_mixed_cancel_reorder(content)
        if mixed_cancel and reorder_text:
            c = apply_cancel(self.db, chat_id=msg.chat_id, buyer_nickname=buyer, intent=mixed_cancel)
            if looks_like_order(reorder_text):
                drafts = parse_order_text(reorder_text, buyer)
                if drafts:
                    n, users = self._create_orders(
                        msg, drafts, users, parse_source=PARSE_SOURCE_RULE, review_status=REVIEW_AUTO_OK
                    )
                    msg.parse_status = "parsed"
                    return n, c, users, "parsed"
            msg.parse_status = "cancelled" if c else "skipped"
            return 0, c, users, "parsed" if c else "skipped"

        if is_modify_message(content):
            mod = parse_modify(content)
            if mod:
                c = 0
                if mod.cancel_products:
                    c = apply_cancel(
                        self.db,
                        chat_id=msg.chat_id,
                        buyer_nickname=buyer,
                        intent=CancelIntent(products=mod.cancel_products, raw=content),
                    )
                text = mod.new_order_text or ""
                if text and looks_like_order(text):
                    drafts = parse_order_text(text, buyer)
                    if drafts:
                        n, users = self._create_orders(
                            msg, drafts, users, parse_source=PARSE_SOURCE_RULE, review_status=REVIEW_AUTO_OK
                        )
                        msg.parse_status = "parsed"
                        return n, c, users, "parsed"
                if c:
                    msg.parse_status = "cancelled"
                    return 0, c, users, "parsed"
                return None

        if is_cancel_message(content):
            intent = parse_cancel(content)
            if intent and intent.products:
                c = apply_cancel(
                    self.db,
                    chat_id=msg.chat_id,
                    buyer_nickname=buyer,
                    intent=intent,
                )
                msg.parse_status = "cancelled" if c else "skipped"
                return 0, c, users, "parsed" if c else "skipped"
            return None

        if not looks_like_order(content):
            return None

        drafts = parse_order_text(content, buyer)
        if not drafts:
            return None

        if (
            is_rules_incomplete(content, drafts)
            or is_quantity_only_text(content)
        ) and self.use_llm_fallback and is_llm_enabled(self.db):
            log.info("规则部分命中 msg=%s lines=%s，转 LLM 补全", msg.id, len(drafts))
            return None

        n, users = self._create_orders(
            msg,
            self._apply_catalog_variants(msg, drafts),
            users,
            parse_source=PARSE_SOURCE_RULE,
            review_status=REVIEW_AUTO_OK,
        )
        if n > 0:
            msg.parse_status = "parsed"
            log.info("规则解析 msg=%s lines=%s review=auto_ok", msg.id, n)
            return n, 0, users, "parsed"
        return None

    def _enrich_drafts(self, msg: Message, drafts: list) -> list:
        from dataclasses import replace

        out = []
        for d in drafts:
            name = (d.product_name or "").strip()
            unit = getattr(d, "unit", "份") or "份"
            qty = float(getattr(d, "quantity", 0))
            if is_verb_only_product(name) or is_quantity_only_text(msg.content):
                inferred = infer_missing_product(self.db, msg, quantity=qty, unit=unit)
                if inferred and inferred.confidence >= 0.7 and not inferred.product_name.startswith("待确认"):
                    d = replace(
                        d,
                        product_name=inferred.product_name,
                        needs_review=inferred.confidence < 0.85,
                        confidence=inferred.confidence,
                    )
                    name = inferred.product_name
                else:
                    continue
            if not is_plausible_order_line(name, qty, msg.content):
                continue
            out.append(d)
        return self._apply_catalog_variants(msg, out)

    def _apply_catalog_variants(self, msg: Message, drafts: list) -> list:
        from dataclasses import replace

        from shared.integrations.catalog_variants import resolve_draft_product_names

        owner_id = self._primary_subscriber(msg.chat_id)
        if not owner_id or not drafts:
            return drafts
        names = [(d.product_name or "").strip() for d in drafts if (d.product_name or "").strip()]
        mapping = resolve_draft_product_names(
            self.db,
            owner_id,
            msg.chat_id,
            before=msg.sent_at,
            product_names=names,
        )
        if not mapping:
            return drafts
        result = []
        for d in drafts:
            raw = (d.product_name or "").strip()
            resolved = mapping.get(raw)
            if resolved:
                conf = float(getattr(d, "confidence", 0.85))
                d = replace(
                    d,
                    product_name=resolved,
                    confidence=min(0.96, max(conf, 0.9)),
                    needs_review=False,
                )
            result.append(d)
        return result

    def _prefer_rules_drafts(self, msg: Message, buyer: str, llm_drafts: list) -> list:
        """LLM 常漏拆逗号/空格多品；规则能拆全时以规则为准。"""
        rules = parse_order_text(msg.content, buyer)
        hints = count_qty_unit_spans(msg.content)
        if hints >= 2 and len(rules) >= hints and len(rules) >= len(llm_drafts):
            if len(rules) > len(llm_drafts) or len(llm_drafts) < hints:
                log.info(
                    "LLM 漏拆 msg=%s llm=%s rules=%s hints=%s，采用规则结果",
                    msg.id,
                    len(llm_drafts),
                    len(rules),
                    hints,
                )
                return self._enrich_drafts(msg, rules)
        return llm_drafts

    def _process_with_llm(self, msg: Message) -> tuple[int, int, set[uuid.UUID], str]:
        buyer = msg.sender_nickname
        users = self._subscriber_users(msg.chat_id)
        ctx = build_product_context(self.db, msg)
        analysis, _meta = analyze_message(self.db, msg.content, buyer, product_context=ctx)

        cancelled = 0
        if analysis.cancel_products:
            cancelled = apply_cancel(
                self.db,
                chat_id=msg.chat_id,
                buyer_nickname=buyer,
                intent=CancelIntent(products=analysis.cancel_products, raw=msg.content),
            )

        drafts = self._enrich_drafts(msg, list(analysis.orders))
        drafts = self._prefer_rules_drafts(msg, buyer, drafts)

        if analysis.action in ("order", "modify") and drafts:
            n, users = self._create_orders(
                msg,
                drafts,
                users,
                parse_source=PARSE_SOURCE_LLM,
                review_status=REVIEW_PENDING,
            )
            msg.parse_status = "parsed"
            log.info("LLM 解析 msg=%s lines=%s review=pending", msg.id, n)
            return n, cancelled, users, "parsed"

        if cancelled > 0:
            msg.parse_status = "cancelled"
            return 0, cancelled, users, "parsed"

        msg.parse_status = "skipped"
        return 0, 0, users, "skipped"

    def reparse_with_llm(
        self,
        message_id: uuid.UUID,
        *,
        admin_user_id: uuid.UUID | None = None,
    ) -> tuple[int, str]:
        """强制 LLM 重解析：替换该消息下全部未删订单行。"""
        from shared.models.order_line import OrderLineAudit

        if not is_llm_enabled(self.db):
            raise ValueError("LLM 未启用")

        msg = self.db.get(Message, message_id)
        if msg is None:
            raise LookupError("消息不存在")
        if not self._is_analyzable(msg):
            raise ValueError("该消息类型不支持解析")
        if not should_analyze_with_llm(msg.content):
            raise ValueError("该消息内容不适合 LLM 解析")

        buyer = msg.sender_nickname
        users = self._subscriber_users(msg.chat_id)
        ctx = build_product_context(self.db, msg)
        analysis, _meta = analyze_message(self.db, msg.content, buyer, product_context=ctx)

        cancelled = 0
        if analysis.cancel_products:
            cancelled = apply_cancel(
                self.db,
                chat_id=msg.chat_id,
                buyer_nickname=buyer,
                intent=CancelIntent(products=analysis.cancel_products, raw=msg.content),
            )

        drafts = self._enrich_drafts(msg, list(analysis.orders))
        drafts = self._prefer_rules_drafts(msg, buyer, drafts)

        will_create = bool(drafts)
        if not will_create and cancelled == 0:
            raise ValueError("LLM 未解析出有效订单，原记录已保留")

        now = datetime.now(timezone.utc)
        old_lines = list(
            self.db.execute(
                select(OrderLine).where(
                    OrderLine.message_id == msg.id,
                    OrderLine.deleted_at.is_(None),
                )
            ).scalars()
        )
        for line in old_lines:
            line.deleted_at = now
            if admin_user_id:
                line.deleted_by = admin_user_id
            line.delete_reason = "LLM重跑替换"
            if admin_user_id:
                self.db.add(
                    OrderLineAudit(
                        order_line_id=line.id,
                        user_id=admin_user_id,
                        action="llm_reparse_replace",
                        before_after={"product_name": line.product_name, "review_status": line.review_status},
                    )
                )

        n = 0
        if will_create:
            n, users = self._create_orders(
                msg,
                drafts,
                users,
                parse_source=PARSE_SOURCE_LLM,
                review_status=REVIEW_PENDING,
            )
            msg.parse_status = "parsed"
            status = "parsed"
            log.info("LLM 重跑 msg=%s lines=%s review=pending", msg.id, n)
        elif cancelled > 0:
            msg.parse_status = "cancelled"
            status = "cancelled"
        else:
            msg.parse_status = "skipped"
            status = "skipped"

        self.db.commit()
        for uid in users:
            self.stats.mark_stale(uid)
        return n, status

    def _create_orders(
        self,
        msg: Message,
        drafts: list,
        users: set[uuid.UUID],
        *,
        parse_source: str,
        review_status: str,
        product_id: uuid.UUID | None = None,
        catalog_id: uuid.UUID | None = None,
        match_note: str | None = None,
        unit_price_override: Decimal | None = None,
    ) -> tuple[int, set[uuid.UUID]]:
        from analyzer.product_match import assess_catalog_for_subscribers, order_fields_from_match

        created = 0
        seen: set[tuple[str, str, str, str, float]] = set()
        subscribers = list(self._subscriber_users(msg.chat_id))
        owner_id = self._primary_subscriber(msg.chat_id)

        for d in drafts:
            unit = normalize_unit(d.unit or "份")
            qty, unit, qty_review = store_quantity(float(d.quantity), unit)
            qty_val = qty
            product_name = strip_at_mentions((d.product_name or "").strip())
            cid = catalog_id
            variant_id: uuid.UUID | None = None
            note = match_note
            price = unit_price_override
            line_review = review_status
            catalog_needs_review = False
            line_spec = ""

            if subscribers:
                _, assess = assess_catalog_for_subscribers(
                    self.db,
                    subscribers,
                    d.product_name or "",
                    unit,
                    prefer_user_id=owner_id,
                    order_qty=qty_val,
                )
                matched = assess.matched
                if matched:
                    cid = matched.catalog_id
                    variant_id = matched.catalog_variant_id
                    note = matched.match_note
                    if matched.unit_price > 0:
                        price = matched.unit_price
                    product_name, line_spec, cid, variant_id = order_fields_from_match(
                        self.db,
                        matched,
                        fallback_name=product_name,
                    )
                    qty_val, unit = coerce_to_catalog_unit(qty_val, unit, matched.unit)
                    if assess.needs_review:
                        catalog_needs_review = True
                        line_review = REVIEW_PENDING
                        note = assess.reason if not note else f"{note};{assess.reason}"
                    elif matched.review_status:
                        line_review = matched.review_status
                elif parse_source == PARSE_SOURCE_RULE and line_review == REVIEW_AUTO_OK:
                    catalog_needs_review = True
                    line_review = REVIEW_PENDING
                    note = note or "unknown_product"

            if not is_plausible_order_line(product_name, qty_val, msg.content):
                continue
            key = (
                str(cid or ""),
                str(variant_id or ""),
                line_spec.strip(),
                unit,
                qty_val,
            )
            if key in seen:
                continue
            dup = self.db.execute(
                select(OrderLine.id).where(
                    OrderLine.message_id == msg.id,
                    OrderLine.deleted_at.is_(None),
                    OrderLine.buyer_nickname == (d.buyer_nickname or msg.sender_nickname),
                    OrderLine.product_name == product_name,
                    OrderLine.spec == line_spec,
                    OrderLine.quantity == qty_val,
                    OrderLine.unit == unit,
                ).limit(1)
            ).first()
            if dup:
                continue
            seen.add(key)

            conf_val = float(getattr(d, "confidence", 0.9))
            draft_needs_review = bool(getattr(d, "needs_review", False))
            if matched and not catalog_needs_review:
                draft_needs_review = False
            needs_review = (
                catalog_needs_review
                or draft_needs_review
                or qty_review
                or line_review == REVIEW_PENDING
            )
            if needs_review:
                line_status = REVIEW_PENDING
            elif conf_val > AUTO_REVIEW_CONFIDENCE:
                line_status = REVIEW_AUTO_OK
            else:
                line_status = line_review
            conf = bucket_from_score(conf_val, force_review=needs_review)
            amount = Decimal(0)
            if price and price > 0:
                amount = price * Decimal(str(qty_val))

            line = OrderLine(
                id=uuid.uuid4(),
                chat_id=msg.chat_id,
                message_id=msg.id,
                catalog_id=cid,
                catalog_variant_id=variant_id,
                buyer_nickname=d.buyer_nickname or msg.sender_nickname,
                product_name=product_name,
                spec=line_spec,
                quantity=qty_val,
                unit=unit,
                unit_price=price or Decimal(0),
                amount_est=amount,
                raw_text=msg.content,
                confidence=conf,
                parse_source=parse_source,
                review_status=line_status,
                match_note=note,
                needs_review=needs_review,
                message_at=msg.sent_at,
            )
            self.db.add(line)
            created += 1
        return created, users

    def _primary_subscriber(self, chat_id: uuid.UUID) -> uuid.UUID | None:
        uid = self.db.execute(
            select(ChatSubscription.user_id)
            .where(
                ChatSubscription.chat_id == chat_id,
                ChatSubscription.enabled.is_(True),
            )
            .limit(1)
        ).scalar_one_or_none()
        return uid

    def _subscriber_users(self, chat_id: uuid.UUID) -> set[uuid.UUID]:
        return set(
            self.db.execute(
                select(ChatSubscription.user_id).where(
                    ChatSubscription.chat_id == chat_id,
                    ChatSubscription.enabled.is_(True),
                )
            ).scalars()
        )


def run_reparse_pending_in_thread(
    user_id: uuid.UUID,
    chat_ids: list[uuid.UUID],
    queued: int,
    date_from,
    date_to,
) -> None:
    """HTTP 返回后后台跑 pending 解析，避免 Cloudflare/网关 504。"""
    from shared.db.session import get_session_factory
    from shared.services.reparse_progress import publish as publish_reparse_progress

    db = get_session_factory()()
    try:
        stats = StatsService(db)
        start, end = stats._range_bounds(date_from, date_to)

        def report(status: str = "running") -> None:
            pending_r = stats.pending_parse_count_in_range(user_id, chat_ids, date_from, date_to)
            done = max(0, queued - pending_r)
            publish_reparse_progress(
                user_id,
                total=queued,
                done=done,
                pending=pending_r,
                status=status,
                date_from=date_from,
                date_to=date_to,
            )

        pipe = AnalyzerPipeline(db, use_llm_fallback=False)
        total_parsed = 0
        total_lines = 0
        report("running")
        for batch in range(100):
            pending_r = stats.pending_parse_count_in_range(user_id, chat_ids, date_from, date_to)
            if pending_r == 0:
                break
            limit = min(max(pending_r, 50), 2000)
            result = pipe.process_pending(
                limit=limit,
                chat_ids=chat_ids,
                sent_after=start,
                sent_before=end,
                requeue_missed=False,
            )
            total_parsed += result.parsed
            total_lines += result.order_lines
            report("running")
            if result.scanned == 0:
                break
        stats.mark_stale(user_id)
        report("done")
        log.info(
            "后台重跑解析完成 user=%s queued=%s parsed=%s lines=%s",
            user_id,
            queued,
            total_parsed,
            total_lines,
        )
    except Exception:
        log.exception("后台重跑解析失败 user=%s chats=%s", user_id, len(chat_ids))
        try:
            publish_reparse_progress(
                user_id,
                total=queued,
                done=0,
                pending=queued,
                status="error",
                date_from=date_from,
                date_to=date_to,
            )
        except Exception:
            pass
    finally:
        db.close()
