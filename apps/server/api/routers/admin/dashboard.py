from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.deps import get_database, verify_admin_token
from shared.models.user import User, UserStatus
from shared.schemas.admin import DashboardOverview

router = APIRouter(prefix="/dashboard", tags=["admin-dashboard"])


@router.get("/overview", response_model=DashboardOverview)
def overview(
    db: Session = Depends(get_database),
    _: None = Depends(verify_admin_token),
) -> DashboardOverview:
    rows = db.execute(select(User.status, func.count()).group_by(User.status)).all()
    counts = {status: int(cnt) for status, cnt in rows}
    return DashboardOverview(
        pending_users=int(counts.get(UserStatus.PENDING, 0)),
        active_users=int(counts.get(UserStatus.ACTIVE, 0)),
        rejected_users=int(counts.get(UserStatus.REJECTED, 0)),
        pending_reviews=0,
        broadcasts_today=0,
        subscribed_chats=0,
        api_status="ok",
    )
