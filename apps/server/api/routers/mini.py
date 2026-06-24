import asyncio
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from api.deps import get_current_leader, get_database
from api.routers.mini_query import parse_date, parse_uuid_list
from shared.models.user import User
from shared.schemas.mini import (
    AvailableChatOut,
    AvailableChatsResponse,
    BroadcastCreateRequest,
    BroadcastJobOut,
    BroadcastListResponse,
    BroadcastRecordOut,
    CreateSubscriptionsRequest,
    ExportPreviewOut,
    ExportResponse,
    HomeSummaryOut,
    OrderLineCreate,
    OrderLineOut,
    OrderLineUpdate,
    OrderListResponse,
    StatsSummaryOut,
    StatsSummaryRowOut,
    StatsSyncOut,
    SubscriptionListResponse,
    SubscriptionOut,
)
from shared.services.broadcast_service import BroadcastService, ExportService, run_broadcast_job
from shared.services.chat_service import ChatService
from shared.services.order_line_service import OrderLineService
from shared.services.stats_service import StatsService
from shared.services.subscription_service import SubscriptionService
from shared.services.sync_service import FAST_QUERY_SYNC, SyncResult, sync_before_query_in_thread

router = APIRouter(tags=["mini"])


def _sync_out(result: SyncResult) -> StatsSyncOut:
    return StatsSyncOut(
        ran_collect=result.ran_collect,
        skipped_recent=result.skipped_recent,
        ran_analyze=result.ran_analyze,
        messages_inserted=result.messages_inserted,
        messages_fetched=result.messages_fetched,
        parsed=result.parsed,
        order_lines=result.order_lines,
        pending_remaining=result.pending_remaining,
        errors=list(result.errors),
    )


def _sub_out(sub, chat) -> SubscriptionOut:
    last_at = chat.last_message_at.isoformat() if chat.last_message_at else ""
    return SubscriptionOut(
        id=str(sub.id),
        chat_id=str(chat.id),
        name=chat.name,
        status="collecting" if sub.enabled else "active",
        last_message_at=last_at,
        last_message_preview=chat.last_message_preview or "",
    )


