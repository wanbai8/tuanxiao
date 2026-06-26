import asyncio
import json
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from api.deps import get_current_leader, get_database
from api.routers.mini_query import parse_date, parse_uuid_list
from shared.models.user import User
from shared.models.chat import Chat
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
    OrderLineBundleOut,
    OrderLineCreate,
    OrderLineOut,
    OrderLineUpdate,
    OrderListResponse,
    StatsSummaryOut,
    StatsSummaryRowOut,
    StatsReparseOut,
    StatsSyncOut,
    SubscriptionListResponse,
    SubscriptionOut,
    SubscriptionCatalogAutoSyncUpdate,
    SubscriptionShortNameUpdate,
)
from shared.services.broadcast_service import BroadcastService, ExportService, run_broadcast_job
from shared.services.chat_service import ChatService
from shared.services.order_line_service import OrderLineService
from shared.services.stats_service import StatsService
from shared.services.subscription_service import SubscriptionService
from shared.services.sync_service import FAST_QUERY_SYNC, SyncResult, sync_before_query_in_thread
from shared.chat_display import chat_display_name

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
    short = (sub.short_name or "").strip()
    return SubscriptionOut(
        id=str(sub.id),
        chat_id=str(chat.id),
        name=chat.name,
        short_name=short,
        display_name=chat_display_name(chat.name, short),
        status="collecting" if sub.enabled else "active",
        last_message_at=last_at,
        last_message_preview=chat.last_message_preview or "",
        catalog_auto_sync=sub.catalog_auto_sync,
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
            short_name=short or "",
            display_name=chat_display_name(chat.name, short),
            last_message_preview=chat.last_message_preview or "",
            subscribed=subscribed,
        )
        for chat, subscribed, short in pairs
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


@router.patch("/subscriptions/{chat_id}/short-name", response_model=SubscriptionOut)
def update_subscription_short_name(
    chat_id: UUID,
    body: SubscriptionShortNameUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> SubscriptionOut:
    sub = SubscriptionService(db).update_short_name(user.id, chat_id, body.short_name)
    chat = db.get(Chat, chat_id)
    if chat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="群不存在")
    return _sub_out(sub, chat)


@router.patch("/subscriptions/{chat_id}/catalog-auto-sync", response_model=SubscriptionOut)
def update_subscription_catalog_auto_sync(
    chat_id: UUID,
    body: SubscriptionCatalogAutoSyncUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> SubscriptionOut:
    sub = SubscriptionService(db).update_catalog_auto_sync(user.id, chat_id, body.enabled)
    chat = db.get(Chat, chat_id)
    if chat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="群不存在")
    return _sub_out(sub, chat)


