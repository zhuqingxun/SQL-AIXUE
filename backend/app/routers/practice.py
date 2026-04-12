import asyncio
import uuid
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from app.deps import get_optional_verified_user
from app.models import (
    SubmitRequest, SkipRequest, SummaryRequest,
    QuestionInfo, StartResponse, ResultSet,
    SubmitResponse, SkipResponse, QuestionResult, SummaryResponse,
    TableColumn, TableSchemaResponse,
)
from app.services.database import get_pool, transaction
from app.services.sql_executor import validate_sql, execute_sql, compare_results
from app.services.question_bank import draw_questions
from app.services.user_stats import finalize_session_stats
from app.services import ai_analyzer

logger = logging.getLogger(__name__)

router = APIRouter()

# 练习会话存储(进程内内存字典)
# 单 worker 限制,多 worker 部署会导致会话跨 worker 不可见
# 重启丢失: 应用重启后所有进行中的会话消失
sessions: dict[str, dict] = {}

ALLOWED_TABLES = ["student", "course", "sc"]
MAX_ATTEMPTS = 3
_SESSION_MAX_CAPACITY = 10000  # 最大同时活跃会话数
_SESSION_TTL_SECONDS = 7200   # 会话最大存活 2 小时


def _cleanup_expired_sessions() -> int:
    """清理过期会话,返回清理数量"""
    now = datetime.now()
    expired = [
        sid for sid, s in sessions.items()
        if (now - s["created_at"]).total_seconds() > _SESSION_TTL_SECONDS
    ]
    for sid in expired:
        sessions.pop(sid, None)
    if expired:
        logger.info("清理过期会话 %d 个,当前剩余 %d 个", len(expired), len(sessions))
    return len(expired)


def start_session_cleanup() -> None:
    """启动后台定时清理任务(每 10 分钟)"""
    async def _loop():
        while True:
            await asyncio.sleep(600)
            _cleanup_expired_sessions()
    asyncio.get_event_loop().create_task(_loop())


def _assert_session_owner(session: dict, user: Optional[dict]) -> None:
    """校验当前调用者是否有权操作该练习会话。

    - 匿名会话只能被匿名调用(user 必须 None)
    - 登录会话只能被会话创建者本人操作
    """
    session_owner = session.get("user_id")
    current_uid = user["id"] if user else None
    if session_owner is not None:
        if current_uid != session_owner:
            raise HTTPException(status_code=403, detail="无权操作此练习会话")
    else:
        if current_uid is not None:
            raise HTTPException(status_code=403, detail="匿名会话不能被登录用户接管")


@router.post("/practice/start", response_model=StartResponse)
async def start_practice(user: Optional[dict] = Depends(get_optional_verified_user)):
    """开始一组新练习"""
    # 容量检查
    if len(sessions) >= _SESSION_MAX_CAPACITY:
        _cleanup_expired_sessions()
        if len(sessions) >= _SESSION_MAX_CAPACITY:
            raise HTTPException(status_code=503, detail="服务器繁忙,请稍后再试")

    session_id = str(uuid.uuid4())
    questions = draw_questions(easy_count=3, medium_count=2)
    now = datetime.now()

    session = {
        "session_id": session_id,
        "user_id": user["id"] if user else None,
        "questions": questions,
        "results": {},
        "attempts": [],
        "question_enter_time": {q["id"]: now for q in questions},
        "created_at": now,
    }
    sessions[session_id] = session

    question_infos = [
        QuestionInfo(
            id=q["id"],
            index=i + 1,
            title=q["title"],
            description=q["description"],
            difficulty=q["difficulty"],
            knowledge_points=q["knowledge_points"],
            tables=q["tables"],
            max_attempts=MAX_ATTEMPTS,
        )
        for i, q in enumerate(questions)
    ]

    return StartResponse(session_id=session_id, questions=question_infos)


