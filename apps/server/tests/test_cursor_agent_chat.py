import uuid
from unittest.mock import MagicMock, patch

from shared.integrations.cursor_agent_client import CursorPromptResult
from shared.services.cursor_agent_chat_service import CursorAgentChatService, _sessions


def test_chat_session_send_roundtrip():
    _sessions.clear()
    admin_id = uuid.uuid4()
    db = MagicMock()

    with (
        patch(
            "shared.services.cursor_agent_chat_service.create_chat_agent",
            return_value="agent-test-1",
        ),
        patch(
            "shared.services.cursor_agent_chat_service.send_chat_message",
            return_value=CursorPromptResult(
                text="你好，我是 Agent",
                status="finished",
                latency_ms=120,
                model="composer-2.5",
            ),
        ),
    ):
        svc = CursorAgentChatService(db)
        session = svc.create_session(admin_id)
        assert session.id
        assert session.messages == []

        out, reply, latency, status = svc.send(session.id, admin_id, "你好")
        assert reply == "你好，我是 Agent"
        assert latency == 120
        assert status == "finished"
        assert len(out.messages) == 2
        assert out.messages[0].content == "你好"
        assert out.messages[1].content == "你好，我是 Agent"
    _sessions.clear()
