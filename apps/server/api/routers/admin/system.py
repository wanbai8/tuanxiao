from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.config import get_settings
from shared.integrations.cursor_agent_client import probe as probe_cursor_agent
from shared.integrations.http_client import async_client
from shared.models.user import User
from shared.schemas.admin import SystemProbe, SystemStatusResponse
from shared.services.admin_service import AdminService
from shared.integrations.wechat_kit_bridge import get_config, health as kit_health
from shared.services.settings_service import SettingsService

router = APIRouter(prefix="/system", tags=["admin-system"])


@router.get("/status", response_model=SystemStatusResponse)
async def system_status(
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> SystemStatusResponse:
    items: list[SystemProbe] = []
    items.append(SystemProbe(name="API", status="ok", detail="tuanxiao-api"))

    try:
        db.execute(text("SELECT 1"))
        items.append(SystemProbe(name="PostgreSQL", status="ok", detail="连接正常"))
    except Exception as exc:
        items.append(SystemProbe(name="PostgreSQL", status="fail", detail=str(exc)))

    try:
        import redis

        r = redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
        r.ping()
        items.append(SystemProbe(name="Redis", status="ok", detail=get_settings().redis_url))
    except Exception as exc:
        items.append(SystemProbe(name="Redis", status="fail", detail=str(exc)))

    col_status, col_detail = AdminService(db).collector_status()
    items.append(SystemProbe(name="Collector", status=col_status, detail=col_detail))

    cursor_cfg = SettingsService(db).get_plain_values("cursor_agent")
    cursor_enabled = (cursor_cfg.get("enabled") or "true").strip().lower() in ("1", "true", "yes", "on")
    if cursor_enabled:
        cur_status, cur_detail = probe_cursor_agent()
        model = (cursor_cfg.get("model") or "composer-2.5").strip()
        items.append(
            SystemProbe(
                name="Cursor Agent",
                status=cur_status,
                detail=f"{model} — {cur_detail}",
            )
        )
    else:
        items.append(SystemProbe(name="Cursor Agent", status="unknown", detail="管理端已关闭"))

    ollama = SettingsService(db).get_plain_values("ollama")
    base = (ollama.get("base_url") or "").strip()
    if base:
        try:
            async with async_client(timeout=3.0) as client:
                resp = await client.get(f"{base.rstrip('/')}/api/tags")
            items.append(
                SystemProbe(
                    name="Ollama",
                    status="ok" if resp.is_success else "fail",
                    detail=base,
                )
            )
        except Exception as exc:
            items.append(SystemProbe(name="Ollama", status="fail", detail=f"{base} ({exc})"))
    else:
        items.append(SystemProbe(name="Ollama", status="unknown", detail="未配置"))

    app_cfg = SettingsService(db).get_plain_values("app")
    tunnel = (app_cfg.get("tunnel_public_url") or "").strip()
    if tunnel:
        try:
            async with async_client(timeout=5.0) as client:
                resp = await client.get(f"{tunnel.rstrip('/')}/health")
            items.append(
                SystemProbe(
                    name="公网隧道",
                    status="ok" if resp.is_success else "fail",
                    detail=tunnel,
                )
            )
        except Exception as exc:
            items.append(SystemProbe(name="公网隧道", status="fail", detail=f"{tunnel} ({exc})"))
    else:
        items.append(SystemProbe(name="公网隧道", status="unknown", detail="未配置"))

    kit_values = SettingsService(db).get_plain_values("wechat_kit")
    kit_cfg = get_config(kit_values)
    if kit_cfg.is_remote:
        payload = kit_health(kit_values)
        ok = bool(payload.get("ok"))
        sub = kit_cfg.subscription_id or "未注册"
        items.append(
            SystemProbe(
                name="WechatKit",
                status="ok" if ok else "fail",
                detail=f"管理端 · {kit_cfg.base_url} · sub={sub}",
            )
        )
    else:
        payload = kit_health(kit_values)
        mode = payload.get("mode", "cli")
        items.append(
            SystemProbe(
                name="WechatKit",
                status="ok" if payload.get("ok") else "unknown",
                detail=f"本机 {mode}",
            )
        )

    return SystemStatusResponse(items=items)