@router.post("/practice/submit", response_model=SubmitResponse)
async def submit_answer(
    req: SubmitRequest,
    user: Optional[dict] = Depends(get_optional_verified_user),
):
    """提交 SQL 答案"""
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    _assert_session_owner(session, user)

    question = None
    for q in session["questions"]:
        if q["id"] == req.question_id:
            question = q
            break
    if not question:
        raise HTTPException(status_code=404, detail="Question not found in session")

    q_result = session["results"].setdefault(req.question_id, {"correct": False, "attempts": 0})
    if q_result["attempts"] >= MAX_ATTEMPTS:
        raise HTTPException(status_code=400, detail="No attempts remaining")

    q_result["attempts"] += 1
    attempts_used = q_result["attempts"]
    attempts_remaining = MAX_ATTEMPTS - attempts_used

    valid, msg = validate_sql(req.student_sql)
    if not valid:
        _record_attempt(
            session=session,
            question=question,
            student_sql=req.student_sql,
            is_correct=False,
            ai_analysis=msg,
            mysql_error=None,
            attempts_used=attempts_used,
        )
        return SubmitResponse(
            correct=False,
            error_type="forbidden",
            message=msg,
            ai_analysis=msg,
            attempts_used=attempts_used,
            attempts_remaining=attempts_remaining,
        )

    pool = get_pool()

    student_result = await execute_sql(pool, req.student_sql.strip().rstrip(';'))
    if not student_result["success"]:
        ai_analysis = await ai_analyzer.analyze_syntax_error(req.student_sql, student_result["error"])
        _record_attempt(
            session=session,
            question=question,
            student_sql=req.student_sql,
            is_correct=False,
            ai_analysis=ai_analysis,
            mysql_error=student_result["error"],
            attempts_used=attempts_used,
        )
        return SubmitResponse(
            correct=False,
            error_type="syntax_error",
            mysql_error=student_result["error"],
            ai_analysis=ai_analysis,
            attempts_used=attempts_used,
            attempts_remaining=attempts_remaining,
        )

    answer_result = await execute_sql(pool, question["answer_sql"])
    if not answer_result["success"]:
        logger.error("Answer SQL execution failed for %s: %s", question["id"], answer_result["error"])
        raise HTTPException(status_code=500, detail="Internal error executing answer SQL")

    comparison = compare_results(student_result, answer_result, question.get("order_matters", False))

    if comparison["match"]:
        q_result["correct"] = True
        _record_attempt(
            session=session,
            question=question,
            student_sql=req.student_sql,
            is_correct=True,
            ai_analysis=None,
            mysql_error=None,
            attempts_used=attempts_used,
        )
        return SubmitResponse(
            correct=True,
            student_result=ResultSet(columns=student_result["columns"], rows=student_result["rows"]),
            message="回答正确!",
            attempts_used=attempts_used,
            attempts_remaining=attempts_remaining,
        )

    diff_reason = comparison.get("reason", "查询结果不一致")
    ai_analysis = await ai_analyzer.analyze_wrong_answer(
        question["description"], req.student_sql, question["answer_sql"], diff_reason
    )
    _record_attempt(
        session=session,
        question=question,
        student_sql=req.student_sql,
        is_correct=False,
        ai_analysis=ai_analysis,
        mysql_error=None,
        attempts_used=attempts_used,
    )

    resp = SubmitResponse(
        correct=False,
        student_result=ResultSet(columns=student_result["columns"], rows=student_result["rows"]),
        ai_analysis=ai_analysis,
        message=diff_reason,
        attempts_used=attempts_used,
        attempts_remaining=attempts_remaining,
    )

    if attempts_remaining == 0:
        resp.correct_sql = question["answer_sql"]
        resp.correct_result = ResultSet(columns=answer_result["columns"], rows=answer_result["rows"])

    return resp


@router.post("/practice/skip", response_model=SkipResponse)
async def skip_question(
    req: SkipRequest,
    user: Optional[dict] = Depends(get_optional_verified_user),
):
    """跳过题目"""
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    _assert_session_owner(session, user)

    question = None
    for q in session["questions"]:
        if q["id"] == req.question_id:
            question = q
            break
    if not question:
        raise HTTPException(status_code=404, detail="Question not found in session")

    session["results"].setdefault(req.question_id, {"correct": False, "attempts": 0})

    pool = get_pool()
    answer_result = await execute_sql(pool, question["answer_sql"])
    if not answer_result["success"]:
        raise HTTPException(status_code=500, detail="Internal error executing answer SQL")

    _record_attempt(
        session=session,
        question=question,
        student_sql=None,
        is_correct=False,
        ai_analysis=None,
        mysql_error=None,
        attempts_used=0,
    )

    return SkipResponse(
        correct_sql=question["answer_sql"],
        correct_result=ResultSet(columns=answer_result["columns"], rows=answer_result["rows"]),
    )


