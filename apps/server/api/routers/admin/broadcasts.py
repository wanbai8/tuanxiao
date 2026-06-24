from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.admin import BroadcastListResponse
from shared.services.admin_service import AdminService

router = APIRouter(tags=["admin-broadcasts"])


@router.get("/broadcasts", response_model=BroadcastListResponse)
def list_broadcasts(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> BroadcastListResponse:
    return AdminService(db).list_broadcasts(limit=limit)
