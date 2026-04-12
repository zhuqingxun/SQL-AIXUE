import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from pathlib import Path


class NoCacheStaticFiles(StaticFiles):
    """开发用：禁用 JS/HTML 文件的 HTTP 缓存，避免模块更新时浏览器使用旧版本。"""
    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if path.endswith(('.js', '.html')):
            response.headers['Cache-Control'] = 'no-cache, must-revalidate'
        return response

from app.config import settings
from app.services.database import create_pool, close_pool
from app.services.question_bank import load_questions
from app.services.ai_analyzer import init_client
from app.services.admin_seed import seed_admin
from app.routers.practice import router as practice_router
from app.routers.auth import router as auth_router
from app.routers.me import router as me_router
from app.routers.admin import router as admin_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app):
    # 启动前安全检查
    if not settings.JWT_SECRET or len(settings.JWT_SECRET) < 16:
        raise RuntimeError(
            "JWT_SECRET 未配置或长度不足(至少 16 字符)。"
            "请通过环境变量设置: export JWT_SECRET=$(openssl rand -hex 32)"
        )
    load_questions()
    init_client()
    await create_pool()
    await seed_admin()
    # 启动会话清理后台任务
    from app.routers.practice import start_session_cleanup
    start_session_cleanup()
    yield
    # 关闭
    await close_pool()

app = FastAPI(title="SQL-AIXUE", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(me_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(practice_router, prefix="/api")

# 挂载前端静态文件
frontend_path = Path(__file__).parent.parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", NoCacheStaticFiles(directory=str(frontend_path), html=True), name="frontend")
