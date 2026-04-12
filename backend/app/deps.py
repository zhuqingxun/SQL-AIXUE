"""FastAPI 依赖注入函数"""
from datetime import timezone
from typing import Optional

from fastapi import Depends, HTTPException

from app.services.auth import oauth2_scheme, decode_token
from app.services.database import get_pool


async def _load_user(user_id: int) -> Optional[dict]:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id, role, sno, username, sname, class_id, must_change_password, "
                "is_active, token_invalidate_at FROM users WHERE id=%s",
                (user_id,),
            )
            row = await cur.fetchone()
    if not row:
        return None
    return {
        "id": row[0],
        "role": row[1],
        "sno": row[2],
        "username": row[3],
        "sname": row[4],
        "class_id": row[5],
        "must_change_password": bool(row[6]),
        "is_active": bool(row[7]),
        "token_invalidate_at": row[8],
    }


async def get_optional_user(token: Optional[str] = Depends(oauth2_scheme)) -> Optional[dict]:
    """可选鉴权:无 token 返回 None,有 token 但无效则 401"""
    if not token:
        return None
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="token 无效或已过期")
    user = await _load_user(int(payload["sub"]))
    if not user or not user["is_active"]:
        raise HTTPException(status_code=401, detail="账号不存在或已停用")
    iat = payload.get("iat", 0)
    if user["token_invalidate_at"]:
        invalidate_ts = user["token_invalidate_at"].replace(tzinfo=timezone.utc).timestamp()
        # 使用 <= 避免同秒 login/logout 的 race: iat 和 invalidate_ts 都是秒级,
        # 同秒写入会导致 iat < invalidate_ts 为 False 而漏判失效
        if iat <= invalidate_ts:
            raise HTTPException(status_code=401, detail="token 已失效,请重新登录")
    return user


async def get_optional_verified_user(
    user: Optional[dict] = Depends(get_optional_user),
) -> Optional[dict]:
    """可选用户 + 强制改密检查: 匿名放行,登录态必须已完成强制改密"""
    if user and user.get("must_change_password"):
        raise HTTPException(status_code=403, detail="必须先修改初始密码")
    return user


async def require_user(user=Depends(get_optional_user)) -> dict:
    """必须登录,且已完成强制改密"""
    if not user:
        raise HTTPException(status_code=401, detail="请先登录")
    if user["must_change_password"]:
        raise HTTPException(status_code=403, detail="must_change_password")
    return user


async def require_student(user=Depends(require_user)) -> dict:
    if user["role"] != "student":
        raise HTTPException(status_code=403, detail="仅限学生访问")
    return user


async def require_admin(user=Depends(require_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="仅限管理员访问")
    return user
