"""管理员后台路由:班级 CRUD / 学生管理 / CSV 导入 / 学情看板"""
import logging

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from app.deps import require_admin
from app.models import (
    AttemptDetail,
    ClassCreateRequest,
    ClassItem,
    ClassListResponse,
    ClassStudentsResponse,
    ClassUpdateRequest,
    CsvImportResponse,
    CsvImportSkipped,
    ResetPasswordResponse,
    SessionDetailResponse,
    SessionListItem,
    SessionListResponse,
    StudentCreateRequest,
    StudentDetailResponse,
    StudentInClass,
    StudentUpdateRequest,
)
from app.services.csv_import import parse_student_csv
from app.services.database import get_pool, transaction
from app.services.password import async_hash_password, hash_password

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

# ---- 班级 CRUD ----


@router.get("/classes", response_model=ClassListResponse)
async def list_classes() -> ClassListResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT c.id, c.name, COUNT(u.id) FROM classes c "
                "LEFT JOIN users u ON u.class_id=c.id AND u.role='student' "
                "WHERE c.deleted_at IS NULL "
                "GROUP BY c.id, c.name ORDER BY c.id"
            )
            rows = await cur.fetchall()
    items = [
        ClassItem(id=r[0], name=r[1], student_count=r[2], deletable=(r[0] != 1))
        for r in rows
    ]
    return ClassListResponse(items=items)


@router.post("/classes", response_model=ClassItem, status_code=201)
async def create_class(req: ClassCreateRequest) -> ClassItem:
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="班级名不能为空")
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id FROM classes WHERE name=%s AND deleted_at IS NULL", (name,)
            )
            if await cur.fetchone():
                raise HTTPException(status_code=409, detail="班级名已存在")
            await cur.execute("INSERT INTO classes (name) VALUES (%s)", (name,))
            new_id = cur.lastrowid
    return ClassItem(id=new_id, name=name, student_count=0, deletable=True)


@router.patch("/classes/{class_id}", response_model=ClassItem)
async def update_class(class_id: int, req: ClassUpdateRequest) -> ClassItem:
    if class_id == 1:
        raise HTTPException(status_code=403, detail="未知班不可改名")
    new_name = req.name.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="班级名不能为空")
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL", (class_id,)
            )
            if not await cur.fetchone():
                raise HTTPException(status_code=404, detail="班级不存在")
            await cur.execute(
                "SELECT id FROM classes WHERE name=%s AND deleted_at IS NULL AND id<>%s",
                (new_name, class_id),
            )
            if await cur.fetchone():
                raise HTTPException(status_code=409, detail="班级名已存在")
            await cur.execute(
                "UPDATE classes SET name=%s WHERE id=%s", (new_name, class_id)
            )
            await cur.execute(
                "SELECT COUNT(*) FROM users WHERE class_id=%s AND role='student'",
                (class_id,),
            )
            student_count = (await cur.fetchone())[0]
    return ClassItem(id=class_id, name=new_name, student_count=student_count, deletable=True)


@router.delete("/classes/{class_id}")
async def delete_class(class_id: int) -> dict:
    if class_id == 1:
        raise HTTPException(status_code=403, detail="未知班不可删除")
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL", (class_id,)
            )
            if not await cur.fetchone():
                raise HTTPException(status_code=404, detail="班级不存在")
            await cur.execute(
                "SELECT COUNT(*) FROM users WHERE class_id=%s AND role='student'",
                (class_id,),
            )
            if (await cur.fetchone())[0] > 0:
                raise HTTPException(
                    status_code=409,
                    detail="班级内仍有学生,请先转移到其他班级",
                )
            await cur.execute(
                "UPDATE classes SET deleted_at=UTC_TIMESTAMP() WHERE id=%s AND deleted_at IS NULL",
                (class_id,),
            )
    return {"ok": True}


# ---- 班级看板 ----


SORT_COLUMN_MAP = {
    "sno": "sno",
    "sname": "sname",
    "accuracy": "accuracy",
    "last_active": "last_active_at",
    "session_count": "session_count",
}


