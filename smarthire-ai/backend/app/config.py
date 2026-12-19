from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "SmartHire AI"
    SECRET_KEY: str = "dev-secret-change-in-production-9f8e7d6c5b4a"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite+aiosqlite:///./smarthire.db"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    ADZUNA_COUNTRY: str = "in"
    RAPIDAPI_KEY: str = ""

    FRONTEND_URL: str = "http://localhost:5173"
    MAX_UPLOAD_MB: int = 5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_ai_live(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

    @property
    def is_jobs_live(self) -> bool:
        return bool((self.ADZUNA_APP_ID and self.ADZUNA_APP_KEY) or self.RAPIDAPI_KEY)


settings = Settings()
