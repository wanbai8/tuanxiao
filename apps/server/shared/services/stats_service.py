from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analyzer.trust import REVIEW_PENDING
from shared.models.chat import Chat
from shared.models.order_line import OrderLine
from shared.models.stat_snapshot import StatSnapshot
from shared.services.chat_service import ChatService

# 小程序日期筛选按国内日历日（与前端「今天/昨天」一致）
_CN_TZ = ZoneInfo("Asia/Shanghai")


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

    def pending_review_count(
        self, user_id: uuid.UUID, chat_ids: list[uuid.UUID], date_from: date, date_to: date
    ) -> int:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return 0
        start, end = self._range_bounds(date_from, date_to)
        return int(
            self.db.execute(
                select(func.count())
                .select_from(OrderLine)
                .where(
                    OrderLine.chat_id.in_(ids),
                    OrderLine.deleted_at.is_(None),
                    OrderLine.review_status == REVIEW_PENDING,
                    OrderLine.message_at >= start,
                    OrderLine.message_at <= end,
                )
            ).scalar_one()
            or 0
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

    def summary_rows(
        self, user_id: uuid.UUID, chat_ids: list[uuid.UUID], date_from: date, date_to: date
    ) -> tuple[list[dict], float]:
        ids = self._resolve_chat_ids(user_id, chat_ids)
        if not ids:
            return [], 0.0
        start, end = self._range_bounds(date_from, date_to)
        chat_names = {
            c.id: c.name
            for c in self.db.execute(select(Chat).where(Chat.id.in_(ids))).scalars()
        }
        rows = self.db.execute(
            select(
                OrderLine.chat_id,
                OrderLine.product_name,
                OrderLine.spec,
                OrderLine.unit,
                OrderLine.unit_price,
                func.sum(OrderLine.quantity).label("qty"),
                func.count(func.distinct(OrderLine.buyer_nickname)).label("buyers"),
                func.sum(OrderLine.amount_est).label("amount"),
            )
            .where(
                OrderLine.chat_id.in_(ids),
                OrderLine.deleted_at.is_(None),
                OrderLine.message_at >= start,
                OrderLine.message_at <= end,
            )
            .group_by(
                OrderLine.chat_id,
                OrderLine.product_name,
                OrderLine.spec,
                OrderLine.unit,
                OrderLine.unit_price,
            )
            .order_by(OrderLine.product_name, OrderLine.unit)
        ).all()
        result: list[dict] = []
        total = Decimal("0")
        for row in rows:
            amount = Decimal(row.amount or 0)
            total += amount
            result.append(
                {
                    "chat_name": chat_names.get(row.chat_id, ""),
                    "product": row.product_name,
                    "spec": row.spec or "",
                    "unit": row.unit or "份",
                    "unit_price": float(row.unit_price or 0),
                    "quantity": int(row.qty or 0) if float(row.qty or 0).is_integer() else float(row.qty or 0),
                    "buyer_count": int(row.buyers or 0),
                    "amount": float(amount),
                }
            )
        return result, float(total)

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
            q = q.where(OrderLine.product_name == product)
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
