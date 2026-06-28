"""WechatKit Webhook 回调（消息订阅推送）。"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status

from shared.db.session import get_session_factory
from shared.integrations.wechat_kit_auth import verify_webhook_signature
from shared.integrations.wechat_kit_bridge import get_config
from shared.services.settings_service import SettingsService
from shared.services.wechat_webhook_service import WechatWebhookService

log = logging.getLogger(__name__)
router = APIRouter(tags=["wechat-kit-webhook"])


@router.post("/api/v1/hooks/wechat-kit")
async def wechat_kit_webhook(
    request: Request,
    x_timestamp: Annotated[str | None, Header()] = None,
    x_signature: Annotated[str | None, Header()] = None,
    x_wechatkit_event: Annotated[str | None, Header(alias="X-WechatKit-Event")] = None,
    x_wechatkit_subscription_id: Annotated[
        str | None, Header(alias="X-WechatKit-Subscription-Id")
    ] = None,
):
    raw = await request.body()
    body_text = raw.decode("utf-8") if raw else ""

    db = get_session_factory()()
    try:
        kit_values = SettingsService(db).get_plain_values("wechat_kit")
        config = get_config(kit_values)
        secret = config.webhook_verify_secret
        if not secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="未配置 WechatKit webhook 密钥",
            )
        err = verify_webhook_signature(secret, x_timestamp or "", body_text, x_signature or "")
        if err:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=err)

        payload = WechatWebhookService.parse_json_body(raw)
        if x_wechatkit_event and not payload.get("event"):
            payload["event"] = x_wechatkit_event
        if x_wechatkit_subscription_id and not payload.get("subscription_id"):
            payload["subscription_id"] = x_wechatkit_subscription_id

        inserted = WechatWebhookService(db).ingest_payload(payload)
        log.info(
            "WechatKit webhook event=%s sub=%s inserted=%s",
            payload.get("event"),
            payload.get("subscription_id"),
            inserted,
        )
        return {"ok": True, "inserted": inserted}
    finally:
        db.close()
