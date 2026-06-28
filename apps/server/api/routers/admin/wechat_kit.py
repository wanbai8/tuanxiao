"""管理端 WechatKit 运维接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.integrations.wechat_kit_bridge import get_config, health as kit_health
from shared.integrations.wechat_kit_settings import invalidate_kit_settings_cache
from shared.models.user import User
from shared.services.wechat_kit_sync import WechatKitSubscriptionSync

router = APIRouter(prefix="/wechat-kit", tags=["admin-wechat-kit"])


class WechatKitStatusResponse(BaseModel):
    enabled: bool
    source: str
    base_url: str
    subscription_id: str
    health: dict
    callback_url: str = ""


class WechatKitSyncResponse(BaseModel):
    ok: bool
    subscription_id: str | None = None
    message: str = ""


@router.get("/status", response_model=WechatKitStatusResponse)
def wechat_kit_status(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> WechatKitStatusResponse:
    invalidate_kit_settings_cache()
    cfg = get_config()
    callback = ""
    if cfg.is_remote:
        try:
            callback = WechatKitSubscriptionSync(db).callback_url()
        except Exception:
            callback = ""
    payload = kit_health()
    return WechatKitStatusResponse(
        enabled=cfg.is_remote,
        source=cfg.source,
        base_url=cfg.base_url,
        subscription_id=cfg.subscription_id,
        health=payload,
        callback_url=callback,
    )


@router.post("/sync", response_model=WechatKitSyncResponse)
def wechat_kit_sync(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> WechatKitSyncResponse:
    invalidate_kit_settings_cache()
    cfg = get_config()
    if not cfg.is_remote:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请先在系统配置 → WechatKit 中开启并填写地址与密钥",
        )
    sub_id = WechatKitSubscriptionSync(db).sync()
    if not sub_id:
        return WechatKitSyncResponse(ok=False, message="同步失败，请检查公网地址与 WechatKit 连通性")
    invalidate_kit_settings_cache()
    return WechatKitSyncResponse(
        ok=True,
        subscription_id=sub_id,
        message="Webhook 订阅已同步",
    )
