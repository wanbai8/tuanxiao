from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from analyzer.confidence import score_for_order_line
from analyzer.trust import PARSE_SOURCE_LLM, PARSE_SOURCE_RULE, REVIEW_APPROVED, REVIEW_AUTO_OK, REVIEW_PENDING, REVIEW_REJECTED
from shared.models.broadcast import BroadcastJob
from shared.models.order_line import OrderLineAudit
from shared.models.product_catalog import ProductCatalog
from shared.models.chat import Chat
from shared.models.message import Message, SyncCursor
from shared.models.order_line import OrderLine
from shared.models.subscription import ChatSubscription
from shared.models.user import User, UserStatus
from shared.services.order_line_service import OrderLineService
from shared.services.stats_service import StatsService
from shared.schemas.admin import (
    BroadcastAuditItem,
    BroadcastListResponse,
    ChatAdminItem,
    ChatListResponse,
    DashboardOverview,
    ReplayResponse,
    ReviewApproveRequest,
    ReviewRejectRequest,
    ReviewRequeueLlmRequest,
    ReviewRequeueLlmResponse,
    ReviewQueueItem,
    ReviewQueueResponse,
    SubscriptionListResponse,
    SubscriptionRow,
)


class AdminService:
    def __init__(self, db: Session):
        self.db = db

    def dashboard_overview(self) -> DashboardOverview:
        rows = self.db.execute(select(User.status, func.count()).group_by(User.status)).all()
        counts = {status: int(cnt) for status, cnt in rows}

        pending_reviews = (
            self.db.execute(
                select(func.count())
                .select_from(OrderLine)
                .where(OrderLine.deleted_at.is_(None), OrderLine.review_status == REVIEW_PENDING)
            ).scalar_one()
            or 0
        )

        today_start = datetime.combine(
            datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc
        )
        broadcasts_today = (
            self.db.execute(
                select(func.count())
                .select_from(BroadcastJob)
                .where(BroadcastJob.created_at >= today_start)
            ).scalar_one()
            or 0
        )

        subscribed_chats = (
            self.db.execute(
                select(func.count(func.distinct(ChatSubscription.chat_id))).where(
                    ChatSubscription.enabled.is_(True)
                )
            ).scalar_one()
            or 0
        )

        base = select(func.count()).select_from(OrderLine).where(OrderLine.deleted_at.is_(None))
        order_lines_total = int(self.db.execute(base).scalar_one() or 0)
        rule_auto_ok = int(
            self.db.execute(
                base.where(
                    OrderLine.parse_source == PARSE_SOURCE_RULE,
                    OrderLine.review_status == REVIEW_AUTO_OK,
                )
            ).scalar_one()
            or 0
        )
        llm_pending = int(
            self.db.execute(
                base.where(
                    OrderLine.parse_source == PARSE_SOURCE_LLM,
                    OrderLine.review_status == REVIEW_PENDING,
                )
            ).scalar_one()
            or 0
        )
        unknown_product_pending = int(
            self.db.execute(
                base.where(
                    OrderLine.review_status == REVIEW_PENDING,
                    OrderLine.match_note == "unknown_product",
                )
            ).scalar_one()
            or 0
        )
        catalog_products = int(
            self.db.execute(select(func.count()).select_from(ProductCatalog)).scalar_one() or 0
        )
        total = order_lines_total or 1
        rule_auto_ok_pct = round(rule_auto_ok / total * 100, 1)
        llm_pending_pct = round(llm_pending / total * 100, 1)

        return DashboardOverview(
            pending_users=int(counts.get(UserStatus.PENDING, 0)),
            active_users=int(counts.get(UserStatus.ACTIVE, 0)),
            rejected_users=int(counts.get(UserStatus.REJECTED, 0)),
            pending_reviews=int(pending_reviews),
            broadcasts_today=int(broadcasts_today),
            subscribed_chats=int(subscribed_chats),
            api_status="ok",
            order_lines_total=order_lines_total,
            rule_auto_ok=rule_auto_ok,
            llm_pending=llm_pending,
            unknown_product_pending=unknown_product_pending,
            rule_auto_ok_pct=rule_auto_ok_pct,
            llm_pending_pct=llm_pending_pct,
            catalog_products=catalog_products,
        )

    def list_chats(self) -> ChatListResponse:
        subq = (
            select(
                ChatSubscription.chat_id,
                func.count().label("subscriber_count"),
            )
            .where(ChatSubscription.enabled.is_(True))
            .group_by(ChatSubscription.chat_id)
            .subquery()
        )
        msgq = (
            select(Message.chat_id, func.count().label("message_count"))
            .group_by(Message.chat_id)
            .subquery()
        )
        rows = self.db.execute(
            select(
                Chat,
                func.coalesce(subq.c.subscriber_count, 0),
                func.coalesce(msgq.c.message_count, 0),
            )
            .outerjoin(subq, subq.c.chat_id == Chat.id)
            .outerjoin(msgq, msgq.c.chat_id == Chat.id)
            .order_by(Chat.last_message_at.desc().nullslast(), Chat.name)
        ).all()

        items = [
            ChatAdminItem(
                id=str(chat.id),
                name=chat.name,
                subscriber_count=int(sub_cnt),
                message_count=int(msg_cnt),
                last_active_at=chat.last_message_at,
            )
            for chat, sub_cnt, msg_cnt in rows
        ]
        return ChatListResponse(items=items, total=len(items))

    def list_subscriptions(self) -> SubscriptionListResponse:
        rows = self.db.execute(
            select(ChatSubscription, Chat, User)
            .join(Chat, Chat.id == ChatSubscription.chat_id)
            .join(User, User.id == ChatSubscription.user_id)
            .where(ChatSubscription.enabled.is_(True))
            .order_by(ChatSubscription.subscribed_at.desc())
        ).all()
        items = [
            SubscriptionRow(
                user_id=user.id,
                nickname=user.nickname or user.openid[-8:],
                chat_id=str(chat.id),
                chat_name=chat.name,
                subscribed_at=sub.subscribed_at,
            )
            for sub, chat, user in rows
        ]
        return SubscriptionListResponse(items=items, total=len(items))

    def review_queue(self, *, limit: int = 100, tab: str = "all") -> ReviewQueueResponse:
        owner_subq = (
            select(
                ChatSubscription.chat_id,
                ChatSubscription.user_id,
            )
            .distinct(ChatSubscription.chat_id)
            .order_by(ChatSubscription.chat_id, ChatSubscription.subscribed_at.desc())
            .subquery()
        )
        q = (
            select(OrderLine, Chat, owner_subq.c.user_id)
            .join(Chat, Chat.id == OrderLine.chat_id)
            .outerjoin(owner_subq, owner_subq.c.chat_id == OrderLine.chat_id)
            .where(OrderLine.deleted_at.is_(None), OrderLine.review_status == REVIEW_PENDING)
            .order_by(OrderLine.message_at.desc())
            .limit(limit)
        )
        if tab == "llm":
            q = q.where(OrderLine.parse_source == PARSE_SOURCE_LLM)
        elif tab == "unknown":
            q = q.where(OrderLine.match_note == "unknown_product")
        rows = self.db.execute(q).all()
        lines_only = [line for line, _chat, _owner in rows]
        line_out = {row["id"]: row for row in OrderLineService(self.db).lines_to_out(lines_only)}
        items = []
        for line, chat, owner_id in rows:
            item = self._build_review_item(line, chat, owner_id)
            extra = line_out.get(str(line.id), {})
            items.append(
                item.model_copy(
                    update={
                        "buyer_nickname": extra.get("buyer_nickname", line.buyer_nickname),
                        "buyer_avatar_url": extra.get("buyer_avatar_url", ""),
                    }
                )
            )
        return ReviewQueueResponse(items=items, total=len(items))

    def _build_review_item(self, line: OrderLine, chat: Chat, owner_id: uuid.UUID | None) -> ReviewQueueItem:
        from analyzer.product_match import match_product

        cid = str(line.catalog_id) if line.catalog_id else None
        suggested_id: str | None = None
        suggested_note = ""
        auto_matched = False
        if owner_id and not line.catalog_id:
            matched = match_product(self.db, owner_id, line.product_name)
            if matched:
                suggested_id = str(matched.catalog_id)
                suggested_note = matched.match_note
                auto_matched = True

        match_note = line.match_note or ""
        if auto_matched and suggested_note and not match_note:
            match_note = f"auto:{suggested_note}"

        return ReviewQueueItem(
            id=str(line.id),
            order_line_id=str(line.id),
            chat_name=chat.name,
            owner_user_id=str(owner_id) if owner_id else None,
            message_text=line.raw_text or "",
            parsed_summary=f"{line.product_name} × {line.quantity}{line.unit}",
            product_name=line.product_name,
            quantity=line.quantity,
            unit=line.unit or "份",
            parse_source=line.parse_source or "",
            review_status=line.review_status or REVIEW_PENDING,
            confidence=score_for_order_line(line),
            match_note=match_note,
            catalog_id=cid,
            suggested_catalog_id=suggested_id,
            auto_matched=auto_matched,
            created_at=line.message_at,
        )

    def _resolve_catalog_id(
        self,
        owner_id: uuid.UUID | None,
        catalog_id: str | None,
        product_name: str,
    ) -> uuid.UUID | None:
        if catalog_id:
            return uuid.UUID(catalog_id)
        if owner_id and product_name:
            from analyzer.product_match import match_product

            matched = match_product(self.db, owner_id, product_name.strip())
            if matched:
                return matched.catalog_id
        return None

    def approve_review(self, body: ReviewApproveRequest, admin_user_id: uuid.UUID) -> None:
        line_id = uuid.UUID(body.order_line_id)
        line = self.db.get(OrderLine, line_id)
        if line is None or line.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单行不存在")
        before = {
            "product_name": line.product_name,
            "quantity": float(line.quantity) if line.quantity is not None else 0,
            "unit": line.unit,
            "catalog_id": str(line.catalog_id) if line.catalog_id else None,
            "review_status": line.review_status,
        }
        machine_product = line.product_name
        if body.corrected_product:
            line.product_name = body.corrected_product.strip()
        alias_text = (body.alias or body.corrected_product or machine_product or "").strip()
        if body.corrected_quantity is not None:
            line.quantity = Decimal(str(body.corrected_quantity))
        if body.corrected_unit:
            line.unit = body.corrected_unit.strip()
        owner = self._chat_owner(line.chat_id)
        resolved_catalog = self._resolve_catalog_id(owner, body.catalog_id, alias_text or machine_product)
        if resolved_catalog:
            from shared.services.catalog_service import CatalogService

            cat = CatalogService(self.db).get_for_admin(resolved_catalog)
            line.catalog_id = cat.id
            line.product_name = cat.canonical_name
            line.unit_price = cat.unit_price
            if cat.unit_price and line.quantity:
                line.amount_est = cat.unit_price * Decimal(str(line.quantity))
        line.review_status = REVIEW_APPROVED
        line.needs_review = False
        line.is_manual = True

        remembered_alias = False
        if (
            line.catalog_id
            and owner
            and alias_text
            and body.remember_alias is not False
        ):
            from shared.services.catalog_service import CatalogService

            CatalogService(self.db).add_alias(
                owner,
                line.catalog_id,
                alias_text,
                source="review",
                order_line_id=line.id,
            )
            remembered_alias = True
        after = {
            "product_name": line.product_name,
            "quantity": float(line.quantity) if line.quantity is not None else 0,
            "unit": line.unit,
            "catalog_id": str(line.catalog_id) if line.catalog_id else None,
            "review_status": line.review_status,
            "remembered_alias": remembered_alias,
            "alias": alias_text if remembered_alias else None,
        }
        self.db.add(
            OrderLineAudit(
                order_line_id=line.id,
                user_id=admin_user_id,
                action="review_approve",
                before_after={"before": before, "after": after},
            )
        )
        self.db.commit()
        if owner:
            StatsService(self.db).mark_stale(owner)

    def reject_review(self, body: ReviewRejectRequest, admin_user_id: uuid.UUID) -> None:
        line_id = uuid.UUID(body.order_line_id)
        line = self.db.get(OrderLine, line_id)
        if line is None or line.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单行不存在")
        before = {
            "product_name": line.product_name,
            "review_status": line.review_status,
        }
        line.review_status = REVIEW_REJECTED
        line.needs_review = False
        line.deleted_at = datetime.now(timezone.utc)
        line.deleted_by = admin_user_id
        line.delete_reason = body.reason or "PC复核驳回"
        self.db.add(
            OrderLineAudit(
                order_line_id=line.id,
                user_id=admin_user_id,
                action="review_reject",
                before_after={"before": before, "reason": body.reason or "PC复核驳回"},
            )
        )
        owner = self._chat_owner(line.chat_id)
        self.db.commit()
        if owner:
            StatsService(self.db).mark_stale(owner)

    def requeue_llm(self, body: ReviewRequeueLlmRequest, admin_user_id: uuid.UUID) -> ReviewRequeueLlmResponse:
        from analyzer.pipeline import AnalyzerPipeline
        from analyzer.llm import is_llm_enabled

        line_id = uuid.UUID(body.order_line_id)
        line = self.db.get(OrderLine, line_id)
        if line is None or line.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单行不存在")
        if line.message_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该订单行无关联消息，无法重跑")
        if not is_llm_enabled(self.db):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="LLM 未配置或未启用")

        pipe = AnalyzerPipeline(self.db, use_llm_fallback=True)
        try:
            n, st = pipe.reparse_with_llm(line.message_id, admin_user_id=admin_user_id)
        except LookupError:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="消息不存在") from None
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except Exception as exc:
            from shared.integrations.cursor_agent_client import CursorAgentError

            if isinstance(exc, CursorAgentError):
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
            import logging

            logging.getLogger("api.admin").exception(
                "requeue_llm 失败 line=%s msg=%s", body.order_line_id, line.message_id
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"重跑失败: {exc}",
            ) from exc

        return ReviewRequeueLlmResponse(
            message_id=str(line.message_id),
            order_lines=n,
            status=st,
        )

    def replay_analyze(self, chat_names: list[str], date_from: str, date_to: str) -> ReplayResponse:
        names = [n.strip() for n in chat_names if n.strip()]
        if not names:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="群名不能为空")
        d_from = date.fromisoformat(date_from)
        d_to = date.fromisoformat(date_to)
        start = datetime.combine(d_from, time.min, tzinfo=timezone.utc)
        end = datetime.combine(d_to, time.max, tzinfo=timezone.utc)

        chats = list(
            self.db.execute(select(Chat).where(Chat.name.in_(names))).scalars().all()
        )
        found = {c.name for c in chats}
        missing = [n for n in names if n not in found]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到群: {', '.join(missing)}",
            )

        chat_ids = [c.id for c in chats]
        msgs = self.db.execute(
            select(Message).where(
                Message.chat_id.in_(chat_ids),
                Message.sent_at >= start,
                Message.sent_at <= end,
            )
        ).scalars().all()
        for m in msgs:
            m.parse_status = "pending"
        self.db.commit()

        task_id = str(uuid.uuid4())
        return ReplayResponse(
            task_id=task_id,
            message=f"已标记 {len(msgs)} 条消息待重解析（{len(chats)} 个群，{date_from} ~ {date_to}）",
        )

    def list_broadcasts(self, *, limit: int = 50) -> BroadcastListResponse:
        rows = self.db.execute(
            select(BroadcastJob, User)
            .join(User, User.id == BroadcastJob.user_id)
            .order_by(BroadcastJob.created_at.desc())
            .limit(limit)
        ).all()
        items: list[BroadcastAuditItem] = []
        for job, user in rows:
            results = job.results or []
            failed = sum(1 for r in results if r.get("status") == "failed")
            success = sum(1 for r in results if r.get("status") == "success")
            if job.status == "running":
                st = "running"
            elif failed and success:
                st = "partial"
            elif failed:
                st = "failed"
            else:
                st = "success"
            items.append(
                BroadcastAuditItem(
                    id=str(job.id),
                    operator_name=user.nickname or user.openid[-8:],
                    chat_count=len(results) or len(job.chat_ids or []),
                    content_preview=(job.content or job.image_url or "")[:80],
                    status=st,
                    created_at=job.created_at,
                )
            )
        return BroadcastListResponse(items=items, total=len(items))

    def collector_status(self) -> tuple[str, str]:
        row = self.db.execute(
            select(SyncCursor.last_synced_at).order_by(SyncCursor.last_synced_at.desc().nullslast()).limit(1)
        ).scalar_one_or_none()
        if row is None:
            return "unknown", "尚无采集记录"
        age = datetime.now(timezone.utc) - row
        if age.total_seconds() < 600:
            return "ok", f"最近同步 {row.isoformat()}"
        return "unknown", f"最近同步 {row.isoformat()}（超过 10 分钟）"


    def _chat_owner(self, chat_id: uuid.UUID) -> uuid.UUID | None:
        owner = self.db.execute(
            select(ChatSubscription.user_id)
            .where(ChatSubscription.chat_id == chat_id, ChatSubscription.enabled.is_(True))
            .order_by(ChatSubscription.subscribed_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if owner:
            return owner
        return self.db.execute(
            select(ChatSubscription.user_id)
            .where(ChatSubscription.chat_id == chat_id)
            .order_by(ChatSubscription.subscribed_at.desc())
            .limit(1)
        ).scalar_one_or_none()
