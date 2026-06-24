from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.admin import (
    ReplayRequest,
    ReplayResponse,
    ReviewApproveRequest,
    ReviewRejectRequest,
    ReviewRequeueLlmRequest,
    ReviewRequeueLlmResponse,
    ReviewQueueResponse,
)
from shared.services.admin_service import AdminService

router = APIRouter(tags=["admin-analyze"])


@router.get("/analyze/queue", response_model=ReviewQueueResponse)
def review_queue(
    limit: int = Query(default=100, ge=1, le=500),
    tab: str = Query(default="all"),
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> ReviewQueueResponse:
    return AdminService(db).review_queue(limit=limit, tab=tab)


@router.post("/analyze/approve", status_code=204)
def approve_review(
    body: ReviewApproveRequest,
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> None:
    AdminService(db).approve_review(body, admin.id)


@router.post("/analyze/reject", status_code=204)
def reject_review(
    body: ReviewRejectRequest,
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> None:
    AdminService(db).reject_review(body, admin.id)


@router.post("/analyze/requeue-llm", response_model=ReviewRequeueLlmResponse)
def requeue_llm(
    body: ReviewRequeueLlmRequest,
    db: Session = Depends(get_database),
    admin: User = Depends(get_current_admin),
) -> ReviewRequeueLlmResponse:
    return AdminService(db).requeue_llm(body, admin.id)


@router.post("/analyze/replay", response_model=ReplayResponse)
def replay_analyze(
    body: ReplayRequest,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> ReplayResponse:
    return AdminService(db).replay_analyze(body.chat_names, body.date_from, body.date_to)
