from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.admin import ChatListResponse, SubscriptionListResponse
from shared.services.admin_service import AdminService

router = APIRouter(tags=["admin-chats"])


@router.get("/chats", response_model=ChatListResponse)
def list_chats(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> ChatListResponse:
    return AdminService(db).list_chats()


@router.get("/subscriptions", response_model=SubscriptionListResponse)
def list_subscriptions(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> SubscriptionListResponse:
    return AdminService(db).list_subscriptions()
