from shared.models.user import User
from shared.schemas.auth import UserPublic
from shared.services.trial_service import is_trial_active, trial_days_remaining


def user_to_public(user: User) -> UserPublic:
    active = is_trial_active(user)
    return UserPublic(
        id=user.id,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        phone=user.phone,
        role=user.role,
        status=user.status,
        trial_ends_at=user.trial_ends_at,
        trial_active=active,
        trial_days_remaining=trial_days_remaining(user) if user.trial_ends_at else None,
    )
