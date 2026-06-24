from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.admin import DashboardOverview
from shared.services.admin_service import AdminService

router = APIRouter(prefix="/dashboard", tags=["admin-dashboard"])


@router.get("/overview", response_model=DashboardOverview)
def overview(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> DashboardOverview:
    return AdminService(db).dashboard_overview()
