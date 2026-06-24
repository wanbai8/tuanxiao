from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_database
from shared.models.user import User
from shared.schemas.auth import UserMeUpdate, UserPublic, WxLoginRequest, WxLoginResponse
from shared.schemas.user_public import user_to_public
from shared.services.jwt_service import create_access_token
from shared.services.settings_service import SettingsService
from shared.services.wx_auth_service import WxAuthService

router = APIRouter(tags=["auth"])


def _jwt_expire_hours(db: Session) -> int:
    raw = SettingsService(db).get_plain_values("app").get("jwt_expire_hours") or "168"
    try:
        return max(1, int(raw))
    except ValueError:
        return 168


@router.post("/auth/wx-login", response_model=WxLoginResponse)
async def wx_login(body: WxLoginRequest, db: Session = Depends(get_database)) -> WxLoginResponse:
    user = await WxAuthService(db).login_with_code(body.code)
    hours = _jwt_expire_hours(db)
    token, expires_in = create_access_token(user_id=user.id, openid=user.openid, expire_hours=hours)
    return WxLoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=user_to_public(user),
    )


@router.get("/users/me", response_model=UserPublic)
def users_me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return user_to_public(current_user)


@router.patch("/users/me", response_model=UserPublic)
def users_me_update(
    body: UserMeUpdate,
    db: Session = Depends(get_database),
    current_user: User = Depends(get_current_user),
) -> UserPublic:
    if body.phone is not None:
        current_user.phone = body.phone.strip()
    db.commit()
    db.refresh(current_user)
    return user_to_public(current_user)
