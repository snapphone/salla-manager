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


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
