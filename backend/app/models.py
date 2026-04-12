from pydantic import BaseModel

# --- 请求模型 ---

class SubmitRequest(BaseModel):
    session_id: str
    question_id: str
    student_sql: str

class SkipRequest(BaseModel):
    session_id: str
    question_id: str

class SummaryRequest(BaseModel):
    session_id: str

# --- 响应模型 ---

class QuestionInfo(BaseModel):
    id: str
    index: int
    title: str
    description: str
    difficulty: str
    knowledge_points: list[str]
    tables: list[str]
    max_attempts: int = 3

class StartResponse(BaseModel):
    session_id: str
    questions: list[QuestionInfo]

class ResultSet(BaseModel):
    columns: list[str]
    rows: list[list]

class SubmitResponse(BaseModel):
    correct: bool
    student_result: ResultSet | None = None
    error_type: str | None = None      # "syntax_error" | "forbidden" | None
    mysql_error: str | None = None
    correct_sql: str | None = None
    correct_result: ResultSet | None = None
    ai_analysis: str | None = None
    message: str | None = None
    attempts_used: int
    attempts_remaining: int

class SkipResponse(BaseModel):
    correct_sql: str
    correct_result: ResultSet

class QuestionResult(BaseModel):
    question_id: str
    title: str
    difficulty: str
    knowledge_points: list[str]
    correct: bool
    attempts_used: int

class SummaryResponse(BaseModel):
    score: int
    total: int
    details: list[QuestionResult]
    ai_suggestion: str

class TableColumn(BaseModel):
    name: str
    type: str
    nullable: bool
    key: str
    comment: str

class TableSchemaResponse(BaseModel):
    table_name: str
    columns: list[TableColumn]
    sample_data: list[dict]


# --- 认证 ---

class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    role: str
    sno: str | None = None
    sname: str | None = None
    must_change_password: bool
    expires_at: str


class RegisterRequest(BaseModel):
    sno: str
    sname: str
    password: str
    class_id: int


class RegisterResponse(BaseModel):
    sno: str
    sname: str
    class_id: int
    class_name: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class UserInfoResponse(BaseModel):
    id: int
    role: str
    sno: str | None = None
    username: str | None = None
    sname: str | None = None
    class_id: int | None = None
    class_name: str | None = None
    must_change_password: bool
    is_active: bool


# --- 个人中心 ---

class SessionListItem(BaseModel):
    id: int
    started_at: str
    ended_at: str | None
    duration_seconds: int | None
    score: int | None
    total: int
    status: str


class SessionListResponse(BaseModel):
    total: int
    items: list[SessionListItem]


class AttemptDetail(BaseModel):
    question_id: str
    question_title: str
    difficulty: str
    is_correct: bool
    student_sql: str | None
    ai_analysis: str | None
    attempts_used: int
    duration_seconds: int | None


class SessionDetailResponse(BaseModel):
    session: SessionListItem
    attempts: list[AttemptDetail]


class WrongQuestionItem(BaseModel):
    question_id: str
    question_title: str
    difficulty: str
    last_submitted_at: str
    last_student_sql: str | None
    last_ai_analysis: str | None


class WrongQuestionsResponse(BaseModel):
    items: list[WrongQuestionItem]


# --- 管理员 ---

class ClassItem(BaseModel):
    id: int
    name: str
    student_count: int
    deletable: bool


class ClassListResponse(BaseModel):
    items: list[ClassItem]


class ClassCreateRequest(BaseModel):
    name: str


class ClassUpdateRequest(BaseModel):
    name: str


class StudentInClass(BaseModel):
    sno: str
    sname: str
    login_count: int
    session_count: int
    total_questions: int
    correct_count: int
    accuracy: float
    last_active_at: str | None
    is_active: bool


class ClassStudentsResponse(BaseModel):
    class_id: int
    class_name: str
    items: list[StudentInClass]


class CsvImportSkipped(BaseModel):
    row: int
    sno: str
    reason: str


class CsvImportResponse(BaseModel):
    total_rows: int
    imported: int
    skipped: list[CsvImportSkipped]


class StudentCreateRequest(BaseModel):
    sno: str
    sname: str


class StudentUpdateRequest(BaseModel):
    class_id: int | None = None
    is_active: bool | None = None
    sname: str | None = None


class StudentDetailResponse(BaseModel):
    sno: str
    sname: str
    class_id: int | None
    class_name: str | None
    is_active: bool
    login_count: int
    session_count: int
    total_questions: int
    correct_count: int
    accuracy: float
    last_active_at: str | None


class ResetPasswordResponse(BaseModel):
    ok: bool
    new_password: str
