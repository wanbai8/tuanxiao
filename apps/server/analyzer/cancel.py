"""取消 / 改单解析。"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from analyzer.syntax import CANCEL_HINT, MODIFY_HINT
from shared.models.order_line import OrderLine

_PRODUCT_SPLIT = re.compile(r"[、,，\s]+")
# 订单取消（葱花火腿一个，珠子胡麻一个）
_PAREN_CANCEL = re.compile(r"订单取消[（(](.+?)[）)]")
# 银丝卷、香菇包子取消 / 北风菌1份…取消订单
_CANCEL_SUFFIX = re.compile(r"(.+?)(?:取消订单|取消一下|取消了|取消)")
# 粽子不要了 / 水晶葡萄我不要了
_DONT_WANT = re.compile(r"(.+?)不要了")
# 改成苹果2公斤
_MODIFY_TO = re.compile(r"改[成成为换]+(.+)")


@dataclass(frozen=True)
class CancelIntent:
    products: tuple[str, ...]
    raw: str


@dataclass(frozen=True)
class ModifyIntent:
    cancel_products: tuple[str, ...]
    new_order_text: str
    raw: str


def is_cancel_message(text: str) -> bool:
    body = text.strip()
    if not body or len(body) > 200:
        return False
    if "团品" in body or "敬请谅解" in body:
        return False
    return bool(CANCEL_HINT.search(body))


def is_modify_message(text: str) -> bool:
    return bool(MODIFY_HINT.search(text.strip()))


def parse_mixed_cancel_reorder(text: str) -> tuple[CancelIntent | None, str]:
    """荔枝不要了，要2个小西瓜 → 取消荔枝 + 新下单文本"""
    body = _clean_body(text)
    if "不要了" not in body:
        return None, body
    left, right = body.split("不要了", 1)
    cancel_name = _strip_at_mentions(left.strip().rstrip("，,"))
    new_text = right.strip().lstrip("，,")
    if not cancel_name or not new_text:
        return None, body
    intent = CancelIntent(products=(cancel_name,), raw=body)
    return intent, new_text


def parse_cancel(text: str) -> CancelIntent | None:
    body = _clean_body(text)
    if not body or not is_cancel_message(body):
        return None

    m = _PAREN_CANCEL.search(body)
    if m:
        products = _split_products(m.group(1))
        return CancelIntent(products=tuple(products), raw=body)

    m = _DONT_WANT.search(body)
    if m:
        name = _strip_at_mentions(m.group(1))
        if name and name not in ("那", "就", "我"):
            return CancelIntent(products=(name,), raw=body)

    m = _CANCEL_SUFFIX.search(body)
    if m:
        chunk = _strip_at_mentions(m.group(1))
        chunk = re.sub(rf"{_QTY_PATTERN()}(?:{UNITS_PATTERN()})?$", "", chunk).strip()
        if chunk and len(chunk) >= 2:
            products = _split_products(chunk) if "、" in chunk or "，" in chunk else [chunk]
            return CancelIntent(products=tuple(p for p in products if p), raw=body)

    if body in ("取消", "取消了", "订单取消") or body.endswith("取消"):
        return CancelIntent(products=(), raw=body)

    return CancelIntent(products=(), raw=body)


def parse_modify(text: str) -> ModifyIntent | None:
    body = _clean_body(text)
    if not body or not is_modify_message(body):
        return None

    cancel_products: list[str] = []
    new_text = body

    dont = _DONT_WANT.search(body)
    if dont:
        cancel_products.append(_strip_at_mentions(dont.group(1)))
        after = body.split("不要了", 1)[-1]
        if after.strip():
            new_text = after.strip().lstrip("，,")

    m = _MODIFY_TO.search(body)
    if m:
        new_text = m.group(1).strip()

    return ModifyIntent(
        cancel_products=tuple(p for p in cancel_products if p),
        new_order_text=new_text,
        raw=body,
    )


def apply_cancel(
    db: Session,
    *,
    chat_id: uuid.UUID,
    buyer_nickname: str,
    intent: CancelIntent,
) -> int:
    if not intent.products:
        return 0
    removed = 0
    for name in intent.products:
        key = _normalize_name(name)
        if not key:
            continue
        lines = db.execute(
            select(OrderLine)
            .where(
                OrderLine.chat_id == chat_id,
                OrderLine.buyer_nickname == buyer_nickname,
                OrderLine.deleted_at.is_(None),
            )
            .order_by(OrderLine.message_at.desc())
            .limit(50)
        ).scalars()
        for line in lines:
            if key in _normalize_name(line.product_name) or _normalize_name(line.product_name) in key:
                line.deleted_at = datetime.now(timezone.utc)
                line.delete_reason = f"取消: {intent.raw[:120]}"
                removed += 1
                break
    return removed


def _clean_body(text: str) -> str:
    body = text.strip()
    if body.startswith("↳"):
        body = re.sub(r"^↳\s*回复[^:]+:\s*", "", body).strip()
    body = _strip_at_mentions(body)
    return body


def _strip_at_mentions(s: str) -> str:
    s = re.sub(r"@\S+", "", s).strip()
    s = re.sub(r"小毛|小丸子|土特产店", "", s).strip(" ，,:：")
    return s.strip()


def _split_products(chunk: str) -> list[str]:
    parts = _PRODUCT_SPLIT.split(chunk)
    out: list[str] = []
    for p in parts:
        p = re.sub(rf"({_QTY_PATTERN()})(?:{UNITS_PATTERN()})?$", "", p.strip()).strip()
        if len(p) >= 2:
            out.append(p)
    return out


def _normalize_name(name: str) -> str:
    return re.sub(r"[\s\d一二两俩三四五六七八九十半份斤个盒袋瓶根只公斤克把两提筐件板]+", "", name)


def _QTY_PATTERN() -> str:
    return r"(?:\d+(?:\.\d+)?|[一二两俩三四五六七八九十半]+)"


def UNITS_PATTERN() -> str:
    return r"(?:份|斤|个|盒|袋|瓶|根|只|公斤|克|把|两|提|筐|件|板)"
