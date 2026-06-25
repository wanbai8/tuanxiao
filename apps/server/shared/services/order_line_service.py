from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from analyzer.confidence import bucket_for_order_line, score_for_order_line
from analyzer.text_clean import strip_at_mentions
from analyzer.trust import REVIEW_APPROVED, REVIEW_PENDING
from shared.models.chat import Chat
from shared.models.order_line import OrderLine, OrderLineAudit
from shared.chat_display import chat_display_name
from shared.services.chat_service import ChatService
from shared.services.member_avatar_service import MemberAvatarService
from shared.services.stats_service import StatsService
from shared.services.subscription_service import SubscriptionService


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

    def get_bundle(self, user_id: uuid.UUID, line_id: uuid.UUID) -> tuple[list[OrderLine], str]:
        line = self._owned_line(user_id, line_id)
        if line.message_id is None:
            return [line], line.raw_text or ""
        siblings = list(
            self.db.execute(
                select(OrderLine)
                .where(
                    OrderLine.message_id == line.message_id,
                    OrderLine.deleted_at.is_(None),
                )
                .order_by(OrderLine.created_at)
            ).scalars()
        )
        if not siblings:
            siblings = [line]
        raw = (siblings[0].raw_text or "").strip()
        return siblings, raw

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
        quantity: float | int | None = None,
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
            line.quantity = Decimal(str(quantity))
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

    def approve_review(self, user_id: uuid.UUID, line_id: uuid.UUID) -> OrderLine:
        line = self._owned_line(user_id, line_id)
        if (line.review_status or "") not in ("", REVIEW_PENDING) and not line.needs_review:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="该明细无需复核",
            )
        before = {
            "product_name": line.product_name,
            "quantity": float(line.quantity) if line.quantity is not None else 0,
            "unit": line.unit,
            "catalog_id": str(line.catalog_id) if line.catalog_id else None,
            "review_status": line.review_status,
        }
        if not line.catalog_id and line.product_name:
            from analyzer.product_match import match_product

            matched = match_product(self.db, user_id, line.product_name.strip())
            if matched:
                from shared.services.catalog_service import CatalogService

                cat = CatalogService(self.db).get_for_admin(matched.catalog_id)
                if cat.user_id != user_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="无权关联该产品",
                    )
                line.catalog_id = cat.id
                line.product_name = cat.canonical_name
                line.unit_price = cat.unit_price
                if cat.unit_price and line.quantity:
                    line.amount_est = cat.unit_price * Decimal(str(line.quantity))
        line.review_status = REVIEW_APPROVED
        line.needs_review = False
        after = {
            "product_name": line.product_name,
            "quantity": float(line.quantity) if line.quantity is not None else 0,
            "unit": line.unit,
            "catalog_id": str(line.catalog_id) if line.catalog_id else None,
            "review_status": line.review_status,
        }
        self.db.add(
            OrderLineAudit(
                order_line_id=line.id,
                user_id=user_id,
                action="review_approve",
                before_after={"before": before, "after": after},
            )
        )
        self.db.commit()
        self.db.refresh(line)
        self.stats.mark_stale(user_id)
        return line

    @staticmethod
    def to_out(line: OrderLine, chat_name: str, *, buyer_avatar_url: str = "") -> dict:
        return {
            "id": str(line.id),
            "chat_id": str(line.chat_id) if line.chat_id else "",
            "chat_name": chat_name or ("小程序" if line.order_source == "mini_shop" else ""),
            "buyer_nickname": line.buyer_nickname,
            "buyer_avatar_url": buyer_avatar_url,
            "product_name": strip_at_mentions(line.product_name or ""),
            "spec": (line.spec or "").strip(),
            "quantity": float(line.quantity),
            "unit": line.unit,
            "raw_text": line.raw_text,
            "confidence": bucket_for_order_line(line),
            "confidence_score": score_for_order_line(line),
            "parse_source": line.parse_source or "",
            "review_status": line.review_status or "",
            "match_note": line.match_note,
            "message_at": line.message_at.isoformat(),
            "is_manual": line.is_manual,
            "order_source": line.order_source or "",
            "buyer_phone": line.buyer_phone or "",
            "payment_status": line.payment_status or "",
            "seller_user_id": str(line.seller_user_id) if line.seller_user_id else "",
        }

    def line_to_out(self, line: OrderLine, *, user_id: uuid.UUID | None = None) -> dict:
        rows = self.lines_to_out([line], user_id=user_id)
        return rows[0] if rows else self.to_out(line, "")

    def lines_to_out(
        self, lines: list[OrderLine], *, user_id: uuid.UUID | None = None
    ) -> list[dict]:
        if not lines:
            return []
        names = self.chat_name_map(lines, user_id=user_id)
        avatar_svc = MemberAvatarService(self.db)
        msg_ids = {line.message_id for line in lines if line.message_id}
        wxid_by_msg = avatar_svc.sender_wxid_by_message_id(msg_ids)
        wxids = {w for w in wxid_by_msg.values() if w}
        avatar_svc.sync_wxids(wxids)
        urls = avatar_svc.url_map(wxids)
        result: list[dict] = []
        for line in lines:
            wxid = wxid_by_msg.get(line.message_id, "") if line.message_id else ""
            avatar = urls.get(wxid, "") if wxid else ""
            result.append(
                self.to_out(
                    line,
                    names.get(line.chat_id, "") if line.chat_id else "",
                    buyer_avatar_url=avatar,
                )
            )
        return result

    def chat_name_map(
        self, lines: list[OrderLine], *, user_id: uuid.UUID | None = None
    ) -> dict[uuid.UUID, str]:
        ids = {line.chat_id for line in lines if line.chat_id}
        if not ids:
            return {}
        chats = {
            c.id: c
            for c in self.db.execute(select(Chat).where(Chat.id.in_(ids))).scalars()
        }
        short_map: dict[uuid.UUID, str] = {}
        if user_id is not None:
            short_map = SubscriptionService(self.db).short_name_map(user_id, list(ids))
        return {
            cid: chat_display_name(chats[cid].name, short_map.get(cid, ""))
            if cid in chats
            else ""
            for cid in ids
        }
