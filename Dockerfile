FROM python:3.12-slim AS base

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# 保持与本地一致的目录结构：/app/backend/ 和 /app/frontend/
# main.py 使用 Path(__file__).parent.parent.parent / "frontend"
# __file__ = /app/backend/app/main.py -> parent.parent.parent = /app -> frontend = /app/frontend ✓
WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock backend/

RUN cd backend && uv sync --frozen --no-install-project --no-dev

COPY backend/app/ backend/app/
COPY backend/startup.py backend/startup.py
COPY frontend/ frontend/

RUN cd backend && uv sync --frozen --no-dev

RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE ${PORT:-8000}

CMD cd /app/backend && uv run python startup.py && uv run uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
