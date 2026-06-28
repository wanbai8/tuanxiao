"""WechatKit 缺口 API 与团效接入单测。"""

from __future__ import annotations

from unittest.mock import patch

from shared.integrations.wechat_history import enrich_voice_transcript, parse_timeline_message


def test_voice_enrich_via_bridge():
    from shared.integrations.wechat_history import ParsedChatMessage
    from datetime import datetime, timezone

    raw = {
        "kind": "voice",
        "text": "[语音]",
        "local_id": 99,
        "sender": "阿香",
        "time_iso": "2026-06-26T19:51:11+08:00",
        "id": {"local_id": 99},
    }
    msg = parse_timeline_message(raw)
    assert msg is not None
    assert msg.content == "[语音]"
    with patch(
        "shared.integrations.wechat_kit_bridge.voice_transcript",
        return_value="牛奶两瓶",
    ):
        enriched = enrich_voice_transcript("测试群", msg)
    assert enriched.content == "牛奶两瓶"
    assert enriched.msg_type == "voice"


def test_fetch_avatars_batch_decodes_jpeg():
    import base64

    blob = b"\xff\xd8\xff" + b"x" * 10
    with patch(
        "shared.integrations.wechat_kit_bridge.batch_avatars",
        return_value={
            "avatars": [
                {
                    "wxid": "wxid_abc",
                    "found": True,
                    "data_base64": base64.b64encode(blob).decode(),
                }
            ]
        },
    ):
        from shared.integrations.wechat_avatar import fetch_avatars_batch

        out = fetch_avatars_batch(["wxid_abc"])
    assert out["wxid_abc"] == blob


def test_media_bridge_writes_temp_file(tmp_path, monkeypatch):
    import base64

    blob = b"\xff\xd8\xff" + b"y" * 50_000
    out_path = tmp_path / "wx-media-216.jpg"
    with patch(
        "shared.integrations.wechat_kit_bridge.resolve_image_path",
        return_value=str(out_path),
    ):
        out_path.write_bytes(blob)
        from shared.integrations.wechat_media import resolve_image_path

        path = resolve_image_path("群A", 216)
    assert path == str(out_path)
