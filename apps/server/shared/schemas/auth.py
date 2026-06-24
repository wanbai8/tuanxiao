from datetime import datetime

from pydantic import BaseModel, Field
from uuid import UUID


class WxLoginRequest(BaseModel):
    code: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: UUID
    nickname: str
    avatar_url: str = ""
    phone: str = ""
    role: str
    status: str
    trial_ends_at: datetime | None = None
    trial_active: bool = True
    trial_days_remaining: int | None = None

    model_config = {"from_attributes": True}


class WxLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic


class UserMeUpdate(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
