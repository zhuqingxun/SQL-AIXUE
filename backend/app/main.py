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

from app.services.database import create_pool, close_pool
from app.services.question_bank import load_questions
from app.services.ai_analyzer import init_client
from app.routers.practice import router as practice_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

@asynccontextmanager
async def lifespan(app):
    # 启动
    load_questions()
    init_client()
    await create_pool()
    yield
    # 关闭
    await close_pool()

app = FastAPI(title="SQL-AIXUE", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(practice_router, prefix="/api")

# 挂载前端静态文件
frontend_path = Path(__file__).parent.parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", NoCacheStaticFiles(directory=str(frontend_path), html=True), name="frontend")
