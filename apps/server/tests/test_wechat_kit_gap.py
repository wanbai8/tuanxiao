"""WechatKit 缺口 API 与团效接入单测。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from shared.integrations.wechat_history import parse_timeline_message
from shared.integrations.wechat_kit_client import WechatKitError
from shared.integrations.wechat_kit_fallback import should_fallback_to_cli


def test_should_fallback_502_503():
    assert should_fallback_to_cli(WechatKitError("x", status_code=502))
    assert should_fallback_to_cli(WechatKitError("x", status_code=503))
    assert not should_fallback_to_cli(WechatKitError("x", status_code=401))


def test_voice_transcript_via_api():
    raw = {
        "kind": "voice",
        "text": "[语音]",
        "local_id": 99,
        "sender": "阿香",
        "time_iso": "2026-06-26T19:51:11+08:00",
        "id": {"local_id": 99},
    }
    client = MagicMock()
    client.voice_transcript.return_value = {
        "transcript_status": "ok",
        "transcript": "牛奶两瓶",
    }
    with patch(
        "shared.integrations.wechat_history.get_wechat_kit_client",
        return_value=client,
    ):
        msg = parse_timeline_message(raw, chat_name="测试群")
    assert msg is not None
    assert msg.content == "牛奶两瓶"
    assert msg.msg_type == "voice"
    client.voice_transcript.assert_called_once_with("测试群", 99, wait_sec=2)


def test_fetch_avatars_batch_decodes_jpeg():
    import base64

    blob = b"\xff\xd8\xff" + b"x" * 10
    client = MagicMock()
    client.contact_avatars.return_value = {
        "avatars": [
            {
                "wxid": "wxid_abc",
                "found": True,
                "data_base64": base64.b64encode(blob).decode(),
            }
        ]
    }
    with patch(
        "shared.integrations.wechat_avatar.get_wechat_kit_client",
        return_value=client,
    ):
        from shared.integrations.wechat_avatar import fetch_avatars_batch

        out = fetch_avatars_batch(["wxid_abc"])
    assert out["wxid_abc"] == blob


def test_media_http_writes_cache(tmp_path, monkeypatch):
    import base64

    blob = b"\xff\xd8\xff" + b"y" * 50_000
    client = MagicMock()
    client.media.return_value = {
        "acceptable": True,
        "data_base64": base64.b64encode(blob).decode(),
        "md5": "abc123",
    }
    cache = tmp_path / "cache.jpg"
    monkeypatch.setattr(
        "shared.integrations.wechat_media._cache_jpeg_path",
        lambda _md5: cache,
    )
    with patch(
        "shared.integrations.wechat_media.get_wechat_kit_client",
        return_value=client,
    ):
        from shared.integrations.wechat_media import resolve_image_path

        path = resolve_image_path("群A", 216)
    assert path == str(cache)
    assert cache.read_bytes() == blob
