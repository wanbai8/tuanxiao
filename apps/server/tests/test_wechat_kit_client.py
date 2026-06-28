"""WechatKit HTTP 客户端单测（签名与验签）。"""

from __future__ import annotations

import hashlib
import hmac
import time

from shared.integrations.wechat_kit_auth import sign_headers, verify_webhook_signature


def test_sign_headers_deterministic_body():
    headers = sign_headers("secret", "wechat/sessions")
    assert "X-Timestamp" in headers
    assert "X-Signature" in headers
    ts = headers["X-Timestamp"]
    expected = hmac.new(
        b"secret",
        f"{ts}\nwechat/sessions".encode(),
        hashlib.sha256,
    ).hexdigest()
    assert headers["X-Signature"] == expected


def test_verify_webhook_signature_ok():
    body = '{"event":"message.batch","messages":[]}'
    ts = str(int(time.time()))
    sig = hmac.new(
        b"whsec",
        f"{ts}\n{body}".encode(),
        hashlib.sha256,
    ).hexdigest()
    assert verify_webhook_signature("whsec", ts, body, sig) is None


def test_verify_webhook_signature_rejects_bad_sig():
    body = "{}"
    ts = str(int(time.time()))
    assert verify_webhook_signature("whsec", ts, body, "deadbeef") is not None
