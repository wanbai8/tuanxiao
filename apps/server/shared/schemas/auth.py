from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from pydantic import BaseModel, Field


class WxLoginRequest(BaseModel):
    code: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: UUID
    nickname: str
    avatar_url: str = ""
    phone: str = ""
    role: str
    status: str

    model_config = {"from_attributes": True}


class WxLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic


class UserMeUpdate(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
