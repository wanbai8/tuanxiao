from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.models.chat import Chat
from shared.models.order_line import OrderLine, OrderLineAudit
from shared.services.chat_service import ChatService
from shared.services.stats_service import StatsService


class OrderLineService:
    def __init__(self, db: Session):
        self.db = db
        self.chats = ChatService(db)
        self.stats = StatsService(db)

    def _owned_line(self, user_id: uuid.UUID, line_id: uuid.UUID) -> OrderLine:
        line = self.db.get(OrderLine, line_id)
        if line is None or line.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="明细不存在")
        if self.chats.get_owned_chat(user_id, line.chat_id) is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权操作该群明细")
        return line

    def get(self, user_id: uuid.UUID, line_id: uuid.UUID) -> OrderLine:
        return self._owned_line(user_id, line_id)

    def soft_delete(self, user_id: uuid.UUID, line_id: uuid.UUID, reason: str = "") -> None:
        line = self._owned_line(user_id, line_id)
        line.deleted_at = datetime.now(timezone.utc)
        line.deleted_by = user_id
        line.delete_reason = reason or None
        self.db.add(
            OrderLineAudit(
                order_line_id=line.id,
                user_id=user_id,
                action="delete",
                before_after={"deleted": True},
            )
        )
        self.db.commit()
        self.stats.mark_stale(user_id)

    def create_manual(
        self,
        user_id: uuid.UUID,
        *,
        chat_id: uuid.UUID,
        buyer_nickname: str,
        product_name: str,
        quantity: int,
        unit: str,
        remark: str,
    ) -> OrderLine:
        if self.chats.get_owned_chat(user_id, chat_id) is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="未订阅该群")
        now = datetime.now(timezone.utc)
        line = OrderLine(
            id=uuid.uuid4(),
            chat_id=chat_id,
            buyer_nickname=buyer_nickname,
            product_name=product_name,
            quantity=quantity,
            unit=unit,
            amount_est=Decimal(0),
            raw_text=remark or "人工补录",
            confidence="high",
            is_manual=True,
            message_at=now,
        )
        self.db.add(line)
        self.db.add(
            OrderLineAudit(
                order_line_id=line.id,
                user_id=user_id,
                action="create",
                before_after={"manual": True},
            )
        )
        self.db.commit()
        self.db.refresh(line)
        self.stats.mark_stale(user_id)
        return line

    def update(
        self,
        user_id: uuid.UUID,
        line_id: uuid.UUID,
        *,
        chat_id: uuid.UUID | None = None,
        buyer_nickname: str | None = None,
        product_name: str | None = None,
        quantity: int | None = None,
        unit: str | None = None,
        remark: str | None = None,
    ) -> OrderLine:
        line = self._owned_line(user_id, line_id)
        if chat_id is not None:
            if self.chats.get_owned_chat(user_id, chat_id) is None:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="未订阅该群")
            line.chat_id = chat_id
        if buyer_nickname is not None:
            line.buyer_nickname = buyer_nickname
        if product_name is not None:
            line.product_name = product_name
        if quantity is not None:
            line.quantity = quantity
        if unit is not None:
            line.unit = unit
        if remark is not None:
            line.raw_text = remark
        line.is_manual = True
        self.db.add(
            OrderLineAudit(
                order_line_id=line.id,
                user_id=user_id,
                action="update",
                before_after={"updated": True},
            )
        )
        self.db.commit()
        self.db.refresh(line)
        self.stats.mark_stale(user_id)
        return line

    @staticmethod
    def to_out(line: OrderLine, chat_name: str) -> dict:
        return {
            "id": str(line.id),
            "chat_id": str(line.chat_id),
            "chat_name": chat_name,
            "buyer_nickname": line.buyer_nickname,
            "product_name": line.product_name,
            "quantity": line.quantity,
            "unit": line.unit,
            "raw_text": line.raw_text,
            "confidence": line.confidence,
            "message_at": line.message_at.isoformat(),
            "is_manual": line.is_manual,
        }

    def chat_name_map(self, lines: list[OrderLine]) -> dict[uuid.UUID, str]:
        ids = {line.chat_id for line in lines}
        if not ids:
            return {}
        return {
            c.id: c.name
            for c in self.db.execute(select(Chat).where(Chat.id.in_(ids))).scalars()
        }
