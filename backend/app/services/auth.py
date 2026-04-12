"""JWT 编解码 + OAuth2 scheme"""
from datetime import datetime, time, timedelta, timezone
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError

from app.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _next_midnight_utc() -> datetime:
    now = datetime.now(timezone.utc)
    return datetime.combine((now + timedelta(days=1)).date(), time.min, tzinfo=timezone.utc)


def create_token(user_id: int, role: str) -> tuple[str, datetime]:
    """创建 JWT token,exp 为次日 UTC 00:00"""
    exp = _next_midnight_utc()
    iat = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": int(exp.timestamp()),
        "iat": int(iat.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, exp


def decode_token(token: str) -> dict:
    """解码并校验 JWT"""
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as e:
        raise ValueError(f"invalid token: {e}")
