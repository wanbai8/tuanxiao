"""订单行识别可信度：按复核状态与匹配质量打分（非模型自评）。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from analyzer.trust import REVIEW_APPROVED, REVIEW_AUTO_OK, REVIEW_PENDING

if TYPE_CHECKING:
    from shared.models.order_line import OrderLine

CONFIDENCE_HIGH = "high"
CONFIDENCE_MEDIUM = "medium"
CONFIDENCE_LOW = "low"
CONFIDENCE_REVIEW = "review"


def bucket_from_score(score: float, *, force_review: bool = False) -> str:
    if force_review:
        return CONFIDENCE_REVIEW
    s = max(0.0, min(1.0, score))
    if s >= 0.85:
        return CONFIDENCE_HIGH
    if s >= 0.55:
        return CONFIDENCE_MEDIUM
    return CONFIDENCE_LOW


def score_for_order_line(line: OrderLine) -> float:
    """展示用可信度：已确认/规则+别名高；待复核 LLM/模糊匹配低。

    不用 line.confidence 旧分档（常与真实对错脱节）。
    PC 复核通过会设 is_manual=True，不能据此直接给 99%。
    """
    status = line.review_status or ""
    note = (line.match_note or "").strip()
    src = line.parse_source or ""

    # 小程序补录（无微信消息）
    if line.is_manual and line.message_id is None:
        return 0.96

    if status == REVIEW_APPROVED:
        return 0.94

    if status == REVIEW_AUTO_OK:
        if note.startswith("alias:") or note.startswith("alias_suffix:") or note.startswith("parser_rule:"):
            return 0.96
        if note.startswith("variant:"):
            return 0.94
        if note.startswith("variant_suffix:"):
            return 0.92
        if note.startswith("marker:"):
            return 0.93
        if note == "canonical_exact":
            return 0.92
        if note.startswith("fuzzy:"):
            return 0.68
        if src == "rule":
            return 0.90
        return 0.86

    if status == REVIEW_PENDING:
        # 规则拆出品名但未绑 SKU：识别往往对，只是库不全
        if note == "unknown_product" and src == "rule":
            return 0.76
        # LLM 待复核：即使撞了标准名也常错绑，一律压低
        if src == "llm":
            return 0.28
        if note.startswith("fuzzy:"):
            return 0.32
        if note == "unknown_product":
            return 0.40
        return 0.35

    return 0.50


def bucket_for_order_line(line: OrderLine) -> str:
    """与 score 一致的分档，供展示色点。"""
    if (line.review_status or "") == REVIEW_PENDING:
        return CONFIDENCE_REVIEW
    return bucket_from_score(score_for_order_line(line))


def score_to_percent(score: float) -> int:
    return int(round(max(0.0, min(1.0, score)) * 100))


def label_for_bucket(bucket: str) -> str:
    return {
        CONFIDENCE_HIGH: "高",
        CONFIDENCE_MEDIUM: "中",
        CONFIDENCE_LOW: "低",
        CONFIDENCE_REVIEW: "待复核",
    }.get(bucket, "中")


# ponytail: pending LLM 不得高于规则 unknown_product
class _L:
    review_status = REVIEW_PENDING
    parse_source = "llm"
    match_note = "canonical_exact"
    is_manual = False
    message_id = "x"

class _R:
    review_status = REVIEW_PENDING
    parse_source = "rule"
    match_note = "unknown_product"
    is_manual = False
    message_id = "x"

assert score_for_order_line(_L()) < score_for_order_line(_R())