@router.post("/practice/summary", response_model=SummaryResponse)
async def get_summary(
    req: SummaryRequest,
    user: Optional[dict] = Depends(get_optional_verified_user),
):
    """获取练习总结,登录态时落库"""
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    _assert_session_owner(session, user)

    details: list[QuestionResult] = []
    ai_input: list[dict] = []
    for q in session["questions"]:
        r = session["results"].get(q["id"], {"correct": False, "attempts": 0})
        details.append(QuestionResult(
            question_id=q["id"],
            title=q["title"],
            difficulty=q["difficulty"],
            knowledge_points=q["knowledge_points"],
            correct=r["correct"],
            attempts_used=r["attempts"],
        ))
        ai_input.append({
            "title": q["title"],
            "difficulty": q["difficulty"],
            "knowledge_points": q["knowledge_points"],
            "correct": r["correct"],
            "attempts": r["attempts"],
        })

    score = sum(1 for d in details if d.correct)
    ai_suggestion = await ai_analyzer.generate_summary(ai_input)

    if session["user_id"] is not None:
        now = datetime.now()
        duration = int((now - session["created_at"]).total_seconds())
        try:
            async with transaction() as conn:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "INSERT INTO practice_session "
                        "(session_uuid, user_id, started_at, ended_at, status, score, total, duration_seconds) "
                        "VALUES (%s, %s, %s, %s, 'completed', %s, %s, %s)",
                        (
                            session["session_id"],
                            session["user_id"],
                            session["created_at"],
                            now,
                            score,
                            len(details),
                            duration,
                        ),
                    )
                    ps_id = cur.lastrowid
                    last_attempt_per_q: dict = {}
                    for att in session["attempts"]:
                        last_attempt_per_q[att["question_id"]] = att
                    for att in last_attempt_per_q.values():
                        duration_sec = None
                        if att["entered_at"] and att["submitted_at"]:
                            duration_sec = int(
                                (att["submitted_at"] - att["entered_at"]).total_seconds()
                            )
                        await cur.execute(
                            "INSERT INTO question_attempt "
                            "(session_id, question_id, question_title, difficulty, "
                            "entered_at, submitted_at, student_sql, is_correct, ai_analysis, "
                            "mysql_error, attempts_used, duration_seconds) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            (
                                ps_id,
                                att["question_id"],
                                att["question_title"],
                                att["difficulty"],
                                att["entered_at"],
                                att["submitted_at"],
                                att["student_sql"],
                                int(att["is_correct"]),
                                att["ai_analysis"],
                                att["mysql_error"],
                                att["attempts_used"],
                                duration_sec,
                            ),
                        )
                await finalize_session_stats(conn, session["user_id"], score, len(details))
        except Exception:
            logger.exception("登录态会话落库失败 session_id=%s", session["session_id"])
            raise HTTPException(status_code=500, detail="练习记录保存失败,请重试")

    sessions.pop(req.session_id, None)

    return SummaryResponse(
        score=score,
        total=len(details),
        details=details,
        ai_suggestion=ai_suggestion,
    )


def _record_attempt(
    session: dict,
    question: dict,
    student_sql: Optional[str],
    is_correct: bool,
    ai_analysis: Optional[str],
    mysql_error: Optional[str],
    attempts_used: int,
) -> None:
    """记录单次作答到内存 session"""
    session["attempts"].append({
        "question_id": question["id"],
        "question_title": question["title"],
        "difficulty": question["difficulty"],
        "student_sql": student_sql,
        "is_correct": is_correct,
        "ai_analysis": ai_analysis,
        "mysql_error": mysql_error,
        "entered_at": session["question_enter_time"].get(question["id"]),
        "submitted_at": datetime.now(),
        "attempts_used": attempts_used,
    })


@router.get("/tables/{table_name}/schema", response_model=TableSchemaResponse)
async def get_table_schema(table_name: str):
    """获取表结构和示例数据"""
    if table_name not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Table '{table_name}' is not allowed")

    pool = get_pool()

    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(f"SHOW FULL COLUMNS FROM `{table_name}`")
            col_rows = await cur.fetchall()

            columns = []
            for row in col_rows:
                columns.append(TableColumn(
                    name=row[0],
                    type=row[1],
                    nullable=row[3] == "YES",
                    key=row[4] or "",
                    comment=row[8] or "",
                ))

            await cur.execute(f"SELECT * FROM `{table_name}` LIMIT 5")
            sample_rows = await cur.fetchall()
            col_names = [desc[0] for desc in cur.description]
            sample_data = [dict(zip(col_names, row)) for row in sample_rows]

    return TableSchemaResponse(
        table_name=table_name,
        columns=columns,
        sample_data=sample_data,
    )
