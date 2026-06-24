from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.models.admin_account import AdminAccount
from shared.models.user import User, UserRole, UserStatus
from shared.security.password import hash_password, verify_password
from shared.services.jwt_service import create_access_token
from shared.services.settings_service import SettingsService


class AdminAuthService:
    def __init__(self, db: Session):
        self.db = db

    def ensure_bootstrap(self) -> None:
        """首次启动：用 config/.env 的 ADMIN_USERNAME/PASSWORD 创建超管账号。"""
        exists = self.db.execute(select(AdminAccount.id).limit(1)).scalar_one_or_none()
        if exists:
            return
        settings = get_settings()
        username = settings.admin_username.strip()
        password = settings.admin_password
        if not username or not password:
            return
        self._create_account(username=username, password=password, nickname="管理员")

    def login(self, username: str, password: str) -> tuple[User, str, int]:
        account = self.db.execute(
            select(AdminAccount).where(AdminAccount.username == username.strip())
        ).scalar_one_or_none()
        if account is None or not account.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
        if not verify_password(password, account.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

        user = self.db.get(User, account.user_id)
        if user is None or user.role != UserRole.SUPER_ADMIN or user.status != UserStatus.ACTIVE:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号无管理权限")

        hours = self._jwt_expire_hours()
        token, expires_in = create_access_token(user_id=user.id, openid=user.openid, expire_hours=hours)
        return user, token, expires_in

    def change_password(self, user_id: UUID, current: str, new: str) -> None:
        account = self.db.execute(
            select(AdminAccount).where(AdminAccount.user_id == user_id)
        ).scalar_one_or_none()
        if account is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="管理账号不存在")
        if not verify_password(current, account.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前密码不正确")
        account.password_hash = hash_password(new)
        self.db.commit()

    def _create_account(self, *, username: str, password: str, nickname: str) -> AdminAccount:
        openid = f"admin:{username}"
        user = self.db.execute(select(User).where(User.openid == openid)).scalar_one_or_none()
        if user is None:
            user = User(
                openid=openid,
                nickname=nickname,
                role=UserRole.SUPER_ADMIN,
                status=UserStatus.ACTIVE,
            )
            self.db.add(user)
            self.db.flush()
        else:
            user.role = UserRole.SUPER_ADMIN
            user.status = UserStatus.ACTIVE

        account = AdminAccount(
            username=username,
            password_hash=hash_password(password),
            user_id=user.id,
            is_active=True,
        )
        self.db.add(account)
        self.db.commit()
        self.db.refresh(account)
        return account

    def _jwt_expire_hours(self) -> int:
        raw = SettingsService(self.db).get_plain_values("app").get("jwt_expire_hours") or "168"
        try:
            return max(1, int(raw))
        except ValueError:
            return 168
