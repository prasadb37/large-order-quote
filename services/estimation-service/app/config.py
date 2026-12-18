from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables or a .env file (12-factor style)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "inventory"
    processing_days: int = 2   # pick, pack, QA when stock is available
    shipping_days: int = 3     # transit time to the customer
    seed_sample_data: bool = True


settings = Settings()
