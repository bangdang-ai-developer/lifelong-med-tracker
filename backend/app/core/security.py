"""
Security utilities including JWT, rate limiting, and encryption
"""
import redis
import time
from datetime import datetime, timedelta
from typing import Optional, Union
from passlib.context import CryptContext
from jose import JWTError, jwt
from cryptography.fernet import Fernet
import asyncio
import json

from app.core.config import settings

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Encryption
cipher_suite = Fernet(settings.ENCRYPTION_KEY.encode()[:32].ljust(32, b'='))

# Redis client for rate limiting
try:
    redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
except:
    redis_client = None


def hash_password(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(seconds=settings.JWT_EXPIRATION_TIME)
    
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict) -> str:
    """Create JWT refresh token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(seconds=settings.REFRESH_TOKEN_EXPIRATION_TIME)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> Optional[dict]:
    """Decode JWT token"""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError:
        return None


def encrypt_field(data: str) -> str:
    """Encrypt sensitive field data"""
    if not data:
        return ""
    return cipher_suite.encrypt(data.encode()).decode()


def decrypt_field(encrypted_data: str) -> str:
    """Decrypt sensitive field data"""
    if not encrypted_data:
        return ""
    try:
        return cipher_suite.decrypt(encrypted_data.encode()).decode()
    except:
        return ""


class RateLimiter:
    """Redis-based rate limiter"""
    
    def __init__(self):
        self.redis = redis_client
        self.limit = settings.RATE_LIMIT_PER_MINUTE
        self.window = 60  # 1 minute
    
    async def is_allowed(self, key: str) -> bool:
        """Check if request is allowed within rate limit"""
        if not self.redis:
            return True  # Allow if Redis is not available
        
        try:
            current_time = int(time.time())
            pipe = self.redis.pipeline()
            
            # Remove old entries
            pipe.zremrangebyscore(f"rate_limit:{key}", 0, current_time - self.window)
            
            # Count current requests
            pipe.zcard(f"rate_limit:{key}")
            
            # Add current request
            pipe.zadd(f"rate_limit:{key}", {current_time: current_time})
            
            # Set expiration
            pipe.expire(f"rate_limit:{key}", self.window)
            
            results = pipe.execute()
            request_count = results[1]
            
            return request_count < self.limit
        except:
            return True  # Allow if Redis operation fails


def check_ai_safety(text: str) -> list:
    """Check text for AI safety violations"""
    violations = []
    text_lower = text.lower()
    
    for keyword in settings.AI_SAFETY_KEYWORDS:
        if keyword.lower() in text_lower:
            violations.append(f"Contains restricted keyword: {keyword}")
    
    return violations


def sanitize_pii(text: str) -> str:
    """Basic PII sanitization for logging"""
    import re
    
    # Vietnamese phone patterns
    text = re.sub(r'(\+?84|0)[3-9]\d{8}', '[PHONE]', text)
    
    # Email patterns
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
    
    # ID numbers (Vietnamese format)
    text = re.sub(r'\b\d{9,12}\b', '[ID_NUMBER]', text)
    
    return text