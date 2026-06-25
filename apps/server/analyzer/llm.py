"""消息解析 — Cursor Agent 主路径（加单/减单/忽略）。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from analyzer.quantity import normalize_qty_unit
from analyzer.text_clean import normalize_product_name_for_match, strip_at_mentions
from analyzer.trust import AUTO_REVIEW_CONFIDENCE
from shared.integrations.cursor_agent_client import (
    CursorAgentError,
    CursorPromptResult,
    load_settings,
    prompt_json,
)

MESSAGE_ANALYZE_PROMPT = """你是团效助手微信群接龙解析器。根据团员消息判断：加单、减单、改单或无关。

发送者昵称：{buyer}
消息原文：
{message_text}

只输出一个 JSON 对象（不要 markdown，不要解释）：
{{
  "action": "none",
  "orders": [],
  "cancel_products": [],
  "confidence": 0.0,
  "needs_review": false
}}

字段说明：
- action：none=闲聊/询价/公告/无关；order=新下单；cancel=取消不要了；modify=改成/换成（先取消旧品再下新品）
- orders：每项 {{ "product_name": "仅商品名", "quantity": 数字, "unit": "份|个|斤|公斤|kg|盒|两|半斤", "spec": "" }}
- cancel_products：要取消的商品名列表（字符串数组）
- 半公斤/半斤 → 换算为公斤（1斤=0.5公斤，半斤=0.25公斤；禁止 quantity=1, unit=半公斤）
- product_name 禁止填入整句原文、禁止填入价格（含「元」「现价」「原价」）、禁止 emoji 促销语
- product_name 禁止 @提及（@团长/@店铺名），只填商品名本身
- 团长促销/到货通知/报量号召（无具体下单）→ action=none

判定要点（来自真实群聊）：
- 下单：黄心瓜1个、紫洋芋5kg、紫洋芋2公斤、灰棕2、酱肉包1、香菇银丝卷胡麻各1份、半斤花椒鸡
- 市两：给我二两肥肠 → product=肥肠 quantity=2 unit=两；要2两冷吃猪肝 同理
- 一条多品（逗号分隔）：给我二两肥肠，一瓶木瓜炖奶 → orders 里两条，不要漏前半句
- 一条多品（空格分隔）：芒果2斤 菠萝饭两个 → orders 两条：芒果2斤、菠萝饭2个，禁止合并成一个 product_name
- 仅数量无品名：我要一斤、给我来两公斤 → 结合上下文补 product_name；无法确定则 orders 留空、needs_review=true，禁止把「给我来」当商品名
- 取消：粽子不要了、豌豆取消、订单取消（括号内列商品）
- 无关：多少一斤、怎么卖、这种桃子多少、团长公告、纯回复团长、妃子笑福利价促销、到店购买通知

参考语法文档：docs/ORDER_SYNTAX.md
"""


@dataclass(frozen=True)
class ParsedOrderDraft:
    buyer_nickname: str
    product_name: str
    quantity: float
    unit: str
    confidence: float
    needs_review: bool
    raw_text: str
    spec: str = ""


@dataclass(frozen=True)
class MessageAnalysis:
    action: str
    orders: list[ParsedOrderDraft]
    cancel_products: tuple[str, ...]
    confidence: float
    needs_review: bool
    raw_text: str


def analyze_message(
    db: Session,
    message_text: str,
    buyer_nickname: str,
    *,
    product_context: str = "",
) -> tuple[MessageAnalysis, CursorPromptResult]:
    settings = load_settings(db)
    ctx_block = (product_context or "").strip()
    prompt = MESSAGE_ANALYZE_PROMPT.format(
        buyer=buyer_nickname.strip() or "未知",
        message_text=message_text.strip(),
    )
    if ctx_block:
        prompt += f"\n\n解析上下文（用于补全无商品名接龙）：\n{ctx_block}\n"
    data, meta = prompt_json(prompt, settings=settings)
    return _to_analysis(data, message_text, buyer_nickname), meta


def is_llm_enabled(db: Session) -> bool:
    try:
        cfg = load_settings(db)
    except Exception:
        return False
    if not cfg.enabled:
        return False
    try:
        from shared.integrations.cursor_agent_client import resolve_api_key

        resolve_api_key()
        return True
    except Exception:
        return False


def _to_analysis(data: dict[str, Any], message_text: str, buyer: str) -> MessageAnalysis:
    action = str(data.get("action") or "none").strip().lower()
    if action not in ("none", "order", "cancel", "modify"):
        action = "none"

    try:
        confidence = float(data.get("confidence") or 0)
    except (TypeError, ValueError) as exc:
        raise CursorAgentError("confidence 无效") from exc

    cancel_products = tuple(
        str(x).strip() for x in (data.get("cancel_products") or []) if str(x).strip()
    )

    orders: list[ParsedOrderDraft] = []
    for item in data.get("orders") or []:
        if not isinstance(item, dict):
            continue
        draft = _item_to_draft(item, message_text, buyer, confidence)
        if draft:
            orders.append(draft)

    return MessageAnalysis(
        action=action,
        orders=orders,
        cancel_products=cancel_products,
        confidence=max(0.0, min(1.0, confidence)),
        needs_review=bool(data.get("needs_review")),
        raw_text=message_text,
    )


def _item_to_draft(
    item: dict[str, Any],
    message_text: str,
    buyer: str,
    msg_confidence: float,
) -> ParsedOrderDraft | None:
    name = normalize_product_name_for_match(strip_at_mentions(str(item.get("product_name") or "").strip()))
    if not name or len(name) < 2 or _is_bad_product_name(name):
        return None
    try:
        qty = float(item.get("quantity") or 0)
    except (TypeError, ValueError):
        return None
    if qty <= 0 or qty > 200:
        return None
    unit = str(item.get("unit") or "份").strip() or "份"
    qty, unit = normalize_qty_unit(qty, unit)
    spec = str(item.get("spec") or "").strip()
    conf = msg_confidence
    return ParsedOrderDraft(
        buyer_nickname=buyer,
        product_name=name,
        quantity=int(qty) if qty.is_integer() else qty,
        unit=unit,
        spec=spec,
        confidence=conf,
        needs_review=conf <= AUTO_REVIEW_CONFIDENCE or len(name) > 20,
        raw_text=message_text,
    )


def _is_bad_product_name(name: str) -> bool:
    if name.isdigit() or len(name) == 1:
        return True
    bad = ("多少", "怎么", "谢谢", "请问", "吗", "？", "订单取消", "回复", "元", "现价", "原价", "福利", "给我来", "给我", "我要")
    if any(k in name for k in bad):
        return True
    if re.search(r"^[\d]+元?$", name) or "✅" in name or "❌" in name:
        return True
    return False


# 兼容旧调用
def parse_order_message(
    db: Session,
    message_text: str,
    *,
    product_context: str = "",
    buyer_nickname: str = "",
) -> tuple[ParsedOrderDraft, CursorPromptResult]:
    analysis, meta = analyze_message(db, message_text, buyer_nickname)
    if not analysis.orders:
        raise CursorAgentError("LLM 未解析出订单行")
    return analysis.orders[0], meta
