"""WechatKit Webhook 回调（无需 JWT）。"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from api.deps import get_database
from shared.services.wechat_kit_ingest import ingest_webhook_payload, verify_webhook_request

log = logging.getLogger(__name__)
router = APIRouter(tags=["wechat-kit"])


@router.post("/hooks/wechat-kit")
async def wechat_kit_webhook(
    request: Request,
    db: Session = Depends(get_database),
) -> dict:
    body_bytes = await request.body()
    body_text = body_bytes.decode("utf-8")
    timestamp = request.headers.get("X-Timestamp", "")
    signature = request.headers.get("X-Signature", "")
    if not verify_webhook_request(timestamp, body_text, signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="验签失败")
    try:
        payload = json.loads(body_text)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效 JSON") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效载荷")
    event = request.headers.get("X-WechatKit-Event", payload.get("event", ""))
    payload.setdefault("event", event)
    try:
        inserted = ingest_webhook_payload(db, payload)
    except Exception as exc:
        log.exception("wechat-kit webhook ingest failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    return {"ok": True, "inserted": inserted}
