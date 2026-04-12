import { getToken, clearAuth } from './auth.js';

const API_BASE = "/api";

async function request(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    const token = getToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;
    if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
        headers['Content-Type'] = 'application/json';
    }
    const resp = await fetch(`${API_BASE}${path}`, {
        method: options.method || 'GET',
        headers,
        body: options.body,
    });
    let data = null;
    const text = await resp.text();
    if (text) {
        try { data = JSON.parse(text); } catch (e) { data = text; }
    }
    if (resp.status === 401) {
        // 登录端点的 401 保留 API 原始错误消息(如"学号或密码错误")
        const apiMsg = data && data.detail;
        if (!path.startsWith('/auth/login')) {
            clearAuth();
        }
        const err = new Error(apiMsg || '未登录或登录已过期');
        err.status = 401;
        err.data = data;
        throw err;
    }
    if (!resp.ok) {
        const msg = (data && data.detail) || `请求失败 (${resp.status})`;
        const err = new Error(msg);
        err.status = resp.status;
        err.data = data;
        throw err;
    }
    return data;
}

export async function startPractice() {
    return request('/practice/start', { method: 'POST' });
}

export async function submitAnswer(sessionId, questionId, studentSql) {
    return request('/practice/submit', {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId, question_id: questionId, student_sql: studentSql }),
    });
}

export async function skipQuestion(sessionId, questionId) {
    return request('/practice/skip', {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId, question_id: questionId }),
    });
}

export async function getSummary(sessionId) {
    return request('/practice/summary', {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId }),
    });
}

export async function getTableSchema(tableName) {
    return request(`/tables/${tableName}/schema`);
}

export async function apiLogin(username, password) {
    return request('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
    });
}

export async function apiRegister(payload) {
    return request('/auth/register', {
        method: 'POST',
        body: JSON.stringify(payload),
    });
}

export async function apiChangePassword(oldPassword, newPassword) {
    return request('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    });
}

export async function apiLogout() {
    return request('/auth/logout', { method: 'POST' });
}

export async function apiMe() {
    return request('/auth/me');
}

export async function apiPublicClasses() {
    return request('/auth/public-classes');
}

export async function apiMySessions(page = 1, size = 20) {
    return request(`/me/sessions?page=${page}&size=${size}`);
}

export async function apiMySessionDetail(sessionId) {
    return request(`/me/sessions/${sessionId}`);
}

export async function apiMyWrongQuestions() {
    return request('/me/wrong-questions');
}

export async function apiListClasses() {
    return request('/admin/classes');
}

export async function apiCreateClass(name) {
    return request('/admin/classes', {
        method: 'POST',
        body: JSON.stringify({ name }),
    });
}

export async function apiUpdateClass(classId, name) {
    return request(`/admin/classes/${classId}`, {
        method: 'PATCH',
        body: JSON.stringify({ name }),
    });
}

export async function apiDeleteClass(classId) {
    return request(`/admin/classes/${classId}`, { method: 'DELETE' });
}

export async function apiClassStudents(classId, { sort = 'last_active', order = 'desc', search = '' } = {}) {
    const params = new URLSearchParams({ sort, order });
    if (search) params.append('search', search);
    return request(`/admin/classes/${classId}/students?${params.toString()}`);
}

export async function apiImportCsv(classId, file) {
    const form = new FormData();
    form.append('file', file);
    return request(`/admin/classes/${classId}/import-csv`, {
        method: 'POST',
        body: form,
    });
}

export async function apiAddStudent(classId, sno, sname) {
    return request(`/admin/classes/${classId}/students`, {
        method: 'POST',
        body: JSON.stringify({ sno, sname }),
    });
}

export async function apiUpdateStudent(sno, patch) {
    return request(`/admin/students/${sno}`, {
        method: 'PATCH',
        body: JSON.stringify(patch),
    });
}

export async function apiResetStudentPassword(sno) {
    return request(`/admin/students/${sno}/reset-password`, { method: 'POST' });
}

export async function apiStudentDetail(sno) {
    return request(`/admin/students/${sno}`);
}

export async function apiStudentSessions(sno, page = 1, size = 20) {
    return request(`/admin/students/${sno}/sessions?page=${page}&size=${size}`);
}

export async function apiSessionAttempts(sessionId) {
    return request(`/admin/sessions/${sessionId}/attempts`);
}
