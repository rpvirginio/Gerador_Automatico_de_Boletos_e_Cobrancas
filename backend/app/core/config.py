from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/billing"
    redis_url: str = "redis://localhost:6379/0"
    default_currency: str = "BRL"
    api_title: str = "Gerador de Cobrancas"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
