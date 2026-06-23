from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    DATABASE_URL: str = Field("postgresql://shopee_user:shopee_password@localhost:5433/shopee_sentiment")
    REDIS_URL: str = Field("redis://localhost:6379/0")
    QDRANT_HOST: str = Field("localhost")
    QDRANT_PORT: int = Field(6333)
    DEEPSEEK_API_KEY: str = Field("your_key_here")
    DEEPSEEK_BASE_URL: str = Field("https://api.deepseek.com")
    PHOBERT_WEIGHTS_PATH: str = Field("./app/models/phobert_weights")

    @property
    def ASYNC_DATABASE_URL(self) -> str:
        # Convert postgresql:// to postgresql+asyncpg:// for async pg driver
        url = self.DATABASE_URL
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
