from dotenv import load_dotenv
from pydantic_settings import BaseSettings,SettingsConfigDict

load_dotenv()

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra="ignore", env_file_encoding='utf-8')
    GOOGLE_API_KEY: str
    DATABASE_URL_DEV: str
    DATABASE_URL_PROD: str
    LANGSMITH_TRACING: bool
    LANGSMITH_ENDPOINT: str
    LANGSMITH_API_KEY: str
    LANGSMITH_PROJECT: str
    GEOCODING_API_KEY: str  
    S3_BUCKET_NAME: str
    
    # Database Settings
    DB_HOST: str | None = None
    DB_NAME: str | None = None
    DB_USER: str | None = None
    DB_PASS: str | None = None
    DB_PORT: str | None = "5432"

settings = Settings()
    