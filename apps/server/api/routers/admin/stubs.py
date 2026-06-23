"""ponytail: collector/analyzer 未接入前的空数据占位，PC 页可先联调 UI。"""

from fastapi import APIRouter, Depends

from api.deps import verify_admin_token
from shared.schemas.admin import (
    BroadcastListResponse,
    ChatListResponse,
    ReplayRequest,
    ReplayResponse,
    ReviewQueueResponse,
    SubscriptionListResponse,
)

router = APIRouter(tags=["admin-stubs"])


@router.get("/chats", response_model=ChatListResponse)
def list_chats(_: None = Depends(verify_admin_token)) -> ChatListResponse:
    return ChatListResponse(items=[], total=0)


@router.get("/subscriptions", response_model=SubscriptionListResponse)
def list_subscriptions(_: None = Depends(verify_admin_token)) -> SubscriptionListResponse:
    return SubscriptionListResponse(items=[], total=0)


@router.get("/analyze/queue", response_model=ReviewQueueResponse)
def review_queue(_: None = Depends(verify_admin_token)) -> ReviewQueueResponse:
    return ReviewQueueResponse(items=[], total=0)


@router.post("/analyze/replay", response_model=ReplayResponse)
def replay_analyze(
    body: ReplayRequest,
    _: None = Depends(verify_admin_token),
) -> ReplayResponse:
    return ReplayResponse(
        task_id="stub",
        message=f"已受理重跑任务（{len(body.chat_names)} 个群），collector 接入后执行",
    )


@router.get("/broadcasts", response_model=BroadcastListResponse)
def list_broadcasts(_: None = Depends(verify_admin_token)) -> BroadcastListResponse:
    return BroadcastListResponse(items=[], total=0)
