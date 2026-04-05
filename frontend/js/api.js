const API_BASE = "/api";

export async function startPractice() {
    const resp = await fetch(`${API_BASE}/practice/start`, {method: "POST"});
    if (!resp.ok) throw new Error("Failed to start practice");
    return resp.json();
}

export async function submitAnswer(sessionId, questionId, studentSql) {
    const resp = await fetch(`${API_BASE}/practice/submit`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({session_id: sessionId, question_id: questionId, student_sql: studentSql}),
    });
    if (!resp.ok) throw new Error("Failed to submit answer");
    return resp.json();
}

export async function skipQuestion(sessionId, questionId) {
    const resp = await fetch(`${API_BASE}/practice/skip`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({session_id: sessionId, question_id: questionId}),
    });
    if (!resp.ok) throw new Error("Failed to skip question");
    return resp.json();
}

export async function getSummary(sessionId) {
    const resp = await fetch(`${API_BASE}/practice/summary`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({session_id: sessionId}),
    });
    if (!resp.ok) throw new Error("Failed to get summary");
    return resp.json();
}

export async function getTableSchema(tableName) {
    const resp = await fetch(`${API_BASE}/tables/${tableName}/schema`);
    if (!resp.ok) throw new Error("Failed to get table schema");
    return resp.json();
}