@router.get("/classes/{class_id}/students", response_model=ClassStudentsResponse)
async def class_students(
    class_id: int,
    sort: str = Query("last_active", pattern="^(sno|sname|accuracy|last_active|session_count)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    search: str | None = None,
) -> ClassStudentsResponse:
    col = SORT_COLUMN_MAP[sort]
    order_sql = order.upper()
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT name FROM classes WHERE id=%s AND deleted_at IS NULL",
                (class_id,),
            )
            row = await cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="班级不存在")
            class_name = row[0]
            where = "class_id=%s AND role='student'"
            args: list = [class_id]
            if search:
                where += " AND (sno LIKE %s OR sname LIKE %s)"
                like = f"%{search}%"
                args.extend([like, like])
            sql = (
                "SELECT sno, sname, login_count, session_count, total_questions, "
                "correct_count, last_active_at, is_active, "
                "IF(total_questions>0, correct_count/total_questions, 0) AS accuracy "
                f"FROM users WHERE {where} "
                f"ORDER BY {col} {order_sql}"
            )
            await cur.execute(sql, args)
            rows = await cur.fetchall()
    items = [
        StudentInClass(
            sno=r[0],
            sname=r[1],
            login_count=r[2],
            session_count=r[3],
            total_questions=r[4],
            correct_count=r[5],
            last_active_at=r[6].isoformat() if r[6] else None,
            is_active=bool(r[7]),
            accuracy=float(r[8]) if r[8] is not None else 0.0,
        )
        for r in rows
    ]
    return ClassStudentsResponse(class_id=class_id, class_name=class_name, items=items)


# ---- CSV 导入 ----


@router.post("/classes/{class_id}/import-csv", response_model=CsvImportResponse)
async def import_csv(class_id: int, file: UploadFile = File(...)) -> CsvImportResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 .csv 文件")
    content = await file.read()
    result = parse_student_csv(content)

    skipped: list[CsvImportSkipped] = [
        CsvImportSkipped(row=s["row"], sno=s.get("sno", ""), reason=s["reason"])
        for s in result.skipped
    ]
    imported = 0

    if result.valid:
        # 并行计算 bcrypt 哈希,避免逐个阻塞事件循环
        import asyncio
        hash_tasks = [async_hash_password(r.sno) for r in result.valid]
        hashes = await asyncio.gather(*hash_tasks)
        hashed_rows = [
            (r.sno, r.sname, h, class_id, r.row_no)
            for r, h in zip(result.valid, hashes)
        ]
        async with transaction() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL",
                    (class_id,),
                )
                if not await cur.fetchone():
                    raise HTTPException(status_code=404, detail="班级不存在")
                for sno, sname, pwd_hash, cid, row_no in hashed_rows:
                    await cur.execute("SELECT id FROM users WHERE sno=%s", (sno,))
                    if await cur.fetchone():
                        skipped.append(
                            CsvImportSkipped(row=row_no, sno=sno, reason="学号已存在")
                        )
                        continue
                    await cur.execute(
                        "INSERT INTO users (role, sno, sname, password_hash, class_id, must_change_password) "
                        "VALUES ('student', %s, %s, %s, %s, 1)",
                        (sno, sname, pwd_hash, cid),
                    )
                    imported += 1
    return CsvImportResponse(
        total_rows=result.total_rows,
        imported=imported,
        skipped=skipped,
    )


# ---- 学生管理 ----


@router.post("/classes/{class_id}/students", status_code=201)
async def add_student(class_id: int, req: StudentCreateRequest) -> dict:
    if not req.sno.strip() or not req.sname.strip():
        raise HTTPException(status_code=400, detail="学号和姓名不能为空")
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL",
                (class_id,),
            )
            if not await cur.fetchone():
                raise HTTPException(status_code=404, detail="班级不存在")
            await cur.execute("SELECT id FROM users WHERE sno=%s", (req.sno,))
            if await cur.fetchone():
                raise HTTPException(status_code=409, detail="学号已存在")
            pwd_hash = await async_hash_password(req.sno)
            await cur.execute(
                "INSERT INTO users (role, sno, sname, password_hash, class_id, must_change_password) "
                "VALUES ('student', %s, %s, %s, %s, 1)",
                (req.sno, req.sname, pwd_hash, class_id),
            )
    return {"ok": True}


