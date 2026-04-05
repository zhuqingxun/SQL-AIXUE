import asyncmy
import logging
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
