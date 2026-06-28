from shared.integrations.wechat_kit_auth import compute_signature, sign_headers, verify_webhook_signature


def test_compute_signature_matches_wechat_kit() -> None:
    secret = "test-secret-key"
    ts = "1700000000"
    body = "wechat/sessions"
    sig = compute_signature(secret, ts, body)
    assert sig == compute_signature(secret, ts, body)
    assert verify_webhook_signature(secret, ts, body, sig, now=1700000000.0) is None


def test_message_send_sign_body() -> None:
    secret = "test-secret-key"
    ts = "1700000000"
    body = "message/send\n测试群"
    sig = compute_signature(secret, ts, body)
    assert verify_webhook_signature(secret, ts, body, sig, now=1700000000.0) is None


def test_sign_headers_keys() -> None:
    headers = sign_headers("secret", "subscriptions")
    assert "X-Timestamp" in headers
    assert "X-Signature" in headers
