from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    collector_provider: str = Field(default="mock", alias="COLLECTOR_PROVIDER")
    scraper_api_key: str | None = Field(default=None, alias="SCRAPER_API_KEY")
    cors_origins_str: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")
    instagram_model_dir: str = Field(default="../instagram", alias="INSTAGRAM_MODEL_DIR")

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins_str.split(",") if origin.strip()]

settings = Settings()
