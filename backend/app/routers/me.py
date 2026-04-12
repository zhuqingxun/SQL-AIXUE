"""学生个人中心路由:历次练习 / 会话详情 / 错题本"""
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.deps import require_student
from app.models import (
    AttemptDetail,
    SessionDetailResponse,
    SessionListItem,
    SessionListResponse,
    WrongQuestionItem,
    WrongQuestionsResponse,
)
from app.services.database import get_pool

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/me", tags=["me"])


@router.get("/sessions", response_model=SessionListResponse)
async def list_my_sessions(
    page: int = 1,
    size: int = 20,
    user: dict = Depends(require_student),
) -> SessionListResponse:
    if page < 1:
        page = 1
    if size < 1 or size > 100:
        size = 20
    offset = (page - 1) * size
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT COUNT(*) FROM practice_session WHERE user_id=%s", (user["id"],)
            )
            total = (await cur.fetchone())[0]
            await cur.execute(
                "SELECT id, started_at, ended_at, status, score, total, duration_seconds "
                "FROM practice_session WHERE user_id=%s "
                "ORDER BY started_at DESC LIMIT %s OFFSET %s",
                (user["id"], size, offset),
            )
            rows = await cur.fetchall()
    items = [
        SessionListItem(
            id=r[0],
            started_at=r[1].isoformat() if r[1] else "",
            ended_at=r[2].isoformat() if r[2] else None,
            status=r[3],
            score=r[4],
            total=r[5],
            duration_seconds=r[6],
        )
        for r in rows
    ]
    return SessionListResponse(total=total, items=items)


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
async def get_my_session(
    session_id: int,
    user: dict = Depends(require_student),
) -> SessionDetailResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id, started_at, ended_at, status, score, total, duration_seconds, user_id "
                "FROM practice_session WHERE id=%s",
                (session_id,),
            )
            row = await cur.fetchone()
            if not row or row[7] != user["id"]:
                raise HTTPException(status_code=404, detail="会话不存在")
            session_item = SessionListItem(
                id=row[0],
                started_at=row[1].isoformat() if row[1] else "",
                ended_at=row[2].isoformat() if row[2] else None,
                status=row[3],
                score=row[4],
                total=row[5],
                duration_seconds=row[6],
            )
            await cur.execute(
                "SELECT question_id, question_title, difficulty, is_correct, student_sql, "
                "ai_analysis, attempts_used, duration_seconds "
                "FROM question_attempt WHERE session_id=%s ORDER BY id ASC",
                (session_id,),
            )
            attempt_rows = await cur.fetchall()
    attempts = [
        AttemptDetail(
            question_id=r[0],
            question_title=r[1],
            difficulty=r[2],
            is_correct=bool(r[3]),
            student_sql=r[4],
            ai_analysis=r[5],
            attempts_used=r[6],
            duration_seconds=r[7],
        )
        for r in attempt_rows
    ]
    return SessionDetailResponse(session=session_item, attempts=attempts)


@router.get("/wrong-questions", response_model=WrongQuestionsResponse)
async def get_wrong_questions(
    user: dict = Depends(require_student),
) -> WrongQuestionsResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                WITH latest AS (
                    SELECT qa.*,
                           ROW_NUMBER() OVER (PARTITION BY qa.question_id
                                              ORDER BY qa.submitted_at DESC, qa.id DESC) AS rn
                    FROM question_attempt qa
                    JOIN practice_session ps ON qa.session_id = ps.id
                    WHERE ps.user_id=%s AND qa.submitted_at IS NOT NULL
                )
                SELECT question_id, question_title, difficulty, submitted_at,
                       student_sql, ai_analysis
                FROM latest WHERE rn=1 AND is_correct=0
                ORDER BY submitted_at DESC
                """,
                (user["id"],),
            )
            rows = await cur.fetchall()
    items = [
        WrongQuestionItem(
            question_id=r[0],
            question_title=r[1],
            difficulty=r[2],
            last_submitted_at=r[3].isoformat() if r[3] else "",
            last_student_sql=r[4],
            last_ai_analysis=r[5],
        )
        for r in rows
    ]
    return WrongQuestionsResponse(items=items)
