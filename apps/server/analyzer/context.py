"""无商品名接龙：从回复链 / 当前团品 / 近期群消息推断品名。"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from analyzer.rules import parse_order_text
from analyzer.syntax import QTY, UNITS, normalize_units
from shared.models.campaign import Campaign, Product
from shared.models.message import Message

_REPLY_QUOTE_RE = re.compile(r"^↳\s*回复[^:]+:\s*(?P<quote>.+)$", re.DOTALL)
_QTY_ONLY_RE = re.compile(
    rf"^(?:给我来|我要来|给我|我要|先来|再来|还要|再要|要|来)?"
    rf"(?P<qty_raw>{QTY})(?P<unit>{UNITS})$"
)
_VERB_PRODUCT_RE = re.compile(
    r"^(?:给我来|我要来|给我|我要|要|来|也来|还要|再要|先来|再来|未命名)$"
)


@dataclass(frozen=True)
class InferredProduct:
    product_name: str
    catalog_id: uuid.UUID | None
    campaign_id: uuid.UUID | None
    product_id: uuid.UUID | None
    match_note: str
    confidence: float


def is_verb_only_product(name: str) -> bool:
    n = (name or "").strip()
    if not n or len(n) <= 1:
        return True
    if _VERB_PRODUCT_RE.fullmatch(n):
        return True
    if re.fullmatch(rf"(?:给我来|我要来|给我|我要|要|来)+", n):
        return True
    return False


def is_quantity_only_text(text: str) -> bool:
    body = normalize_units(text.strip())
    body = re.sub(r"@\S+", "", body).strip()
    body = re.sub(r"^↳\s*回复[^:]+:\s*", "", body).strip()
    return bool(_QTY_ONLY_RE.fullmatch(body))


def extract_reply_quote(text: str) -> str | None:
    m = _REPLY_QUOTE_RE.match(text.strip())
    return m.group("quote").strip() if m else None


def build_product_context(db: Session, msg: Message) -> str:
    """拼进 LLM prompt 的上下文块。"""
    parts: list[str] = []
    quote = extract_reply_quote(msg.content)
    if quote:
        parts.append(f"被回复消息：{quote[:500]}")

    at = msg.sent_at
    products = _active_campaign_products(db, msg.chat_id, at)
    if products:
        lines = [f"- {p.name}（{p.unit}）" for p in products[:12]]
        parts.append("当前团品活动商品：\n" + "\n".join(lines))

    hints = _recent_product_hints(db, msg.chat_id, before=at, limit=12)
    if hints:
        names = [h[0] for h in hints[:8]]
        parts.append("近期群消息提到的商品：" + "、".join(names))

    if not parts:
        return "（无回复链与团品上下文；若原文只有数量无品名，orders 留空并 needs_review=true）"
    return "\n\n".join(parts)


def infer_missing_product(
    db: Session,
    msg: Message,
    *,
    quantity: float,
    unit: str,
) -> InferredProduct | None:
    unit = (unit or "份").strip()
    quote = extract_reply_quote(msg.content)

    if quote:
        hit = _pick_from_text(db, msg.chat_id, quote, unit=unit, note="reply_quote")
        if hit:
            return hit

    campaign_hits = _match_campaign_by_unit(db, msg.chat_id, msg.sent_at, unit)
    if len(campaign_hits) == 1:
        p, camp = campaign_hits[0]
        return InferredProduct(
            product_name=p.name,
            catalog_id=p.catalog_id,
            campaign_id=camp.id,
            product_id=p.id,
            match_note="campaign_single_unit",
            confidence=0.82,
        )

    hints = _recent_product_hints(db, msg.chat_id, before=msg.sent_at, limit=20)
    same_unit = [h for h in hints if h[1] == unit]
    if len(same_unit) == 1:
        name, _u, _ = same_unit[0]
        return InferredProduct(
            product_name=name,
            catalog_id=None,
            campaign_id=None,
            product_id=None,
            match_note="recent_chat_single_unit",
            confidence=0.7,
        )

    if len(campaign_hits) > 1:
        names = "、".join(p.name for p, _ in campaign_hits[:5])
        return InferredProduct(
            product_name=f"待确认({unit})",
            catalog_id=None,
            campaign_id=campaign_hits[0][1].id,
            product_id=None,
            match_note=f"campaign_multi:{names}",
            confidence=0.4,
        )

    return None


def _pick_from_text(
    db: Session,
    chat_id: uuid.UUID,
    text: str,
    *,
    unit: str,
    note: str,
) -> InferredProduct | None:
    drafts = parse_order_text(text, "_")
    if not drafts:
        return None
    if unit:
        drafts = [d for d in drafts if d.unit == unit] or drafts
    if len(drafts) != 1:
        return None
    d = drafts[0]
    if is_verb_only_product(d.product_name):
        return None
    return InferredProduct(
        product_name=d.product_name,
        catalog_id=None,
        campaign_id=None,
        product_id=None,
        match_note=note,
        confidence=0.88,
    )


def _active_campaign_products(
    db: Session,
    chat_id: uuid.UUID,
    at: datetime,
) -> list[Product]:
    camps = list(
        db.execute(
            select(Campaign)
            .where(
                Campaign.chat_id == chat_id,
                Campaign.status == "active",
                Campaign.started_at <= at,
            )
            .order_by(Campaign.started_at.desc())
            .limit(3)
        ).scalars()
    )
    out: list[Product] = []
    for camp in camps:
        if camp.ended_at and camp.ended_at < at:
            continue
        rows = list(
            db.execute(
                select(Product)
                .where(Product.campaign_id == camp.id)
                .order_by(Product.sort_order, Product.name)
            ).scalars()
        )
        out.extend(rows)
    return out


def _match_campaign_by_unit(
    db: Session,
    chat_id: uuid.UUID,
    at: datetime,
    unit: str,
) -> list[tuple[Product, Campaign]]:
    hits: list[tuple[Product, Campaign]] = []
    camps = list(
        db.execute(
            select(Campaign)
            .where(
                Campaign.chat_id == chat_id,
                Campaign.status == "active",
                Campaign.started_at <= at,
            )
            .order_by(Campaign.started_at.desc())
            .limit(3)
        ).scalars()
    )
    for camp in camps:
        if camp.ended_at and camp.ended_at < at:
            continue
        for p in db.execute(
            select(Product).where(Product.campaign_id == camp.id, Product.unit == unit)
        ).scalars():
            hits.append((p, camp))
    return hits


def _recent_product_hints(
    db: Session,
    chat_id: uuid.UUID,
    *,
    before: datetime,
    limit: int,
) -> list[tuple[str, str, datetime]]:
    since = before - timedelta(hours=6)
    rows = list(
        db.execute(
            select(Message)
            .where(
                Message.chat_id == chat_id,
                Message.sent_at < before,
                Message.sent_at >= since,
                Message.msg_type == "text",
            )
            .order_by(Message.sent_at.desc())
            .limit(limit)
        ).scalars()
    )
    hints: list[tuple[str, str, datetime]] = []
    seen: set[str] = set()
    for msg in rows:
        for d in parse_order_text(msg.content, "_"):
            if is_verb_only_product(d.product_name):
                continue
            key = d.product_name
            if key in seen:
                continue
            seen.add(key)
            hints.append((d.product_name, d.unit, msg.sent_at))
    return hints
