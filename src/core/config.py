from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    tg_token: str
    tg_admin_pwd: str
    database_url: str = Field(
        default="postgresql+psycopg://app_user:app_password@localhost:5432/coursework_db"
    )
    test_database_url: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
