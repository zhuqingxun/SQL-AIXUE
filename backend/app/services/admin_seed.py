"""启动时初始化管理员账号"""
import logging

from app.config import settings
from app.services.database import get_pool
from app.services.password import hash_password

logger = logging.getLogger(__name__)


async def seed_admin() -> None:
    if not settings.ADMIN_USERNAME or not settings.ADMIN_DEFAULT_PASSWORD:
        logger.warning("未配置 ADMIN_USERNAME/ADMIN_DEFAULT_PASSWORD,跳过管理员初始化")
        return
    if settings.ADMIN_DEFAULT_PASSWORD == "admin":
        import os
        if os.getenv("RAILWAY_ENVIRONMENT_NAME"):
            raise RuntimeError(
                "[安全] 生产环境禁止使用默认管理员密码 'admin'。"
                "请在 Railway 环境变量中设置 ADMIN_DEFAULT_PASSWORD"
            )
        logger.warning(
            "[安全告警] 管理员使用默认密码,请在生产部署前通过环境变量 "
            "ADMIN_DEFAULT_PASSWORD 修改"
        )
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id FROM users WHERE role='admin' AND username=%s",
                (settings.ADMIN_USERNAME,),
            )
            if await cur.fetchone():
                logger.info("管理员账号已存在,跳过初始化")
                return
            await cur.execute(
                "INSERT IGNORE INTO users (role, username, password_hash, must_change_password) "
                "VALUES ('admin', %s, %s, 1)",
                (settings.ADMIN_USERNAME, hash_password(settings.ADMIN_DEFAULT_PASSWORD)),
            )
    logger.info("管理员账号 %s 已初始化", settings.ADMIN_USERNAME)
