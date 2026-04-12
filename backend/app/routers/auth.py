"""认证路由:注册 / 登录 / 登出 / 改密 / me / 公开班级列表"""
import logging
import time
from collections import defaultdict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from app.deps import get_optional_user
from app.models import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    UserInfoResponse,
)
from app.services.auth import create_token
from app.services.database import get_pool, transaction
from app.services.password import async_hash_password, async_verify_password

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

# 简单内存速率限制: {ip: [(timestamp, ...)] }
_login_attempts: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_WINDOW = 60  # 秒
_RATE_LIMIT_MAX = 10  # 每 IP 每窗口最大尝试次数


def _check_rate_limit(client_ip: str) -> None:
    """检查登录速率限制,超限抛 429"""
    now = time.monotonic()
    attempts = _login_attempts[client_ip]
    # 清理过期记录
    _login_attempts[client_ip] = [t for t in attempts if now - t < _RATE_LIMIT_WINDOW]
    if len(_login_attempts[client_ip]) >= _RATE_LIMIT_MAX:
        raise HTTPException(status_code=429, detail="登录尝试过于频繁,请稍后再试")
    _login_attempts[client_ip].append(now)


@router.post("/register", response_model=RegisterResponse)
async def register(req: RegisterRequest) -> RegisterResponse:
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="密码最少 6 位")
    if not req.sno.strip() or not req.sname.strip():
        raise HTTPException(status_code=400, detail="学号和姓名不能为空")
    pwd_hash = await async_hash_password(req.password)
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT name FROM classes WHERE id=%s AND deleted_at IS NULL",
                (req.class_id,),
            )
            row = await cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="班级不存在或已删除")
            class_name = row[0]
            await cur.execute("SELECT id FROM users WHERE sno=%s", (req.sno,))
            if await cur.fetchone():
                raise HTTPException(status_code=409, detail="已注册,请直接登录")
            await cur.execute(
                "INSERT INTO users (role, sno, sname, password_hash, class_id, must_change_password) "
                "VALUES ('student', %s, %s, %s, %s, 0)",
                (req.sno, req.sname, pwd_hash, req.class_id),
            )
    return RegisterResponse(
        sno=req.sno,
        sname=req.sname,
        class_id=req.class_id,
        class_name=class_name,
    )


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest, request: Request) -> LoginResponse:
    _check_rate_limit(request.client.host if request.client else "unknown")
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            # 管理员优先匹配,避免 admin username = 学生 sno 时不确定
            await cur.execute(
                "SELECT id, role, password_hash, sname, class_id, must_change_password, is_active, sno, username "
                "FROM users WHERE "
                "(role='student' AND sno=%s) OR (role='admin' AND username=%s) "
                "ORDER BY role='admin' DESC LIMIT 1",
                (req.username, req.username),
            )
            row = await cur.fetchone()
    if not row or not await async_verify_password(req.password, row[2]):
        raise HTTPException(status_code=401, detail="学号或密码错误")
    if not row[6]:
        raise HTTPException(status_code=403, detail="账号已停用")
    user_id, role = row[0], row[1]
    db_sno = row[7]
    token, exp = create_token(user_id, role)
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE users SET login_count=login_count+1, last_active_at=UTC_TIMESTAMP() "
                "WHERE id=%s",
                (user_id,),
            )
    return LoginResponse(
        token=token,
        token_type="bearer",
        role=role,
        must_change_password=bool(row[5]),
        expires_at=exp.isoformat(),
        sno=db_sno if role == "student" else None,
        sname=row[3],
    )


@router.post("/change-password")
async def change_password(
    req: ChangePasswordRequest,
    user: Optional[dict] = Depends(get_optional_user),
) -> dict:
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail="新密码最少 6 位")
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT password_hash FROM users WHERE id=%s", (user["id"],))
            row = await cur.fetchone()
    if not row or not await async_verify_password(req.old_password, row[0]):
        raise HTTPException(status_code=401, detail="旧密码错误")
    new_hash = await async_hash_password(req.new_password)
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE users SET password_hash=%s, must_change_password=0, "
                "token_invalidate_at=UTC_TIMESTAMP() WHERE id=%s",
                (new_hash, user["id"]),
            )
    return {"ok": True, "must_change_password": False}


@router.post("/logout")
async def logout(user: Optional[dict] = Depends(get_optional_user)) -> dict:
    if not user:
        return {"ok": True}
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE users SET token_invalidate_at=UTC_TIMESTAMP() WHERE id=%s",
                (user["id"],),
            )
    return {"ok": True}


@router.get("/me", response_model=UserInfoResponse)
async def get_me(user: Optional[dict] = Depends(get_optional_user)) -> UserInfoResponse:
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    class_name = None
    if user["class_id"]:
        pool = get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT name FROM classes WHERE id=%s", (user["class_id"],))
                row = await cur.fetchone()
                class_name = row[0] if row else None
    return UserInfoResponse(
        id=user["id"],
        role=user["role"],
        sno=user["sno"],
        username=user["username"],
        sname=user["sname"],
        class_id=user["class_id"],
        class_name=class_name,
        must_change_password=user["must_change_password"],
        is_active=user["is_active"],
    )


@router.get("/public-classes")
async def public_classes() -> dict:
    """供注册页显示可选班级列表,无需鉴权"""
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id, name FROM classes WHERE deleted_at IS NULL ORDER BY id"
            )
            rows = await cur.fetchall()
    return {"items": [{"id": r[0], "name": r[1]} for r in rows]}
