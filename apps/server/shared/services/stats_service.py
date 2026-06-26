from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import String, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session

from analyzer.product_match import match_product
from analyzer.quantity import bucket_count_unit, coerce_to_catalog_unit, normalize_qty_unit
from analyzer.trust import REVIEW_PENDING
from analyzer.text_clean import normalize_product_name_for_match, strip_at_mentions
from shared.models.chat import Chat
from shared.models.message import Message
from shared.models.order_line import OrderLine
from shared.models.product_catalog import CatalogProductVariant, ProductAlias, ProductCatalog
from shared.models.stat_snapshot import StatSnapshot
from shared.chat_display import chat_display_name
from shared.integrations.catalog_announcement import (
    ANNOUNCE_RE,
    announcement_matches_product,
    extract_announcement_product_title,
    is_announcement_sender,
    is_summary_announcement,
)
from shared.integrations.order_line_display import (
    dedupe_line_key,
    iter_stats_buckets,
    resolve_order_line_display,
    variant_name_index,
)
from shared.services.chat_service import ChatService

# 小程序日期筛选按国内日历日（与前端「今天/昨天」一致）
_CN_TZ = ZoneInfo("Asia/Shanghai")


def _canon_unit_col():
    """汇总时斤/kg/千克 统一为公斤，避免同品拆行。"""
    return case(
        (OrderLine.unit == "斤", literal("公斤")),
        (func.lower(OrderLine.unit) == "kg", literal("公斤")),
        (OrderLine.unit == "千克", literal("公斤")),
        else_=OrderLine.unit,
    )


def _canon_qty_col():
    return case(
        (OrderLine.unit == "斤", OrderLine.quantity * 0.5),
        else_=OrderLine.quantity,
    )


def _nested_product_names(a: str, b: str) -> bool:
    """同品不同写法：面包 / 普洱面包原味。"""
    if not a or not b or a == b:
        return a == b
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    return len(short) >= 2 and short in long


def _pick_display_product(db: Session, user_id: uuid.UUID, names: list[str]) -> str:
    for name in sorted(names, key=len, reverse=True):
        m = match_product(db, user_id, name)
        if m:
            return m.canonical_name
    return min(names, key=len)


def summary_merge_key_expr():
    """多群汇总：有 catalog_id 按产品库合并，否则按品名。"""
    return func.coalesce(cast(OrderLine.catalog_id, String), OrderLine.product_name)


def _catalog_id_from_merge_key(merge_key: str | None) -> uuid.UUID | None:
    if not merge_key:
        return None
    try:
        return uuid.UUID(str(merge_key))
    except ValueError:
        return None


