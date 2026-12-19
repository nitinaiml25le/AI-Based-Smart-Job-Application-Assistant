import hashlib
import hmac
import os
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Deque, Dict, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import SecurityAuditLog, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

_INJECTION_RE = re.compile(
    r"(ignore\s+(?:all\s+)?previous\s+instructions|disregard\s+system\s+prompt|"
    r"<\|im_start\|>|<\|system\|>|system\s*:\s*you\s+are\s+now)",
    re.IGNORECASE,
)


def sanitize_untrusted_text(text: str, max_len: int = 4000) -> str:
    """Strip common prompt-injection markers from untrusted resume/JD/code text."""
    cleaned = _INJECTION_RE.sub("[filtered-directive]", text or "")
    return cleaned[:max_len]


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 180, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> bool:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


api_rate_limiter = SlidingWindowRateLimiter(max_requests=240, window_seconds=60)


async def log_security_audit(
    db: AsyncSession,
    user_id: Optional[int],
    action: str,
    resource: str = "",
    status_label: str = "SUCCESS",
    detail: str = "",
) -> None:
    try:
        db.add(
            SecurityAuditLog(
                user_id=user_id,
                action=action[:120],
                resource=resource[:120],
                status=status_label[:30],
                detail=(detail or "")[:1000],
            )
        )
        await db.flush()
    except Exception:
        pass


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${salt}${dk}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        scheme, salt, expected_hex = hashed_password.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 120_000
        ).hex()
        return hmac.compare_digest(dk, expected_hex)
    except Exception:
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if user is None:
        raise credentials_exception
    return user
