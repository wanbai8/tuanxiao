from __future__ import annotations

from pydantic import BaseModel, Field


class AgentChatMessage(BaseModel):
    role: str
    content: str
    latency_ms: int | None = None


class AgentChatSessionOut(BaseModel):
    id: str
    model: str
    workspace: str
    messages: list[AgentChatMessage] = Field(default_factory=list)


class AgentChatCreateSessionOut(BaseModel):
    session: AgentChatSessionOut


class AgentChatSendBody(BaseModel):
    content: str = Field(min_length=1, max_length=16000)


class AgentChatSendOut(BaseModel):
    session: AgentChatSessionOut
    reply: str
    latency_ms: int
    status: str
