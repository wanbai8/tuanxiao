"""从已入库群消息中按品名匹配团长开团公告。"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.chat_display import chat_display_name
from shared.integrations.catalog_announcement import (
    ANNOUNCE_RE,
    extract_announcement_product_title,
    is_announcement_sender,
    is_summary_announcement,
    parse_announcement,
    product_in_text,
)
from shared.integrations.catalog_variants import _MARKER_CHAR
from shared.models.chat import Chat
from shared.models.message import Message
from shared.models.subscription import ChatSubscription

_VARIANT_MARKER_RE = re.compile(_MARKER_CHAR)


@dataclass
class AnnouncementHit:
    message_id: uuid.UUID
    chat_id: uuid.UUID
    chat_name: str
    sent_at: datetime
    title: str
    content: str
    score: int = 0


def _detail_for_storage(raw: str, parsed) -> str:
    if _VARIANT_MARKER_RE.search(raw):
        return raw.strip()
    return parsed.detail


def _user_chat_ids(db: Session, user_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        db.execute(
            select(ChatSubscription.chat_id).where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.enabled.is_(True),
            )
        ).scalars()
    )


def _chat_name_map(db: Session, user_id: uuid.UUID, chat_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not chat_ids:
        return {}
    rows = db.execute(
        select(Chat, ChatSubscription.short_name)
        .outerjoin(
            ChatSubscription,
            (ChatSubscription.chat_id == Chat.id) & (ChatSubscription.user_id == user_id),
        )
        .where(Chat.id.in_(chat_ids))
    ).all()
    out: dict[uuid.UUID, str] = {}
    for chat, short_name in rows:
        out[chat.id] = chat_display_name(chat.name, short_name or "")
    return out


def _score_announcement(msg: Message, canonical_name: str) -> int:
    body = (msg.content or "").strip()
    score = 0
    if _VARIANT_MARKER_RE.search(body):
        score += 2000
    if not is_summary_announcement(body):
        score += 500
    title = extract_announcement_product_title(body)
    if title and canonical_name and canonical_name in title:
        score += 300
    if canonical_name and product_in_text(canonical_name, body):
        score += 100
    score += min(len(body), 400)
    if msg.sent_at:
        score += int(msg.sent_at.timestamp()) // 3600
    return score


def _is_leader_announcement(msg: Message) -> bool:
    body = (msg.content or "").strip()
    if msg.msg_type != "text" or not body:
        return False
    if not ANNOUNCE_RE.search(body):
        return False
    if is_summary_announcement(body):
        return False
    return is_announcement_sender(msg.sender_nickname or "")


def _iter_candidate_messages(
    db: Session,
    user_id: uuid.UUID,
    *,
    lookback_hours: int = 168,
    limit: int = 200,
    chat_ids: list[uuid.UUID] | None = None,
) -> list[tuple[Message, str]]:
    ids = chat_ids or _user_chat_ids(db, user_id)
    if not ids:
        return []
    since = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    name_map = _chat_name_map(db, user_id, ids)
    rows = list(
        db.execute(
            select(Message)
            .where(
                Message.chat_id.in_(ids),
                Message.msg_type == "text",
                Message.sent_at >= since,
            )
            .order_by(Message.sent_at.desc())
            .limit(limit * 2)
        ).scalars()
    )
    out: list[tuple[Message, str]] = []
    for msg in rows:
        if not _is_leader_announcement(msg):
            continue
        out.append((msg, name_map.get(msg.chat_id, "")))
        if len(out) >= limit:
            break
    return out


def list_recent_announcements(
    db: Session,
    user_id: uuid.UUID,
    *,
    lookback_hours: int = 168,
    limit: int = 30,
) -> list[AnnouncementHit]:
    hits: list[AnnouncementHit] = []
    for msg, chat_name in _iter_candidate_messages(
        db, user_id, lookback_hours=lookback_hours, limit=limit
    ):
        body = (msg.content or "").strip()
        title = extract_announcement_product_title(body) or body.splitlines()[0][:32]
        hits.append(
            AnnouncementHit(
                message_id=msg.id,
                chat_id=msg.chat_id,
                chat_name=chat_name,
                sent_at=msg.sent_at,
                title=title,
                content=body,
                score=_score_announcement(msg, title),
            )
        )
    return hits


def find_announcement_for_product(
    db: Session,
    user_id: uuid.UUID,
    canonical_name: str,
    *,
    lookback_hours: int = 168,
    message_id: uuid.UUID | None = None,
) -> AnnouncementHit | None:
    name = (canonical_name or "").strip()
    if message_id:
        msg = db.get(Message, message_id)
        if msg is None:
            return None
        ids = _user_chat_ids(db, user_id)
        if msg.chat_id not in ids:
            return None
        body = (msg.content or "").strip()
        if not _is_leader_announcement(msg):
            return None
        names = _chat_name_map(db, user_id, [msg.chat_id])
        title = extract_announcement_product_title(body) or name
        return AnnouncementHit(
            message_id=msg.id,
            chat_id=msg.chat_id,
            chat_name=names.get(msg.chat_id, ""),
            sent_at=msg.sent_at,
            title=title,
            content=body,
            score=_score_announcement(msg, name or title),
        )

    if not name:
        return None

    best: AnnouncementHit | None = None
    for msg, chat_name in _iter_candidate_messages(db, user_id, lookback_hours=lookback_hours, limit=150):
        body = (msg.content or "").strip()
        if not product_in_text(name, body):
            continue
        score = _score_announcement(msg, name)
        title = extract_announcement_product_title(body) or name
        hit = AnnouncementHit(
            message_id=msg.id,
            chat_id=msg.chat_id,
            chat_name=chat_name,
            sent_at=msg.sent_at,
            title=title,
            content=body,
            score=score,
        )
        if best is None or hit.score > best.score:
            best = hit
    return best


def preview_product_fields(canonical_name: str, content: str) -> dict:
    """把公告解析为产品表单字段。"""
    name = (canonical_name or "").strip()
    title = extract_announcement_product_title(content)
    effective_name = name or title or ""
    parsed = parse_announcement(content, effective_name or "产品")
    if not name and title:
        effective_name = title[:64]
    return {
        "canonical_name": effective_name,
        "short_desc": parsed.short_desc,
        "detail": _detail_for_storage(content, parsed),
        "spec": parsed.spec,
        "unit": parsed.unit or "份",
        "unit_price": float(parsed.unit_price or 0),
        "tags": list(parsed.tags or []),
        "announcement": content.strip(),
    }
