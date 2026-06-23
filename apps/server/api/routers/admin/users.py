from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.deps import get_database, verify_admin_token
from shared.models.user import User, UserStatus
from shared.schemas.admin import AdminUserListResponse, AdminUserUpdate
from shared.schemas.auth import UserPublic

router = APIRouter(prefix="/users", tags=["admin-users"])


@router.get("", response_model=AdminUserListResponse)
def list_users(
    status: str | None = Query(default=None, description="pending|active|rejected，空=全部"),
    db: Session = Depends(get_database),
    _: None = Depends(verify_admin_token),
) -> AdminUserListResponse:
    q = select(User).order_by(User.created_at.desc())
    if status:
        q = q.where(User.status == status)
    rows = db.execute(q).scalars().all()
    items = [UserPublic.model_validate(u) for u in rows]
    return AdminUserListResponse(items=items, total=len(items))


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    user_id: UUID,
    body: AdminUserUpdate,
    db: Session = Depends(get_database),
    _: None = Depends(verify_admin_token),
) -> UserPublic:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if body.status is not None:
        user.status = body.status
    if body.role is not None:
        user.role = body.role
    db.commit()
    db.refresh(user)
    return UserPublic.model_validate(user)
