"""WechatKit 外部 API HMAC 验签（与 docs/external-api.md 一致）。"""

from __future__ import annotations

import hashlib
import hmac
import re
import time


def sign_max_skew() -> int:
    import os

    raw = (
        os.environ.get("WECHAT_KIT_API_SIGN_SKEW", "").strip()
        or os.environ.get("BILL_API_SIGN_SKEW", "").strip()
    )
    if not raw:
        return 300
    try:
        return max(1, int(raw))
    except ValueError:
        return 300


def compute_signature(secret: str, timestamp: str, sign_body: str) -> str:
    message = f"{timestamp}\n{sign_body}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def sign_headers(secret: str, sign_body: str, *, api_key_id: str = "") -> dict[str, str]:
    ts = str(int(time.time()))
    headers = {
        "X-Timestamp": ts,
        "X-Signature": compute_signature(secret, ts, sign_body),
    }
    if api_key_id:
        headers["X-Api-Key-Id"] = api_key_id
    return headers


def verify_webhook_signature(
    secret: str,
    timestamp: str,
    body: str,
    signature: str,
    *,
    now: float | None = None,
) -> str | None:
    """验证 WechatKit Webhook 回调签名（sign_body 为完整 JSON 字符串）。"""
    if not timestamp or not signature:
        return "缺少 X-Timestamp 或 X-Signature"
    if not re.fullmatch(r"\d+", timestamp):
        return "X-Timestamp 须为 Unix 秒级时间戳"
    try:
        ts = int(timestamp)
    except ValueError:
        return "X-Timestamp 无效"
    clock = now if now is not None else time.time()
    if abs(clock - ts) > sign_max_skew():
        return "请求已过期"
    expected = compute_signature(secret, timestamp, body)
    if not hmac.compare_digest(expected, signature.strip().lower()):
        return "签名无效"
    return None
