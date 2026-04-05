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
