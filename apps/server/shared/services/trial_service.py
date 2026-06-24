"""新用户试用与访问权限。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from shared.models.user import User, UserRole
from shared.services.settings_service import SettingsService


def trial_days(db: Session) -> int:
    raw = SettingsService(db).get_plain_values("app").get("trial_days") or "7"
    try:
        return max(1, int(raw))
    except ValueError:
        return 7


def trial_ends_at_for_new_user(db: Session, *, role: str) -> datetime | None:
    """超管不限期；团长注册起算试用截止。"""
    if role == UserRole.SUPER_ADMIN:
        return None
    days = trial_days(db)
    return datetime.now(timezone.utc) + timedelta(days=days)


def is_trial_active(user: User, *, now: datetime | None = None) -> bool:
    if user.trial_ends_at is None:
        return True
    current = now or datetime.now(timezone.utc)
    ends = user.trial_ends_at
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=timezone.utc)
    return ends > current


def extend_trial_from(user: User, days: int, *, now: datetime | None = None) -> datetime:
    """从当前有效截止日或此刻起延长试用；过期则从此刻重算。"""
    current = now or datetime.now(timezone.utc)
    base = user.trial_ends_at
    if base is not None:
        if base.tzinfo is None:
            base = base.replace(tzinfo=timezone.utc)
        if base <= current:
            base = current
    else:
        base = current
    user.trial_ends_at = base + timedelta(days=days)
    return user.trial_ends_at


def trial_days_remaining(user: User, *, now: datetime | None = None) -> int | None:
    if user.trial_ends_at is None:
        return None
    if not is_trial_active(user, now=now):
        return 0
    current = (now or datetime.now(timezone.utc)).date()
    ends = user.trial_ends_at
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=timezone.utc)
    return max(0, (ends.date() - current).days)
