import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException

from app.models import (
    SubmitRequest, SkipRequest, SummaryRequest,
    QuestionInfo, StartResponse, ResultSet,
    SubmitResponse, SkipResponse, QuestionResult, SummaryResponse,
    TableColumn, TableSchemaResponse,
)
from app.services.database import get_pool
from app.services.sql_executor import validate_sql, execute_sql, compare_results
from app.services.question_bank import draw_questions, get_question
from app.services import ai_analyzer

logger = logging.getLogger(__name__)

router = APIRouter()

# 内存 session 存储
sessions: dict[str, dict] = {}

ALLOWED_TABLES = ["student", "course", "sc"]
MAX_ATTEMPTS = 3


@router.post("/practice/start", response_model=StartResponse)
async def start_practice():
    """开始一组新练习"""
    session_id = str(uuid.uuid4())
    questions = draw_questions(easy_count=3, medium_count=2)

    session = {
        "session_id": session_id,
        "questions": questions,
        "results": {},
        "created_at": datetime.now(),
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
async def submit_answer(req: SubmitRequest):
    """提交 SQL 答案"""
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # 查找题目
    question = None
    for q in session["questions"]:
        if q["id"] == req.question_id:
            question = q
            break
    if not question:
        raise HTTPException(status_code=404, detail="Question not found in session")

    # 检查尝试次数
    q_result = session["results"].setdefault(req.question_id, {"correct": False, "attempts": 0})
    if q_result["attempts"] >= MAX_ATTEMPTS:
        raise HTTPException(status_code=400, detail="No attempts remaining")

    q_result["attempts"] += 1
    attempts_used = q_result["attempts"]
    attempts_remaining = MAX_ATTEMPTS - attempts_used

    # SQL 安全检查
    valid, msg = validate_sql(req.student_sql)
    if not valid:
        return SubmitResponse(
            correct=False,
            error_type="forbidden",
            message=msg,
            ai_analysis=msg,
            attempts_used=attempts_used,
            attempts_remaining=attempts_remaining,
        )

    pool = get_pool()

    # 执行学生 SQL
    student_result = await execute_sql(pool, req.student_sql.strip().rstrip(';'))
    if not student_result["success"]:
        ai_analysis = await ai_analyzer.analyze_syntax_error(req.student_sql, student_result["error"])
        return SubmitResponse(
            correct=False,
            error_type="syntax_error",
            mysql_error=student_result["error"],
            ai_analysis=ai_analysis,
            attempts_used=attempts_used,
            attempts_remaining=attempts_remaining,
        )

    # 执行标准答案 SQL
    answer_result = await execute_sql(pool, question["answer_sql"])
    if not answer_result["success"]:
        logger.error("Answer SQL execution failed for %s: %s", question["id"], answer_result["error"])
        raise HTTPException(status_code=500, detail="Internal error executing answer SQL")

    # 对比结果集
    comparison = compare_results(student_result, answer_result, question.get("order_matters", False))

    if comparison["match"]:
        q_result["correct"] = True
        return SubmitResponse(
            correct=True,
            student_result=ResultSet(columns=student_result["columns"], rows=student_result["rows"]),
            message="回答正确!",
            attempts_used=attempts_used,
            attempts_remaining=attempts_remaining,
        )

    # 答案错误
    diff_reason = comparison.get("reason", "查询结果不一致")
    ai_analysis = await ai_analyzer.analyze_wrong_answer(
        question["description"], req.student_sql, question["answer_sql"], diff_reason
    )

    resp = SubmitResponse(
        correct=False,
        student_result=ResultSet(columns=student_result["columns"], rows=student_result["rows"]),
        ai_analysis=ai_analysis,
        message=diff_reason,
        attempts_used=attempts_used,
        attempts_remaining=attempts_remaining,
    )

    # 最后一次尝试，显示正确答案
    if attempts_remaining == 0:
        resp.correct_sql = question["answer_sql"]
        resp.correct_result = ResultSet(columns=answer_result["columns"], rows=answer_result["rows"])

    return resp


@router.post("/practice/skip", response_model=SkipResponse)
async def skip_question(req: SkipRequest):
    """跳过题目"""
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    question = None
    for q in session["questions"]:
        if q["id"] == req.question_id:
            question = q
            break
    if not question:
        raise HTTPException(status_code=404, detail="Question not found in session")

    # 标记为答错
    session["results"].setdefault(req.question_id, {"correct": False, "attempts": 0})

    pool = get_pool()
    answer_result = await execute_sql(pool, question["answer_sql"])
    if not answer_result["success"]:
        raise HTTPException(status_code=500, detail="Internal error executing answer SQL")

    return SkipResponse(
        correct_sql=question["answer_sql"],
        correct_result=ResultSet(columns=answer_result["columns"], rows=answer_result["rows"]),
    )


@router.post("/practice/summary", response_model=SummaryResponse)
async def get_summary(req: SummaryRequest):
    """获取练习总结"""
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    details = []
    ai_input = []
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

    return SummaryResponse(
        score=score,
        total=len(details),
        details=details,
        ai_suggestion=ai_suggestion,
    )


@router.get("/tables/{table_name}/schema", response_model=TableSchemaResponse)
async def get_table_schema(table_name: str):
    """获取表结构和示例数据"""
    if table_name not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Table '{table_name}' is not allowed")

    pool = get_pool()

    # 获取表结构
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

            # 获取示例数据
            await cur.execute(f"SELECT * FROM `{table_name}` LIMIT 5")
            sample_rows = await cur.fetchall()
            col_names = [desc[0] for desc in cur.description]
            sample_data = [dict(zip(col_names, row)) for row in sample_rows]

    return TableSchemaResponse(
        table_name=table_name,
        columns=columns,
        sample_data=sample_data,
    )
