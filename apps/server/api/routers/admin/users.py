from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.admin import AdminUserListResponse, AdminUserUpdate
from shared.schemas.auth import UserPublic
from shared.schemas.user_public import user_to_public

router = APIRouter(prefix="/users", tags=["admin-users"])


@router.get("", response_model=AdminUserListResponse)
def list_users(
    status: str | None = Query(default=None, description="pending|active|rejected，空=全部"),
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> AdminUserListResponse:
    q = select(User).order_by(User.created_at.desc())
    if status:
        q = q.where(User.status == status)
    rows = db.execute(q).scalars().all()
    items = [user_to_public(u) for u in rows]
    return AdminUserListResponse(items=items, total=len(items))


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    user_id: UUID,
    body: AdminUserUpdate,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> UserPublic:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if body.status is not None:
        user.status = body.status
    if body.role is not None:
        user.role = body.role
    if body.trial_ends_at is not None:
        user.trial_ends_at = body.trial_ends_at
    if body.extend_trial_days is not None:
        base = user.trial_ends_at or datetime.now(timezone.utc)
        if base.tzinfo is None:
            base = base.replace(tzinfo=timezone.utc)
        user.trial_ends_at = base + timedelta(days=body.extend_trial_days)
        user.status = "active"
    db.commit()
    db.refresh(user)
    return user_to_public(user)
