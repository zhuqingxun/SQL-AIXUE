"""密码哈希与校验(bcrypt)"""
import asyncio
import bcrypt

MAX_PASSWORD_BYTES = 72


def hash_password(plain: str) -> str:
    """对明文密码进行 bcrypt 哈希(同步版本,仅限启动阶段使用)"""
    if len(plain.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("密码过长(最多 72 字节)")
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


async def async_hash_password(plain: str) -> str:
    """对明文密码进行 bcrypt 哈希(异步版本,不阻塞事件循环)"""
    return await asyncio.to_thread(hash_password, plain)


def verify_password(plain: str, hashed: str) -> bool:
    """验证明文密码是否匹配哈希(同步版本)"""
    if len(plain.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


async def async_verify_password(plain: str, hashed: str) -> bool:
    """验证明文密码是否匹配哈希(异步版本,不阻塞事件循环)"""
    return await asyncio.to_thread(verify_password, plain, hashed)
