"""管理端 Cursor Agent 多轮聊天会话（内存存储）。"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from shared.integrations.cursor_agent_client import (
    CursorAgentError,
    create_chat_agent,
    load_settings,
    send_chat_message,
)
from shared.schemas.cursor_agent_chat import AgentChatMessage, AgentChatSessionOut


@dataclass
class _ChatSession:
    id: str
    admin_user_id: str
    agent_id: str
    model: str
    workspace: str
    messages: list[AgentChatMessage] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


_lock = threading.Lock()
_sessions: dict[str, _ChatSession] = {}


class CursorAgentChatService:
    def __init__(self, db: Session):
        self.db = db

    def create_session(self, admin_user_id: uuid.UUID) -> AgentChatSessionOut:
        settings = load_settings(self.db)
        agent_id = create_chat_agent(settings=settings)
        session = _ChatSession(
            id=str(uuid.uuid4()),
            admin_user_id=str(admin_user_id),
            agent_id=agent_id,
            model=settings.model,
            workspace=str(settings.workspace),
        )
        with _lock:
            _sessions[session.id] = session
        return self._to_out(session)

    def get_session(self, session_id: str, admin_user_id: uuid.UUID) -> AgentChatSessionOut:
        session = self._require_session(session_id, admin_user_id)
        return self._to_out(session)

    def delete_session(self, session_id: str, admin_user_id: uuid.UUID) -> None:
        with _lock:
            session = _sessions.get(session_id)
            if session is None or session.admin_user_id != str(admin_user_id):
                raise CursorAgentError("会话不存在或无权访问")
            del _sessions[session_id]

    def send(self, session_id: str, admin_user_id: uuid.UUID, content: str) -> tuple[AgentChatSessionOut, str, int, str]:
        session = self._require_session(session_id, admin_user_id)
        settings = load_settings(self.db)
        session.messages.append(AgentChatMessage(role="user", content=content))
        result = send_chat_message(session.agent_id, content, settings=settings)
        session.messages.append(
            AgentChatMessage(role="assistant", content=result.text, latency_ms=result.latency_ms)
        )
        return self._to_out(session), result.text, result.latency_ms, result.status

    def _require_session(self, session_id: str, admin_user_id: uuid.UUID) -> _ChatSession:
        with _lock:
            session = _sessions.get(session_id)
        if session is None or session.admin_user_id != str(admin_user_id):
            raise CursorAgentError("会话不存在或无权访问")
        return session

    @staticmethod
    def _to_out(session: _ChatSession) -> AgentChatSessionOut:
        return AgentChatSessionOut(
            id=session.id,
            model=session.model,
            workspace=session.workspace,
            messages=list(session.messages),
        )
