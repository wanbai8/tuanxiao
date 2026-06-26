from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# config/.env 位于 apps/server 上三级
_CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_CONFIG_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://tuanxiao:tuanxiao@127.0.0.1:5433/tuanxiao"
    redis_url: str = "redis://127.0.0.1:6380/0"

    app_env: str = "development"
    app_secret: str = "change-me"
    admin_username: str = "admin"
    admin_password: str = "change-me"
    encryption_key: str = ""

    cors_origins: str = "http://localhost:5173"

    # Cursor Agent SDK（解析用，勿提交到 git）
    cursor_api_key: str = ""

    # WechatKit HTTP 桥（Mac :8765，见 docs/WECHAT_KIT_GAP_APIS.md）
    wechat_kit_base_url: str = ""
    wechat_kit_api_secret: str = ""
    wechat_kit_api_key_id: str = ""
    wechat_kit_webhook_secret: str = ""
    wechat_kit_callback_url: str = ""
    wechat_kit_force_send: bool = True
    wechat_kit_timeout_sec: int = 120

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
