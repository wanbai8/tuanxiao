from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.admin_auth import (
    AdminLoginRequest,
    AdminLoginResponse,
    AdminPasswordChangeRequest,
)
from shared.schemas.auth import UserPublic
from shared.services.admin_auth_service import AdminAuthService

router = APIRouter(prefix="/auth", tags=["admin-auth"])


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(body: AdminLoginRequest, db: Session = Depends(get_database)) -> AdminLoginResponse:
    svc = AdminAuthService(db)
    svc.ensure_bootstrap()
    user, token, expires_in = svc.login(body.username, body.password)
    return AdminLoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserPublic.model_validate(user),
    )


@router.get("/me", response_model=UserPublic)
def admin_me(current: User = Depends(get_current_admin)) -> UserPublic:
    return UserPublic.model_validate(current)


@router.post("/change-password", status_code=204)
def change_password(
    body: AdminPasswordChangeRequest,
    db: Session = Depends(get_database),
    current: User = Depends(get_current_admin),
) -> None:
    AdminAuthService(db).change_password(current.id, body.current_password, body.new_password)