class StatsService:
    def __init__(self, db: Session):
        self.db = db
        self.chats = ChatService(db)

    def _range_bounds(self, date_from: date, date_to: date) -> tuple[datetime, datetime]:
        start = datetime.combine(date_from, time.min, tzinfo=_CN_TZ)
        end = datetime.combine(date_to, time.max, tzinfo=_CN_TZ)
        return start, end

    def _resolve_chat_ids(self, user_id: uuid.UUID, chat_ids: list[uuid.UUID]) -> list[uuid.UUID]:
        if chat_ids:
            owned = self.chats.get_chat_map_for_user(user_id, chat_ids)
            return list(owned.keys())
        from shared.models.subscription import ChatSubscription

        return list(
            self.db.execute(
                select(ChatSubscription.chat_id).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                )
            ).scalars()
        )

    def _today_announcement_titles(
        self, chat_ids: list[uuid.UUID], start: datetime, end: datetime
    ) -> list[str]:
        if not chat_ids:
            return []
        rows = self.db.execute(
            select(Message.content, Message.sender_nickname).where(
                Message.chat_id.in_(chat_ids),
                Message.sent_at >= start,
                Message.sent_at <= end,
                Message.msg_type == "text",
            )
        ).all()
        seen: set[str] = set()
        titles: list[str] = []
        for content, sender in rows:
            if not is_announcement_sender(sender):
                continue
            if not ANNOUNCE_RE.search(content) or is_summary_announcement(content):
                continue
            title = extract_announcement_product_title(content)
            if title and title not in seen:
                seen.add(title)
                titles.append(title)
        return titles

    def _published_on_clause(
        self, user_id: uuid.UUID, day: date, chat_ids: list[uuid.UUID] | None = None
    ):
        """当日开团：产品库 last_published_at 或群消息开团公告。"""
        start, end = self._range_bounds(day, day)
        ids = self._resolve_chat_ids(user_id, chat_ids or [])
        catalog_rows = list(
            self.db.execute(
                select(ProductCatalog.id, ProductCatalog.canonical_name).where(
                    ProductCatalog.user_id == user_id,
                    ProductCatalog.last_published_at.isnot(None),
                    ProductCatalog.last_published_at >= start,
                    ProductCatalog.last_published_at <= end,
                )
            ).all()
        )
        ann_titles = self._today_announcement_titles(ids, start, end)
        if not catalog_rows and not ann_titles:
            return False, None

        catalog_ids = [row.id for row in catalog_rows]
        match_names = {row.canonical_name for row in catalog_rows}
        if catalog_ids:
            match_names.update(
                self.db.execute(
                    select(ProductAlias.alias).where(
                        ProductAlias.user_id == user_id,
                        ProductAlias.catalog_id.in_(catalog_ids),
                    )
                ).scalars()
            )

        if ann_titles and ids:
            for pn in self.db.execute(
                select(OrderLine.product_name)
                .where(
                    OrderLine.chat_id.in_(ids),
                    OrderLine.deleted_at.is_(None),
                    OrderLine.message_at >= start,
                    OrderLine.message_at <= end,
                )
                .distinct()
            ).scalars():
                if any(announcement_matches_product(t, pn) for t in ann_titles):
                    match_names.add(pn)

        clauses = []
        if catalog_ids:
            clauses.append(OrderLine.catalog_id.in_(catalog_ids))
        if match_names:
            clauses.append(OrderLine.product_name.in_(list(match_names)))
        if not clauses:
            return False, None
        return True, or_(*clauses) if len(clauses) > 1 else clauses[0]

    def pending_review_count(
        self,
        user_id: uuid.UUID,
        chat_ids: list[uuid.UUID],
        date_from: date,
        date_to: date,
        *,
        published_on: date | None = None,
    ) -> int:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return 0
        start, end = self._range_bounds(date_from, date_to)
        ok, pub_clause = (
            self._published_on_clause(user_id, published_on, chat_ids) if published_on else (True, None)
        )
        if not ok:
            return 0
        where = [
            OrderLine.chat_id.in_(ids),
            OrderLine.deleted_at.is_(None),
            OrderLine.review_status == REVIEW_PENDING,
            OrderLine.message_at >= start,
            OrderLine.message_at <= end,
        ]
        if pub_clause is not None:
            where.append(pub_clause)
        return int(
            self.db.execute(select(func.count()).select_from(OrderLine).where(*where)).scalar_one() or 0
        )

    def parse_metrics(self, user_id: uuid.UUID) -> dict[str, int]:
        """Dashboard：解析来源与待审计数。"""
        from shared.models.subscription import ChatSubscription

        chat_ids = list(
            self.db.execute(
                select(ChatSubscription.chat_id).where(ChatSubscription.user_id == user_id)
            ).scalars()
        )
        if not chat_ids:
            return {"rule_auto_ok": 0, "llm_pending": 0, "catalog_products": 0}
        base = (
            select(func.count())
            .select_from(OrderLine)
            .where(OrderLine.chat_id.in_(chat_ids), OrderLine.deleted_at.is_(None))
        )
        rule_ok = self.db.execute(
            base.where(
                OrderLine.parse_source == "rule",
                OrderLine.review_status == "auto_ok",
            )
        ).scalar_one() or 0
        llm_pending = self.db.execute(
            base.where(
                OrderLine.parse_source == "llm",
                OrderLine.review_status == REVIEW_PENDING,
            )
        ).scalar_one() or 0
        from shared.models.product_catalog import ProductCatalog

        catalog_n = self.db.execute(
            select(func.count()).select_from(ProductCatalog).where(ProductCatalog.user_id == user_id)
        ).scalar_one() or 0
        return {
            "rule_auto_ok": int(rule_ok),
            "llm_pending": int(llm_pending),
            "catalog_products": int(catalog_n),
        }

    def is_stale(self, user_id: uuid.UUID, chat_ids: list[uuid.UUID], date_from: date, date_to: date) -> bool:
        snap = self.db.execute(
            select(StatSnapshot)
            .where(
                StatSnapshot.user_id == user_id,
                StatSnapshot.date_from == date_from,
                StatSnapshot.date_to == date_to,
                StatSnapshot.status == "stale",
            )
            .limit(1)
        ).scalar_one_or_none()
        return snap is not None

    def mark_stale(self, user_id: uuid.UUID) -> None:
        snaps = self.db.execute(
            select(StatSnapshot).where(
                StatSnapshot.user_id == user_id,
                StatSnapshot.status == "fresh",
            )
        ).scalars()
        for s in snaps:
            s.status = "stale"
        self.db.commit()

    def regenerate(self, user_id: uuid.UUID, chat_ids: list[uuid.UUID], date_from: date, date_to: date) -> None:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        snaps = self.db.execute(
            select(StatSnapshot).where(
                StatSnapshot.user_id == user_id,
                StatSnapshot.date_from == date_from,
                StatSnapshot.date_to == date_to,
            )
        ).scalars()
        for s in snaps:
            s.status = "fresh"
        if not list(snaps):
            self.db.add(
                StatSnapshot(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    chat_ids=ids,
                    date_from=date_from,
                    date_to=date_to,
                    status="fresh",
                    summary_json={},
                )
            )
        self.db.commit()

    def _load_catalog_map(self, user_id: uuid.UUID) -> dict[uuid.UUID, ProductCatalog]:
        rows = self.db.execute(
            select(ProductCatalog).where(
                ProductCatalog.user_id == user_id,
                ProductCatalog.enabled.is_(True),
            )
        ).scalars()
        return {row.id: row for row in rows}

    def _load_variant_map(self, user_id: uuid.UUID) -> dict[uuid.UUID, CatalogProductVariant]:
        rows = self.db.execute(
            select(CatalogProductVariant).where(
                CatalogProductVariant.user_id == user_id,
                CatalogProductVariant.enabled.is_(True),
            )
        ).scalars()
        return {row.id: row for row in rows}

    def _resolve_line_group(
        self,
        user_id: uuid.UUID,
        line: OrderLine,
        catalogs: dict[uuid.UUID, ProductCatalog],
        variants: dict[uuid.UUID, CatalogProductVariant],
        *,
        merge_across: bool,
        by_variant_name: dict[str, CatalogProductVariant] | None = None,
    ) -> tuple[tuple, str, str, str, float, str]:
        by_name = by_variant_name or variant_name_index(variants)
        display, spec, resolved_vid = resolve_order_line_display(
            line, catalogs, variants, by_variant_name=by_name
        )
        qty, unit = normalize_qty_unit(float(line.quantity or 0), line.unit or "份")
        cid = line.catalog_id
        variant: CatalogProductVariant | None = None
        if resolved_vid and resolved_vid in variants:
            variant = variants[resolved_vid]
            cid = cid or variant.catalog_id
        elif line.catalog_variant_id:
            variant = variants.get(line.catalog_variant_id)

        if not cid:
            matched = match_product(self.db, user_id, strip_at_mentions((line.product_name or "").strip()))
            if matched:
                cid = matched.catalog_id
                if not spec and matched.variant_name:
                    spec = matched.variant_name.strip()
                if matched.catalog_variant_id and matched.catalog_variant_id in variants:
                    variant = variants[matched.catalog_variant_id]
                    resolved_vid = matched.catalog_variant_id

        if not spec and variant:
            spec = (variant.variant_name or "").strip()

        if cid and cid in catalogs:
            qty, unit = coerce_to_catalog_unit(qty, unit, catalogs[cid].unit)
        else:
            unit = bucket_count_unit(unit)

        chat_key = "" if merge_across else str(line.chat_id)
        cover = ""
        if cid and cid in catalogs:
            cat = catalogs[cid]
            display = cat.canonical_name
            cover = (cat.cover_image or "").strip()
            vid_key = str(resolved_vid or line.catalog_variant_id or (variant.id if variant else ""))
            if vid_key:
                group_key = ("c", str(cid), f"v:{vid_key}", unit, chat_key)
            elif spec:
                group_key = ("c", str(cid), spec, unit, chat_key)
            else:
                group_key = ("c", str(cid), "", unit, chat_key)
        else:
            group_key = ("n", display, spec, unit, chat_key)
        return group_key, display, spec, unit, qty, cover

    def _resolve_line_group_from_parts(
        self,
        user_id: uuid.UUID,
        line: OrderLine,
        catalogs: dict[uuid.UUID, ProductCatalog],
        variants: dict[uuid.UUID, CatalogProductVariant],
        *,
        display: str,
        spec: str,
        qty: float,
        unit: str,
        cover: str,
        merge_across: bool,
        by_variant_name: dict[str, CatalogProductVariant] | None = None,
    ) -> tuple[tuple, str, str, str, float, str]:
        by_name = by_variant_name or variant_name_index(variants)
        qty, unit = normalize_qty_unit(qty, unit or "份")
        cid = line.catalog_id
        variant = by_name.get(spec) if spec else None
        resolved_vid = variant.id if variant else None
        if variant:
            cid = cid or variant.catalog_id
        if not cid and spec:
            matched = match_product(self.db, user_id, spec)
            if matched:
                cid = matched.catalog_id
                if matched.catalog_variant_id and matched.catalog_variant_id in variants:
                    resolved_vid = matched.catalog_variant_id
                    variant = variants[resolved_vid]
        if cid and cid in catalogs:
            qty, unit = coerce_to_catalog_unit(qty, unit, catalogs[cid].unit)
        else:
            unit = bucket_count_unit(unit)
        chat_key = "" if merge_across else str(line.chat_id)
        if cid and cid in catalogs:
            cat = catalogs[cid]
            display = cat.canonical_name
            if not cover:
                cover = (cat.cover_image or "").strip()
            vid_key = str(resolved_vid or "")
            if vid_key:
                group_key = ("c", str(cid), f"v:{vid_key}", unit, chat_key)
            elif spec:
                group_key = ("c", str(cid), spec, unit, chat_key)
            else:
                group_key = ("c", str(cid), "", unit, chat_key)
        else:
            group_key = ("n", display, spec, unit, chat_key)
        return group_key, display, spec, unit, qty, cover

    def _collapse_nested_rows(self, user_id: uuid.UUID, rows: list[dict]) -> list[dict]:
        """无规格拆分时，合并品名包含关系的行（用产品库名或较短品名）。"""
        if len(rows) < 2:
            return rows
        used = [False] * len(rows)
        out: list[dict] = []
        for i, a in enumerate(rows):
            if used[i]:
                continue
            merged = dict(a)
            names = [a["product"]]
            for j in range(i + 1, len(rows)):
                if used[j]:
                    continue
                b = rows[j]
                if a.get("chat_name") != b.get("chat_name"):
                    continue
                if (a.get("spec") or "") or (b.get("spec") or ""):
                    continue
                if a.get("unit") != b.get("unit"):
                    continue
                if not _nested_product_names(a["product"], b["product"]):
                    continue
                used[j] = True
                names.append(b["product"])
                merged["quantity"] = float(merged["quantity"]) + float(b["quantity"])
                merged["buyer_count"] = int(merged["buyer_count"]) + int(b["buyer_count"])
                merged["amount"] = float(merged["amount"]) + float(b["amount"])
                if not merged.get("cover_image") and b.get("cover_image"):
                    merged["cover_image"] = b["cover_image"]
            merged["product"] = _pick_display_product(self.db, user_id, names)
            out.append(merged)
        return out

    def _catalog_display_names(self, catalog_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not catalog_ids:
            return {}
        rows = self.db.execute(
            select(ProductCatalog.id, ProductCatalog.canonical_name).where(ProductCatalog.id.in_(catalog_ids))
        ).all()
        return {row.id: row.canonical_name for row in rows}

    def _product_filter(self, user_id: uuid.UUID, product: str):
        name = (product or "").strip()
        if not name:
            return None
        clauses: list = [OrderLine.product_name == name]
        catalog_ids = set(
            self.db.execute(
                select(ProductCatalog.id).where(
                    ProductCatalog.user_id == user_id,
                    ProductCatalog.canonical_name == name,
                )
            ).scalars()
        )
        catalog_ids.update(
            self.db.execute(
                select(ProductAlias.catalog_id).where(
                    ProductAlias.user_id == user_id,
                    ProductAlias.alias == name,
                )
            ).scalars()
        )
        if catalog_ids:
            clauses.append(OrderLine.catalog_id.in_(catalog_ids))
            for alias in self.db.execute(
                select(ProductAlias.alias).where(
                    ProductAlias.user_id == user_id,
                    ProductAlias.catalog_id.in_(catalog_ids),
                )
            ).scalars():
                clauses.append(OrderLine.product_name == alias)
        # 与汇总合并一致：普洱面包原味 ↔ 面包
        if len(name) >= 2:
            clauses.append(OrderLine.product_name.contains(name))
        return or_(*clauses)

    def summary_rows(
        self,
        user_id: uuid.UUID,
        chat_ids: list[uuid.UUID],
        date_from: date,
        date_to: date,
        *,
        published_on: date | None = None,
    ) -> tuple[list[dict], float]:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return [], 0.0
        start, end = self._range_bounds(date_from, date_to)
        ok, pub_clause = (
            self._published_on_clause(user_id, published_on, chat_ids) if published_on else (True, None)
        )
        if not ok:
            return [], 0.0
        merge_across = len(ids) > 1
        from shared.services.subscription_service import SubscriptionService

        short_map = SubscriptionService(self.db).short_name_map(user_id, list(ids))
        chat_names = {
            c.id: chat_display_name(c.name, short_map.get(c.id, ""))
            for c in self.db.execute(select(Chat).where(Chat.id.in_(ids))).scalars()
        }
        base_where: list = [
            OrderLine.chat_id.in_(ids),
            OrderLine.deleted_at.is_(None),
            OrderLine.message_at >= start,
            OrderLine.message_at <= end,
        ]
        if pub_clause is not None:
            base_where.append(pub_clause)

        catalogs = self._load_catalog_map(user_id)
        variants = self._load_variant_map(user_id)
        by_variant_name = variant_name_index(variants)
        lines = list(
            self.db.execute(select(OrderLine).where(*base_where)).scalars()
        )
        seen_line_keys: set[tuple] = set()
        unique_lines: list[OrderLine] = []
        for line in lines:
            buckets = iter_stats_buckets(line, catalogs, variants, by_variant_name=by_variant_name)
            if len(buckets) > 1:
                key = (str(line.message_id or ""), (line.buyer_nickname or "").strip(), "__multi__")
                if key in seen_line_keys:
                    continue
                seen_line_keys.add(key)
                unique_lines.append(line)
                continue
            _, spec, _, _ = buckets[0]
            key = dedupe_line_key(line, spec=spec)
            if key in seen_line_keys:
                continue
            seen_line_keys.add(key)
            unique_lines.append(line)

        buckets: dict[tuple, dict] = {}
        total = Decimal("0")
        for line in unique_lines:
            line_buckets = iter_stats_buckets(
                line, catalogs, variants, by_variant_name=by_variant_name
            )
            cover = ""
            cid = line.catalog_id
            if cid and cid in catalogs:
                cover = (catalogs[cid].cover_image or "").strip()
            n_buckets = len(line_buckets)
            for display, spec, qty, unit in line_buckets:
                group_key, display, spec, unit, qty, cover = self._resolve_line_group_from_parts(
                    user_id,
                    line,
                    catalogs,
                    variants,
                    display=display,
                    spec=spec,
                    qty=qty,
                    unit=unit,
                    cover=cover,
                    merge_across=merge_across,
                    by_variant_name=by_variant_name,
                )
                price = Decimal(line.unit_price or 0)
                amount = price * Decimal(str(qty)) if price > 0 else (
                    Decimal(line.amount_est or 0) / n_buckets if n_buckets > 1 else Decimal(line.amount_est or 0)
                )
                total += amount
                if group_key not in buckets:
                    buckets[group_key] = {
                        "chat_name": "" if merge_across else chat_names.get(line.chat_id, ""),
                        "product": display,
                        "cover_image": cover,
                        "spec": spec,
                        "unit": unit,
                        "unit_price": float(line.unit_price or 0),
                        "quantity": 0.0,
                        "buyers": set(),
                        "amount": 0.0,
                    }
                b = buckets[group_key]
                b["quantity"] += qty
                b["buyers"].add(line.buyer_nickname or "")
                b["amount"] += float(amount)
                if not b.get("cover_image") and cover:
                    b["cover_image"] = cover
                if float(line.unit_price or 0) > float(b.get("unit_price") or 0):
                    b["unit_price"] = float(line.unit_price or 0)

        result: list[dict] = []
        for b in buckets.values():
            qty = b["quantity"]
            result.append(
                {
                    "chat_name": b["chat_name"],
                    "product": b["product"],
                    "cover_image": b.get("cover_image") or "",
                    "spec": b["spec"],
                    "unit": b["unit"],
                    "unit_price": b["unit_price"],
                    "quantity": int(qty) if float(qty).is_integer() else round(qty, 3),
                    "buyer_count": len(b["buyers"]),
                    "amount": round(b["amount"], 2),
                }
            )
        result.sort(key=lambda r: (r["chat_name"], r["product"], r["spec"]))
        result = self._collapse_nested_rows(user_id, result)
        return result, float(total)

    def pending_parse_count(self, user_id: uuid.UUID, chat_ids: list[uuid.UUID]) -> int:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return 0
        return int(
            self.db.execute(
                select(func.count())
                .select_from(Message)
                .where(
                    Message.chat_id.in_(ids),
                    Message.parse_status == "pending",
                )
            ).scalar_one()
            or 0
        )

    def pending_parse_count_in_range(
        self,
        user_id: uuid.UUID,
        chat_ids: list[uuid.UUID],
        date_from: date,
        date_to: date,
    ) -> int:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return 0
        start, end = self._range_bounds(date_from, date_to)
        return int(
            self.db.execute(
                select(func.count())
                .select_from(Message)
                .where(
                    Message.chat_id.in_(ids),
                    Message.parse_status == "pending",
                    Message.sent_at >= start,
                    Message.sent_at <= end,
                )
            ).scalar_one()
            or 0
        )

    def order_lines(
        self,
        user_id: uuid.UUID,
        chat_ids: list[uuid.UUID],
        date_from: date,
        date_to: date,
        product: str | None = None,
    ) -> tuple[list[OrderLine], list[str]]:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return [], []
        start, end = self._range_bounds(date_from, date_to)
        q = select(OrderLine).where(
            OrderLine.chat_id.in_(ids),
            OrderLine.deleted_at.is_(None),
            OrderLine.message_at >= start,
            OrderLine.message_at <= end,
        )
        if product:
            clause = self._product_filter(user_id, product)
            if clause is not None:
                q = q.where(clause)
        q = q.order_by(OrderLine.message_at.desc())
        items = list(self.db.execute(q).scalars())
        products = list(
            self.db.execute(
                select(OrderLine.product_name)
                .where(
                    OrderLine.chat_id.in_(ids),
                    OrderLine.deleted_at.is_(None),
                    OrderLine.message_at >= start,
                    OrderLine.message_at <= end,
                )
                .distinct()
                .order_by(OrderLine.product_name)
            ).scalars()
        )
        return items, products

    def seller_order_lines(
        self,
        user_id: uuid.UUID,
        date_from: date,
        date_to: date,
        *,
        include_children: bool = False,
        order_source: str | None = None,
        product: str | None = None,
    ) -> tuple[list[OrderLine], list[str]]:
        from shared.services.shop_service import ShopService

        seller_ids = [user_id]
        if include_children:
            seller_ids.extend(ShopService(self.db).child_user_ids(user_id))
        start, end = self._range_bounds(date_from, date_to)
        q = select(OrderLine).where(
            OrderLine.seller_user_id.in_(seller_ids),
            OrderLine.deleted_at.is_(None),
            OrderLine.message_at >= start,
            OrderLine.message_at <= end,
        )
        if order_source:
            q = q.where(OrderLine.order_source == order_source)
        if product:
            q = q.where(OrderLine.product_name.ilike(f"%{product.strip()}%"))
        q = q.order_by(OrderLine.message_at.desc())
        items = list(self.db.execute(q).scalars())
        products = sorted({ln.product_name for ln in items if ln.product_name})
        return items, products

    def pending_order_lines(
        self,
        user_id: uuid.UUID,
        chat_ids: list[uuid.UUID],
        date_from: date,
        date_to: date,
    ) -> list[OrderLine]:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return []
        start, end = self._range_bounds(date_from, date_to)
        lines = list(
            self.db.execute(
                select(OrderLine)
                .where(
                    OrderLine.chat_id.in_(ids),
                    OrderLine.deleted_at.is_(None),
                    OrderLine.message_at >= start,
                    OrderLine.message_at <= end,
                    OrderLine.review_status == REVIEW_PENDING,
                )
                .order_by(OrderLine.message_at.desc())
            ).scalars()
        )
        catalogs = self._load_catalog_map(user_id)
        variants = self._load_variant_map(user_id)
        by_name = variant_name_index(variants)
        seen: set[tuple] = set()
        out: list[OrderLine] = []
        for line in lines:
            _, spec, _ = resolve_order_line_display(
                line, catalogs, variants, by_variant_name=by_name
            )
            key = dedupe_line_key(line, spec=spec)
            if key in seen:
                continue
            seen.add(key)
            out.append(line)
        return out

    def admin_order_lines(
        self,
        date_from: date,
        date_to: date,
        *,
        chat_id: uuid.UUID | None = None,
        product: str | None = None,
        limit: int = 200,
    ) -> tuple[list[OrderLine], list[str]]:
        start, end = self._range_bounds(date_from, date_to)
        q = select(OrderLine).where(
            OrderLine.deleted_at.is_(None),
            OrderLine.message_at >= start,
            OrderLine.message_at <= end,
        )
        if chat_id is not None:
            q = q.where(OrderLine.chat_id == chat_id)
        if product:
            q = q.where(OrderLine.product_name.ilike(f"%{product.strip()}%"))
        q = q.order_by(OrderLine.message_at.desc()).limit(limit)
        items = list(self.db.execute(q).scalars())
        products = list(
            self.db.execute(
                select(OrderLine.product_name)
                .where(
                    OrderLine.deleted_at.is_(None),
                    OrderLine.message_at >= start,
                    OrderLine.message_at <= end,
                )
                .distinct()
                .order_by(OrderLine.product_name)
            ).scalars()
        )
        return items, products