@router.get("/chats/available", response_model=AvailableChatsResponse)
async def chats_available(
    q: str = Query(default=""),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> AvailableChatsResponse:
    pairs = await asyncio.to_thread(ChatService(db).list_available, user.id, query=q)
    items = [
        AvailableChatOut(
            chat_id=str(chat.id),
            name=chat.name,
            last_message_preview=chat.last_message_preview or "",
            subscribed=subscribed,
        )
        for chat, subscribed in pairs
    ]
    return AvailableChatsResponse(items=items)


@router.get("/subscriptions", response_model=SubscriptionListResponse)
async def list_subscriptions(
    sync: bool = Query(default=False),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> SubscriptionListResponse:
    svc = SubscriptionService(db)
    if sync:
        chat_ids = svc.chat_ids_for_user(user.id)
        if chat_ids:
            await asyncio.to_thread(sync_before_query_in_thread, user.id, chat_ids)
    rows = svc.list_for_user(user.id)
    return SubscriptionListResponse(items=[_sub_out(s, c) for s, c in rows])


@router.post("/subscriptions", status_code=201)
def create_subscriptions(
    body: CreateSubscriptionsRequest,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> dict:
    ids = [UUID(x) for x in body.chat_ids]
    SubscriptionService(db).create_many(user.id, ids, body.backfill_days)
    return {"ok": True}


@router.delete("/subscriptions/{subscription_id}", status_code=204)
def delete_subscription(
    subscription_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> None:
    SubscriptionService(db).cancel(user.id, subscription_id)


@router.get("/home/summary", response_model=HomeSummaryOut)
def home_summary(
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> HomeSummaryOut:
    data = SubscriptionService(db).home_summary(user.id)
    return HomeSummaryOut(**data)


@router.get("/stats/summary", response_model=StatsSummaryOut)
async def stats_summary(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    sync: bool = Query(default=True, description="查询前是否同步最新消息并解读"),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> StatsSummaryOut:
    ids = parse_uuid_list(chat_ids)
    d_from = parse_date(from_)
    d_to = parse_date(to)
    sync_result = None
    if sync and ids:
        sync_result = await asyncio.to_thread(
            sync_before_query_in_thread, user.id, ids, **FAST_QUERY_SYNC
        )
    rows, total = StatsService(db).summary_rows(user.id, ids, d_from, d_to)
    pending = StatsService(db).pending_review_count(user.id, ids, d_from, d_to)
    return StatsSummaryOut(
        rows=[StatsSummaryRowOut(**r) for r in rows],
        total_amount=total,
        pending_review_count=pending,
        sync=_sync_out(sync_result) if sync_result else None,
    )


@router.get("/stats/orders", response_model=OrderListResponse)
async def stats_orders(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    product: str = Query(default=""),
    sync: bool = Query(default=True, description="查询前是否同步最新消息并解读"),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderListResponse:
    ids = parse_uuid_list(chat_ids)
    d_from = parse_date(from_)
    d_to = parse_date(to)
    if sync and ids:
        await asyncio.to_thread(
            sync_before_query_in_thread, user.id, ids, **FAST_QUERY_SYNC
        )
    svc = StatsService(db)
    lines, products = svc.order_lines(
        user.id, ids, d_from, d_to, product=product or None
    )
    names = OrderLineService(db).chat_name_map(lines)
    stale = svc.is_stale(user.id, ids, d_from, d_to)
    return OrderListResponse(
        items=[
            OrderLineOut(**OrderLineService.to_out(line, names.get(line.chat_id, "")))
            for line in lines
        ],
        total=len(lines),
        stats_stale=stale,
        products=products,
    )


@router.post("/stats/regenerate")
def stats_regenerate(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> dict:
    ids = parse_uuid_list(chat_ids)
    StatsService(db).regenerate(user.id, ids, parse_date(from_), parse_date(to))
    return {"ok": True}


@router.get("/stats/export/preview", response_model=ExportPreviewOut)
def export_preview(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> ExportPreviewOut:
    ids = parse_uuid_list(chat_ids)
    d_from = parse_date(from_)
    d_to = parse_date(to)
    lines, _ = StatsService(db).order_lines(user.id, ids, d_from, d_to)
    return ExportPreviewOut(
        group_count=len(ids) or len(SubscriptionService(db).list_for_user(user.id)),
        from_=from_,
        to=to,
        estimated_rows=len(lines),
    )


@router.post("/stats/export", response_model=ExportResponse)
def stats_export(
    format: str = Query(pattern="^(xlsx|csv)$"),
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    include_summary: bool = Query(default=True),
    include_detail: bool = Query(default=True),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> ExportResponse:
    ids = parse_uuid_list(chat_ids)
    url, path = ExportService(db).build(
        user.id,
        chat_ids=ids,
        date_from=parse_date(from_),
        date_to=parse_date(to),
        fmt=format,
        include_summary=include_summary,
        include_detail=include_detail,
    )
    return ExportResponse(download_url=url, filename=path.name)


@router.get("/exports/{filename}")
def download_export(
    filename: str,
    user: User = Depends(get_current_leader),
) -> FileResponse:
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="非法文件名")
    if not filename.startswith(f"tuanxiao_{user.id.hex[:8]}_"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权下载")
    path = ExportService.export_dir() / filename
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在")
    media = "text/csv" if filename.endswith(".csv") else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return FileResponse(path, filename=filename, media_type=media)


@router.get("/order-lines/{line_id}", response_model=OrderLineOut)
def get_order_line(
    line_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderLineOut:
    svc = OrderLineService(db)
    line = svc.get(user.id, line_id)
    names = svc.chat_name_map([line])
    return OrderLineOut(**svc.to_out(line, names.get(line.chat_id, "")))


@router.post("/order-lines", response_model=OrderLineOut, status_code=201)
def create_order_line(
    body: OrderLineCreate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderLineOut:
    svc = OrderLineService(db)
    line = svc.create_manual(
        user.id,
        chat_id=UUID(body.chat_id),
        buyer_nickname=body.buyer_nickname,
        product_name=body.product_name,
        quantity=body.quantity,
        unit=body.unit,
        remark=body.remark,
    )
    names = svc.chat_name_map([line])
    return OrderLineOut(**svc.to_out(line, names.get(line.chat_id, "")))


@router.patch("/order-lines/{line_id}", response_model=OrderLineOut)
def update_order_line(
    line_id: UUID,
    body: OrderLineUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderLineOut:
    svc = OrderLineService(db)
    line = svc.update(
        user.id,
        line_id,
        chat_id=UUID(body.chat_id) if body.chat_id else None,
        buyer_nickname=body.buyer_nickname,
        product_name=body.product_name,
        quantity=body.quantity,
        unit=body.unit,
        remark=body.remark,
    )
    names = svc.chat_name_map([line])
    return OrderLineOut(**svc.to_out(line, names.get(line.chat_id, "")))


@router.delete("/order-lines/{line_id}", status_code=204)
def delete_order_line(
    line_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> None:
    OrderLineService(db).soft_delete(user.id, line_id)


@router.post("/broadcasts", response_model=BroadcastJobOut, status_code=201)
def create_broadcast(
    body: BroadcastCreateRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> BroadcastJobOut:
    svc = BroadcastService(db)
    job = svc.create_job(
        user.id,
        chat_ids=[UUID(x) for x in body.chat_ids],
        msg_type=body.type,
        content=body.content,
        image_url=body.image_url,
    )
    background.add_task(run_broadcast_job, job.id)
    return BroadcastJobOut(**svc.job_to_out(job))


@router.post("/broadcasts/{job_id}/retry", response_model=BroadcastJobOut)
def retry_broadcast(
    job_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> BroadcastJobOut:
    job = BroadcastService(db).retry_failed(user.id, job_id)
    return BroadcastJobOut(**BroadcastService.job_to_out(job))


@router.get("/broadcasts/{job_id}", response_model=BroadcastJobOut)
def get_broadcast(
    job_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> BroadcastJobOut:
    job = BroadcastService(db).get_job(user.id, job_id)
    return BroadcastJobOut(**BroadcastService.job_to_out(job))


@router.get("/broadcasts", response_model=BroadcastListResponse)
def list_broadcasts(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> BroadcastListResponse:
    jobs = BroadcastService(db).list_recent(user.id, limit)
    return BroadcastListResponse(
        items=[BroadcastRecordOut(**BroadcastService.record_from_job(j)) for j in jobs]
    )
