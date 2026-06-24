from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analyzer.trust import REVIEW_PENDING
from shared.models.chat import Chat
from shared.models.order_line import OrderLine
from shared.models.subscription import ChatSubscription
from shared.services.chat_service import ChatService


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

    def home_summary(self, user_id: uuid.UUID) -> dict:
        subs = self.list_for_user(user_id)
        chat_ids = [c.id for _, c in subs]
        today_orders = 0
        pending_review = 0
        if chat_ids:
            today = datetime.now(timezone.utc).date()
            start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
            end = datetime.combine(today, datetime.max.time(), tzinfo=timezone.utc)
            today_orders = (
                self.db.execute(
                    select(func.count())
                    .select_from(OrderLine)
                    .where(
                        OrderLine.chat_id.in_(chat_ids),
                        OrderLine.deleted_at.is_(None),
                        OrderLine.message_at >= start,
                        OrderLine.message_at <= end,
                    )
                ).scalar_one()
                or 0
            )
            pending_review = (
                self.db.execute(
                    select(func.count())
                    .select_from(OrderLine)
                    .where(
                        OrderLine.chat_id.in_(chat_ids),
                        OrderLine.deleted_at.is_(None),
                        OrderLine.review_status == REVIEW_PENDING,
                    )
                ).scalar_one()
                or 0
            )
        return {
            "today_orders": int(today_orders),
            "subscription_count": len(subs),
            "pending_review": int(pending_review),
        }
