from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.settings import (
    SettingGroupUpdate,
    SettingGroupValues,
    SettingsListResponse,
    SettingsSchemaResponse,
)
from shared.integrations.wechat_kit_settings import invalidate_kit_settings_cache
from shared.services.settings_service import SettingsService

router = APIRouter(prefix="/settings", tags=["admin-settings"])


def _after_settings_saved(db: Session, group: str) -> None:
    invalidate_kit_settings_cache()
    if group not in ("wechat_kit", "app"):
        return
    from shared.integrations.wechat_kit_config import load_wechat_kit_config
    from shared.services.wechat_kit_sync import WechatKitSubscriptionSync

    cfg = load_wechat_kit_config()
    if not cfg.is_remote:
        return
    WechatKitSubscriptionSync(db).sync()


@router.get("/schema", response_model=SettingsSchemaResponse)
def get_settings_schema(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> SettingsSchemaResponse:
    """配置项字段定义（供管理端表单渲染）。"""
    return SettingsService(db).get_schema()


@router.get("", response_model=SettingsListResponse)
def list_settings(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> SettingsListResponse:
    """获取全部配置（密钥脱敏）。"""
    svc = SettingsService(db)
    svc.ensure_seed()
    return svc.list_all(reveal_secrets=False)


@router.get("/{group}", response_model=SettingGroupValues)
def get_settings_group(
    group: str,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> SettingGroupValues:
    svc = SettingsService(db)
    svc.ensure_seed()
    result = svc.get_group(group)
    if not result:
        raise HTTPException(status_code=404, detail=f"未知配置组: {group}")
    return result


@router.put("/{group}", response_model=SettingGroupValues)
def update_settings_group(
    group: str,
    body: SettingGroupUpdate,
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> SettingGroupValues:
    svc = SettingsService(db)
    svc.ensure_seed()
    result = svc.update_group(group, body)
    if not result:
        raise HTTPException(status_code=404, detail=f"未知配置组: {group}")
    _after_settings_saved(db, group)
    return result