@router.get("/home/summary", response_model=HomeSummaryOut)
async def home_summary(
    sync: bool = Query(default=False, description="下拉刷新时仅同步群消息（不解析）"),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> HomeSummaryOut:
    chat_ids = SubscriptionService(db).chat_ids_for_user(user.id)
    if sync and chat_ids:
        await asyncio.to_thread(sync_before_query_in_thread, user.id, chat_ids, **FAST_QUERY_SYNC)
    data = SubscriptionService(db).home_summary(user.id)
    return HomeSummaryOut(
        today_orders=data["today_orders"],
        today_income=data["today_income"],
        pending_review=data["pending_review"],
        product_rows=[StatsSummaryRowOut(**r) for r in data.get("product_rows", [])],
    )


@router.get("/stats/summary", response_model=StatsSummaryOut)
async def stats_summary(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    sync: bool = Query(default=True, description="查询前是否同步最新消息（不解析，解析在入库/重置时进行）"),
    only_published_today: bool = Query(default=False, description="仅统计当日开团产品"),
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
    published_on = datetime.now(ZoneInfo("Asia/Shanghai")).date() if only_published_today else None
    rows, total = StatsService(db).summary_rows(
        user.id, ids, d_from, d_to, published_on=published_on
    )
    pending = StatsService(db).pending_review_count(
        user.id, ids, d_from, d_to, published_on=published_on
    )
    parse_pending = StatsService(db).pending_parse_count(user.id, ids)
    parse_pending_in_range = StatsService(db).pending_parse_count_in_range(
        user.id, ids, d_from, d_to
    )
    return StatsSummaryOut(
        rows=[StatsSummaryRowOut(**r) for r in rows],
        total_amount=total,
        pending_review_count=pending,
        parse_pending_count=parse_pending,
        parse_pending_in_range=parse_pending_in_range,
        sync=_sync_out(sync_result) if sync_result else None,
    )


@router.get("/stats/orders", response_model=OrderListResponse)
async def stats_orders(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    product: str = Query(default=""),
    order_source: str = Query(default="", description="wechat_group|mini_shop，空=仅群接龙"),
    include_children: bool = Query(default=False, description="含下级帮卖小程序订单"),
    sync: bool = Query(default=True, description="查询前是否同步最新消息（不解析，解析在入库/重置时进行）"),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderListResponse:
    ids = parse_uuid_list(chat_ids)
    d_from = parse_date(from_)
    d_to = parse_date(to)
    svc = OrderLineService(db)
    stats = StatsService(db)

    if order_source == "mini_shop":
        lines, products = stats.seller_order_lines(
            user.id,
            d_from,
            d_to,
            include_children=include_children,
            order_source="mini_shop",
            product=product or None,
        )
        stale = False
    else:
        if sync and ids:
            await asyncio.to_thread(
                sync_before_query_in_thread, user.id, ids, **FAST_QUERY_SYNC
            )
        lines, products = stats.order_lines(
            user.id, ids, d_from, d_to, product=product or None
        )
        stale = stats.is_stale(user.id, ids, d_from, d_to)

    return OrderListResponse(
        items=[OrderLineOut(**row) for row in svc.lines_to_out(lines, user_id=user.id)],
        total=len(lines),
        stats_stale=stale,
        products=products,
    )


@router.get("/stats/pending", response_model=OrderListResponse)
async def stats_pending_orders(
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    sync: bool = Query(default=True, description="查询前是否同步最新消息（不解析，解析在入库/重置时进行）"),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderListResponse:
    ids = parse_uuid_list(chat_ids)
    if not ids:
        ids = SubscriptionService(db).chat_ids_for_user(user.id)
    d_from = parse_date(from_)
    d_to = parse_date(to)
    if sync and ids:
        await asyncio.to_thread(
            sync_before_query_in_thread, user.id, ids, **FAST_QUERY_SYNC
        )
    svc = OrderLineService(db)
    lines = StatsService(db).pending_order_lines(user.id, ids, d_from, d_to)
    return OrderListResponse(
        items=[OrderLineOut(**row) for row in svc.lines_to_out(lines, user_id=user.id)],
        total=len(lines),
        stats_stale=False,
        products=[],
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


@router.post("/stats/reparse", response_model=StatsReparseOut)
async def stats_reparse(
    background: BackgroundTasks,
    chat_ids: str = Query(default=""),
    from_: str = Query(alias="from"),
    to: str = Query(),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> StatsReparseOut:
    from analyzer.pipeline import AnalyzerPipeline, run_reparse_pending_in_thread

    ids = parse_uuid_list(chat_ids)
    if not ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择群聊")
    d_from = parse_date(from_)
    d_to = parse_date(to)
    resolved_ids = StatsService(db)._resolve_chat_ids(user.id, ids)
    if not resolved_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无有效订阅群")

    def _queue():
        from shared.db.session import get_session_factory

        thread_db = get_session_factory()()
        try:
            pipe = AnalyzerPipeline(thread_db, use_llm_fallback=True)
            return pipe.queue_reparse_in_range(
                chat_ids=resolved_ids,
                date_from=d_from,
                date_to=d_to,
                user_id=user.id,
            )
        finally:
            thread_db.close()

    deleted_lines, queued = await asyncio.to_thread(_queue)
    if queued:
        from shared.services.reparse_progress import publish as publish_reparse_progress

        publish_reparse_progress(
            user.id,
            total=queued,
            done=0,
            pending=queued,
            status="running",
            date_from=d_from,
            date_to=d_to,
        )
        background.add_task(
            run_reparse_pending_in_thread,
            user.id,
            resolved_ids,
            queued,
            d_from,
            d_to,
        )
        StatsService(db).mark_stale(user.id)
    return StatsReparseOut(
        messages_queued=queued,
        parsed=0,
        skipped=0,
        failed=0,
        order_lines=0,
        deleted_lines=deleted_lines,
        background=queued > 0,
    )


@router.websocket("/stats/reparse/ws")
async def reparse_progress_ws(websocket: WebSocket, token: str = Query(...)) -> None:
    """重置重跑进度推送（Redis pub/sub → WebSocket）。"""
    import redis.asyncio as aioredis

    from api.deps import _user_from_access_token
    from shared.config import get_settings
    from shared.db.session import get_session_factory
    from shared.models.user import UserStatus
    from shared.services.reparse_progress import channel_for_user, load_snapshot
    from shared.services.trial_service import is_trial_active

    db = get_session_factory()()
    try:
        user = _user_from_access_token(db, token)
        if user.status != UserStatus.ACTIVE or not is_trial_active(user):
            await websocket.close(code=4403)
            return
    except HTTPException:
        await websocket.close(code=4401)
        return
    finally:
        db.close()

    await websocket.accept()
    snap = load_snapshot(user.id)
    if snap:
        await websocket.send_text(json.dumps(snap, ensure_ascii=False))
    r = aioredis.from_url(get_settings().redis_url, decode_responses=True)
    pubsub = r.pubsub()
    channel = channel_for_user(user.id)
    await pubsub.subscribe(channel)
    try:
        async for message in pubsub.listen():
            if message.get("type") == "message":
                await websocket.send_text(message["data"])
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
        await r.aclose()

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


@router.get("/order-lines/{line_id}", response_model=OrderLineBundleOut)
def get_order_line(
    line_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderLineBundleOut:
    svc = OrderLineService(db)
    lines, raw_text = svc.get_bundle(user.id, line_id)
    return OrderLineBundleOut(
        items=[OrderLineOut(**row) for row in svc.lines_to_out(lines, user_id=user.id)],
        raw_text=raw_text,
    )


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
    return OrderLineOut(**svc.line_to_out(line, user_id=user.id))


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
    return OrderLineOut(**svc.line_to_out(line, user_id=user.id))


@router.delete("/order-lines/{line_id}", status_code=204)
def delete_order_line(
    line_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> None:
    OrderLineService(db).soft_delete(user.id, line_id)


@router.post("/order-lines/{line_id}/approve", response_model=OrderLineOut)
def approve_order_line(
    line_id: UUID,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> OrderLineOut:
    svc = OrderLineService(db)
    line = svc.approve_review(user.id, line_id)
    return OrderLineOut(**svc.line_to_out(line, user_id=user.id))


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
