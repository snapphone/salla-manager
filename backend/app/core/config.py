from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "Salla Manager API"
    app_env: str = "development"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"])

    api_key: SecretStr = Field(repr=False)
    database_url: str = Field(repr=False)
    oauth_encryption_key: SecretStr | None = Field(default=None, repr=False)

    # Keep this key separate from API_KEY and OAUTH_ENCRYPTION_KEY.
    # Optional at startup so existing service integrations keep running;
    # staff-auth endpoints fail closed until it is configured.
    jwt_secret_key: SecretStr | None = Field(default=None, repr=False)
    jwt_issuer: str = "salla-manager"
    jwt_audience: str = "salla-manager-dashboard"
    access_token_minutes: int = Field(default=15, ge=5, le=60)
    refresh_token_days: int = Field(default=14, ge=1, le=90)

    # Salla Partner app configuration. App ID is public; client credentials
    # remain server-side and are never returned to the dashboard.
    salla_app_id: str | None = Field(default=None, repr=False)
    salla_client_id: str | None = Field(default=None, repr=False)
    salla_client_secret: SecretStr | None = Field(default=None, repr=False)
    salla_oauth_token_url: str = "https://accounts.salla.sa/oauth2/token"
    salla_api_base_url: str = "https://api.salla.dev/admin/v2"
    salla_webhook_secret: SecretStr | None = Field(default=None, repr=False)
    salla_webhook_secret_previous: SecretStr | None = Field(default=None, repr=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
