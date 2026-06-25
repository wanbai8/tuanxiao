from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.integrations.cursor_agent_client import CursorAgentError, CursorAgentNotConfiguredError
from shared.models.user import User
from shared.schemas.cursor_agent_chat import (
    AgentChatCreateSessionOut,
    AgentChatSendBody,
    AgentChatSendOut,
    AgentChatSessionOut,
)
from shared.services.cursor_agent_chat_service import CursorAgentChatService

router = APIRouter(prefix="/agent/chat", tags=["admin-agent-chat"])


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, CursorAgentNotConfiguredError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    if isinstance(exc, CursorAgentError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/sessions", response_model=AgentChatCreateSessionOut)
def create_session(
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> AgentChatCreateSessionOut:
    try:
        session = CursorAgentChatService(db).create_session(admin.id)
    except Exception as exc:
        raise _http_error(exc) from exc
    return AgentChatCreateSessionOut(session=session)


@router.get("/sessions/{session_id}", response_model=AgentChatSessionOut)
def get_session(
    session_id: str,
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> AgentChatSessionOut:
    try:
        return CursorAgentChatService(db).get_session(session_id, admin.id)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: str,
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> None:
    try:
        CursorAgentChatService(db).delete_session(session_id, admin.id)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/sessions/{session_id}/messages", response_model=AgentChatSendOut)
def send_message(
    session_id: str,
    body: AgentChatSendBody,
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> AgentChatSendOut:
    try:
        session, reply, latency_ms, run_status = CursorAgentChatService(db).send(
            session_id, admin.id, body.content.strip()
        )
    except Exception as exc:
        raise _http_error(exc) from exc
    return AgentChatSendOut(session=session, reply=reply, latency_ms=latency_ms, status=run_status)
