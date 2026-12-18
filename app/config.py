from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SUPABASE_URL: str
    SUPABASE_KEY: str
    OPENAI_API_KEY: str
    CRON_INTERVAL_MINUTES: int = 60
    REVIEW_BATCH_SIZE: int = 200

settings = Settings()

SUPABASE_URL = settings.SUPABASE_URL
SUPABASE_KEY = settings.SUPABASE_KEY
OPENAI_API_KEY = settings.OPENAI_API_KEY
CRON_INTERVAL_MINUTES = settings.CRON_INTERVAL_MINUTES
REVIEW_BATCH_SIZE = settings.REVIEW_BATCH_SIZE
