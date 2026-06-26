"""接龙预筛：只过滤明显非接龙，其余交给 LLM。"""

from __future__ import annotations

import re

from analyzer.context import is_verb_only_product
from analyzer.syntax import ANNOUNCEMENT, PRICE_NOISE, SKIP_PREFIXES

# 明显不是下单的短句特征
_QUESTION = re.compile(r"多少|怎么卖|多少钱|怎么[卖买]|什么价|报量|吗[？?]?$|[？?]$")
_INQUIRY = re.compile(r"[？?]|多余|有没有|还有吗|能不能|可不可以|谁要|要不要|咋卖|怎么弄")
_TRAILING_WANT = re.compile(r"(?:我要|要)$")
_TRAILING_QTY = re.compile(r"^(.+?)(\d+)$")
_SKIP_REPLY = re.compile(r"^↳\s*回复")
_TOO_LONG = 500
_REPLY_MAX = 60


def should_analyze_with_llm(text: str) -> bool:
    body = text.strip()
    if not body or len(body) > _TOO_LONG:
        return False
    if _INQUIRY.search(body):
        return False
    if any(body.startswith(p) for p in SKIP_PREFIXES):
        return False
    if _SKIP_REPLY.match(body) and len(body) > _REPLY_MAX:
        return False
    if ANNOUNCEMENT.search(body):
        return False
    if PRICE_NOISE.search(body) and not re.search(r"[\u4e00-\u9fa5]{2,8}\s*\d", body):
        # 纯报价/促销句，无「商品+数量」结构
        return False
    # 纯数字/纯标点
    if re.fullmatch(r"[\d\s\.\-+]+", body):
        return False
    return True


def is_plausible_order_line(product_name: str, quantity: int | float, raw_text: str) -> bool:
    name = product_name.strip()
    if is_verb_only_product(name):
        return False
    if len(name) < 2 or len(name) > 40:
        return False
    if name.isdigit() or re.fullmatch(r"[\d一二两三四五六七八九十半]+", name):
        return False
    if _QUESTION.search(name) or _INQUIRY.search(name):
        return False
    if _TRAILING_WANT.search(name) and len(name) > 4:
        return False
    if PRICE_NOISE.search(name) or re.search(r"^[\d]+元?$", name):
        return False
    m = _TRAILING_QTY.match(name)
    if m and float(quantity) <= 3:
        try:
            tail = int(m.group(2))
        except ValueError:
            tail = 0
        if tail >= 10:
            return False
    if float(quantity) <= 0 or float(quantity) > 200:
        return False
    # 商品名不应等于/近似整句原文（规则/LLM 误把问句当品名）
    raw = (raw_text or "").strip()
    if raw and name in raw and len(name) >= 8 and len(name) >= len(raw) * 0.6:
        return False
    return True
