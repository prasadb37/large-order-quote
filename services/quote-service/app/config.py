from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://quotes:quotes@localhost:5432/quotes"
    estimation_service_url: str = "http://localhost:8001"
    estimation_timeout_seconds: float = 5.0


settings = Settings()
