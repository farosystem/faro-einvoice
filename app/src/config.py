from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    FE_API_ENDPOINT: str | None = None
    FE_USER: str | None = None
    FE_USER_PASSWORD: str | None = None
    FE_CLIENT_CODE: str | None = None
    MONGO_URI: str | None = None
    FARO_EINVOICE_VERSION: str | None = None

    @field_validator("FE_API_ENDPOINT")
    @classmethod
    def validate_endpoint(cls, v):
        if not v.startswith("http"):
            raise ValueError("FE_API_ENDPOINT must start with http:// or https://")
        if not v.endswith("/"):
            v += "/"
        return v

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).parent.parent.parent / ".env"), env_file_encoding="utf-8"
    )


settings = Settings()