@router.patch("/students/{sno}")
async def update_student(sno: str, req: StudentUpdateRequest) -> dict:
    updates: list[str] = []
    args: list = []
    if req.class_id is not None:
        updates.append("class_id=%s")
        args.append(req.class_id)
    if req.is_active is not None:
        updates.append("is_active=%s")
        args.append(int(req.is_active))
        if not req.is_active:
            updates.append("token_invalidate_at=UTC_TIMESTAMP()")
    if req.sname is not None:
        updates.append("sname=%s")
        args.append(req.sname)
    if not updates:
        return {"ok": True}
    args.append(sno)
    async with transaction() as conn:
        async with conn.cursor() as cur:
            if req.class_id is not None:
                await cur.execute(
                    "SELECT id FROM classes WHERE id=%s AND deleted_at IS NULL",
                    (req.class_id,),
                )
                if not await cur.fetchone():
                    raise HTTPException(status_code=404, detail="目标班级不存在")
            await cur.execute(
                f"UPDATE users SET {', '.join(updates)} WHERE sno=%s AND role='student'",
                args,
            )
    return {"ok": True}


@router.post("/students/{sno}/reset-password", response_model=ResetPasswordResponse)
async def reset_student_password(sno: str) -> ResetPasswordResponse:
    async with transaction() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id FROM users WHERE sno=%s AND role='student'", (sno,)
            )
            if not await cur.fetchone():
                raise HTTPException(status_code=404, detail="学生不存在")
            pwd_hash = await async_hash_password(sno)
            await cur.execute(
                "UPDATE users SET password_hash=%s, must_change_password=1, "
                "token_invalidate_at=UTC_TIMESTAMP() WHERE sno=%s",
                (pwd_hash, sno),
            )
    return ResetPasswordResponse(ok=True, new_password=sno)


@router.get("/students/{sno}", response_model=StudentDetailResponse)
async def student_detail(sno: str) -> StudentDetailResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT u.sno, u.sname, u.class_id, c.name, u.is_active, u.login_count, "
                "u.session_count, u.total_questions, u.correct_count, u.last_active_at "
                "FROM users u LEFT JOIN classes c ON u.class_id=c.id "
                "WHERE u.sno=%s AND u.role='student'",
                (sno,),
            )
            row = await cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="学生不存在")
    total_questions = row[7] or 0
    correct = row[8] or 0
    accuracy = (correct / total_questions) if total_questions > 0 else 0.0
    return StudentDetailResponse(
        sno=row[0],
        sname=row[1],
        class_id=row[2],
        class_name=row[3],
        is_active=bool(row[4]),
        login_count=row[5],
        session_count=row[6],
        total_questions=total_questions,
        correct_count=correct,
        accuracy=accuracy,
        last_active_at=row[9].isoformat() if row[9] else None,
    )


@router.get("/students/{sno}/sessions", response_model=SessionListResponse)
async def student_sessions(
    sno: str, page: int = 1, size: int = 20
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
                "SELECT id FROM users WHERE sno=%s AND role='student'", (sno,)
            )
            row = await cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="学生不存在")
            user_id = row[0]
            await cur.execute(
                "SELECT COUNT(*) FROM practice_session WHERE user_id=%s", (user_id,)
            )
            total = (await cur.fetchone())[0]
            await cur.execute(
                "SELECT id, started_at, ended_at, status, score, total, duration_seconds "
                "FROM practice_session WHERE user_id=%s "
                "ORDER BY started_at DESC LIMIT %s OFFSET %s",
                (user_id, size, offset),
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


@router.get("/sessions/{session_id}/attempts", response_model=SessionDetailResponse)
async def session_attempts(session_id: int) -> SessionDetailResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT id, started_at, ended_at, status, score, total, duration_seconds "
                "FROM practice_session WHERE id=%s",
                (session_id,),
            )
            row = await cur.fetchone()
            if not row:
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
