"""订单行可信状态常量。"""

from __future__ import annotations

PARSE_SOURCE_RULE = "rule"
PARSE_SOURCE_LLM = "llm"
PARSE_SOURCE_MANUAL = "manual"

REVIEW_AUTO_OK = "auto_ok"
REVIEW_PENDING = "pending"
REVIEW_APPROVED = "approved"
REVIEW_REJECTED = "rejected"

# 解析置信度高于此值不再进待确认
AUTO_REVIEW_CONFIDENCE = 0.7

TRUSTED_REVIEW_STATUSES = frozenset({REVIEW_AUTO_OK, REVIEW_APPROVED})
