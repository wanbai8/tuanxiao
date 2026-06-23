from __future__ import annotations

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.models.user import User, UserRole, UserStatus
from shared.services.settings_service import SettingsService


WECHAT_CODE2SESSION = "https://api.weixin.qq.com/sns/jscode2session"


class WxAuthService:
    def __init__(self, db: Session):
        self.db = db

    async def login_with_code(self, code: str) -> User:
        openid, unionid = await self._resolve_openid(code)
        user = self.db.execute(select(User).where(User.openid == openid)).scalar_one_or_none()
        if user is None:
            user = User(
                openid=openid,
                unionid=unionid or None,
                nickname=self._default_nickname(openid),
                role=self._resolve_role(openid),
                status=self._resolve_status(openid),
            )
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
        else:
            if unionid and not user.unionid:
                user.unionid = unionid
                self.db.commit()
                self.db.refresh(user)
        return user

    async def _resolve_openid(self, code: str) -> tuple[str, str]:
        cfg = SettingsService(self.db).get_plain_values("wechat_mini")
        app_id = (cfg.get("app_id") or "").strip()
        app_secret = (cfg.get("app_secret") or "").strip()

        if app_id and app_secret:
            return await self._wechat_code2session(app_id, app_secret, code)

        if not get_settings().is_production:
            safe = code.replace(" ", "")[:32] or "local"
            return f"dev_{safe}", ""

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="微信小程序 AppID/AppSecret 未配置，请在管理端设置",
        )

    async def _wechat_code2session(self, app_id: str, app_secret: str, code: str) -> tuple[str, str]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                WECHAT_CODE2SESSION,
                params={
                    "appid": app_id,
                    "secret": app_secret,
                    "js_code": code,
                    "grant_type": "authorization_code",
                },
            )
        data = resp.json()
        if data.get("errcode"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"微信登录失败: {data.get('errmsg', data.get('errcode'))}",
            )
        openid = data.get("openid")
        if not openid:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="微信未返回 openid")
        return openid, data.get("unionid") or ""

    def _default_nickname(self, openid: str) -> str:
        return f"团长{openid[-4:]}"

    def _super_admin_openids(self) -> set[str]:
        cfg = SettingsService(self.db).get_plain_values("app")
        raw = (cfg.get("super_admin_openids") or "").strip()
        if not raw:
            return set()
        return {x.strip() for x in raw.split(",") if x.strip()}

    def _resolve_role(self, openid: str) -> str:
        if openid in self._super_admin_openids():
            return UserRole.SUPER_ADMIN
        return UserRole.LEADER

    def _resolve_status(self, openid: str) -> str:
        if openid in self._super_admin_openids():
            return UserStatus.ACTIVE
        # 开发环境首个 dev 用户自动通过，便于联调
        if openid.startswith("dev_") and not get_settings().is_production:
            return UserStatus.ACTIVE
        return UserStatus.PENDING
