import asyncmy
import logging
from contextlib import asynccontextmanager
from app.config import settings

logger = logging.getLogger(__name__)

pool = None

async def create_pool():
    global pool
    pool = await asyncmy.create_pool(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        db=settings.DB_NAME,
        minsize=2,
        maxsize=10,
        autocommit=True,
        charset='utf8mb4',
    )
    logger.info("MySQL connection pool created")

async def close_pool():
    global pool
    if pool:
        pool.close()
        await pool.wait_closed()
        logger.info("MySQL connection pool closed")

def get_pool():
    return pool


@asynccontextmanager
async def transaction():
    """显式事务上下文:enter begin,exit commit 或 rollback"""
    async with pool.acquire() as conn:
        await conn.begin()
        try:
            yield conn
            await conn.commit()
        except Exception:
            await conn.rollback()
            raise
