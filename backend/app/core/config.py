"""
Configuration settings for the application
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings"""
    
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost/lifelong_med_tracker"
    DATABASE_URL_TEST: str = "postgresql://user:password@localhost/lifelong_med_tracker_test"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # JWT
    JWT_SECRET_KEY: str = "super-secret-jwt-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_TIME: int = 3600  # 1 hour
    REFRESH_TOKEN_EXPIRATION_TIME: int = 86400  # 24 hours
    
    # Google AI
    GOOGLE_API_KEY: str = ""
    
    # Google Cloud Storage
    GOOGLE_CLOUD_PROJECT: str = ""
    GOOGLE_CLOUD_BUCKET: str = ""
    GOOGLE_APPLICATION_CREDENTIALS: str = ""
    
    # Encryption
    ENCRYPTION_KEY: str = "your-32-byte-encryption-key-here!!"
    
    # Environment
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    
    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:19006"]
    
    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # File upload
    MAX_FILE_SIZE_MB: int = 10
    
    # Sentry
    SENTRY_DSN: str = ""
    
    # AI Safety
    AI_SAFETY_KEYWORDS: List[str] = [
        "dosage", "dose", "prescribe", "diagnose", "treatment",
        "liều", "kê đơn", "chẩn đoán", "điều trị"
    ]
    
    # Report expiration
    REPORT_EXPIRY_HOURS: int = 72
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()