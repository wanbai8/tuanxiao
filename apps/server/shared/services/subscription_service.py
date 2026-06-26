from __future__ import annotations

import uuid
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shared.models.chat import Chat
from shared.models.order_line import OrderLine
from shared.models.subscription import ChatSubscription
from shared.services.chat_service import ChatService
from shared.services.stats_service import StatsService

_CN_TZ = ZoneInfo("Asia/Shanghai")


class SubscriptionService:
    def __init__(self, db: Session):
        self.db = db
        self.chats = ChatService(db)

    def chat_ids_for_user(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        return list(
            self.db.execute(
                select(ChatSubscription.chat_id).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                )
            ).scalars()
        )

    def list_for_user(self, user_id: uuid.UUID) -> list[tuple[ChatSubscription, Chat]]:
        rows = self.db.execute(
            select(ChatSubscription, Chat)
            .join(Chat, Chat.id == ChatSubscription.chat_id)
            .where(ChatSubscription.user_id == user_id, ChatSubscription.enabled.is_(True))
            .order_by(Chat.last_message_at.desc().nullslast())
        ).all()
        result = list(rows)
        if result:
            self.chats.refresh_preview_from_messages([c.id for _, c in result])
            result.sort(
                key=lambda pair: pair[1].last_message_at or datetime.min.replace(tzinfo=timezone.utc),
                reverse=True,
            )
            self.db.commit()
        return result

    def create_many(
        self, user_id: uuid.UUID, chat_ids: list[uuid.UUID], backfill_days: int
    ) -> list[ChatSubscription]:
        created: list[ChatSubscription] = []
        for cid in chat_ids:
            chat = self.db.get(Chat, cid)
            if chat is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"群不存在: {cid}")
            sub = self.db.execute(
                select(ChatSubscription).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.chat_id == cid,
                )
            ).scalar_one_or_none()
            if sub is None:
                sub = ChatSubscription(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    chat_id=cid,
                    enabled=True,
                    backfill_days=backfill_days,
                )
                self.db.add(sub)
            else:
                sub.enabled = True
                sub.backfill_days = backfill_days
            created.append(sub)
        self.db.commit()
        from shared.services.wechat_kit_subscription_sync import sync_message_subscriptions

        sync_message_subscriptions(self.db)
        return created

    def cancel(self, user_id: uuid.UUID, chat_id: uuid.UUID) -> None:
        sub = self.db.execute(
            select(ChatSubscription).where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.id == chat_id,
            )
        ).scalar_one_or_none()
        if sub is None:
            sub = self.db.execute(
                select(ChatSubscription).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.chat_id == chat_id,
                )
            ).scalar_one_or_none()
        if sub is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在")
        sub.enabled = False
        self.db.commit()
        from shared.services.wechat_kit_subscription_sync import sync_message_subscriptions

        sync_message_subscriptions(self.db)

    def update_short_name(self, user_id: uuid.UUID, chat_id: uuid.UUID, short_name: str) -> ChatSubscription:
        sub = self.db.execute(
            select(ChatSubscription).where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.chat_id == chat_id,
                ChatSubscription.enabled.is_(True),
            )
        ).scalar_one_or_none()
        if sub is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在")
        sub.short_name = (short_name or "").strip()[:64]
        self.db.commit()
        self.db.refresh(sub)
        return sub

    def update_catalog_auto_sync(
        self, user_id: uuid.UUID, chat_id: uuid.UUID, enabled: bool | None
    ) -> ChatSubscription:
        sub = self.db.execute(
            select(ChatSubscription).where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.chat_id == chat_id,
                ChatSubscription.enabled.is_(True),
            )
        ).scalar_one_or_none()
        if sub is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在")
        sub.catalog_auto_sync = enabled
        self.db.commit()
        self.db.refresh(sub)
        return sub

    def short_name_map(self, user_id: uuid.UUID, chat_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not chat_ids:
            return {}
        rows = self.db.execute(
            select(ChatSubscription.chat_id, ChatSubscription.short_name).where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.chat_id.in_(chat_ids),
                ChatSubscription.enabled.is_(True),
            )
        ).all()
        return {cid: (sn or "").strip() for cid, sn in rows}

    def home_summary(self, user_id: uuid.UUID) -> dict:
        subs = self.list_for_user(user_id)
        chat_ids = [c.id for _, c in subs]
        today_orders = 0
        today_income = 0.0
        pending_review = 0
        rows: list = []
        if chat_ids:
            today = datetime.now(_CN_TZ).date()
            start, end = (
                datetime.combine(today, time.min, tzinfo=_CN_TZ),
                datetime.combine(today, time.max, tzinfo=_CN_TZ),
            )
            stats = StatsService(self.db)
            base_where = [
                OrderLine.chat_id.in_(chat_ids),
                OrderLine.deleted_at.is_(None),
                OrderLine.message_at >= start,
                OrderLine.message_at <= end,
            ]
            today_orders = (
                self.db.execute(
                    select(func.count()).select_from(OrderLine).where(*base_where)
                ).scalar_one()
                or 0
            )
            today_income = float(
                self.db.execute(
                    select(func.coalesce(func.sum(OrderLine.amount_est), 0))
                    .select_from(OrderLine)
                    .where(*base_where)
                ).scalar_one()
                or 0
            )
            pending_review = stats.pending_review_count(user_id, chat_ids, today, today)
            rows, _ = stats.summary_rows(user_id, chat_ids, today, today)
        return {
            "today_orders": int(today_orders),
            "today_income": round(today_income, 2),
            "pending_review": int(pending_review),
            "product_rows": rows,
        }
