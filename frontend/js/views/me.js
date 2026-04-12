import { apiMySessions, apiMySessionDetail, apiMyWrongQuestions, apiChangePassword } from '../api.js';

export function initMeView({ navigate }) {
    const tabs = document.querySelectorAll('[data-me-tab]');
    const panes = {
        sessions: document.getElementById('me-tab-sessions'),
        wrong: document.getElementById('me-tab-wrong'),
        password: document.getElementById('me-tab-password'),
    };
    const sessionsList = document.getElementById('me-sessions-list');
    const sessionDetail = document.getElementById('me-session-detail');
    const wrongList = document.getElementById('me-wrong-list');

    tabs.forEach((btn) => {
        btn.addEventListener('click', () => switchTab(btn.dataset.meTab));
    });

    function switchTab(name) {
        tabs.forEach((b) => b.classList.toggle('active', b.dataset.meTab === name));
        for (const k of Object.keys(panes)) {
            panes[k].style.display = (k === name) ? 'block' : 'none';
        }
        if (name === 'sessions') loadSessions();
        else if (name === 'wrong') loadWrongQuestions();
    }

    async function loadSessions() {
        sessionsList.innerHTML = '<p class="loading-text">加载中...</p>';
        sessionDetail.style.display = 'none';
        try {
            const data = await apiMySessions(1, 50);
            if (!data.items.length) {
                sessionsList.innerHTML = '<p>暂无练习记录</p>';
                return;
            }
            let html = '<table class="data-table"><thead><tr><th>时间</th><th>得分</th><th>用时</th><th>状态</th><th></th></tr></thead><tbody>';
            for (const s of data.items) {
                const dur = s.duration_seconds ? `${Math.round(s.duration_seconds / 60)} 分` : '-';
                html += `<tr><td>${formatDate(s.started_at)}</td><td>${s.score}/${s.total}</td><td>${dur}</td><td>${s.status}</td><td><button class="btn btn-secondary btn-sm" data-session="${s.id}">查看</button></td></tr>`;
            }
            html += '</tbody></table>';
            sessionsList.innerHTML = html;
            sessionsList.querySelectorAll('[data-session]').forEach((btn) => {
                btn.addEventListener('click', () => showSessionDetail(parseInt(btn.dataset.session, 10)));
            });
        } catch (err) {
            sessionsList.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
        }
    }

    async function showSessionDetail(sessionId) {
        sessionDetail.style.display = 'block';
        sessionDetail.innerHTML = '<p class="loading-text">加载中...</p>';
        try {
            const data = await apiMySessionDetail(sessionId);
            let html = `<h3>会话详情 #${data.session.id}</h3>`;
            html += `<p>${formatDate(data.session.started_at)} · 得分 ${data.session.score}/${data.session.total}</p>`;
            html += '<div class="attempts-list">';
            for (const att of data.attempts) {
                const correctCls = att.is_correct ? 'correct' : 'wrong';
                const diffLabel = att.difficulty === 'easy' ? '简单' : '中等';
                html += `<div class="attempt-item ${correctCls}">
                    <div><strong>${escapeHtml(att.question_title)}</strong> <span class="badge badge-${att.difficulty}">${diffLabel}</span></div>
                    <div>尝试 ${att.attempts_used} 次 · ${att.is_correct ? '正确' : '错误'}</div>`;
                if (att.student_sql) html += `<pre class="sql-block">${escapeHtml(att.student_sql)}</pre>`;
                if (att.ai_analysis) html += `<div class="ai-analysis"><strong>AI 分析:</strong> ${escapeHtml(att.ai_analysis)}</div>`;
                html += '</div>';
            }
            html += '</div>';
            html += '<button class="btn btn-secondary btn-sm" id="me-session-close">关闭</button>';
            sessionDetail.innerHTML = html;
            document.getElementById('me-session-close').addEventListener('click', () => {
                sessionDetail.style.display = 'none';
            });
        } catch (err) {
            sessionDetail.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
        }
    }

    async function loadWrongQuestions() {
        wrongList.innerHTML = '<p class="loading-text">加载中...</p>';
        try {
            const data = await apiMyWrongQuestions();
            if (!data.items.length) {
                wrongList.innerHTML = '<p>暂无错题</p>';
                return;
            }
            let html = '<div class="wrong-list">';
            for (const w of data.items) {
                const diffLabel = w.difficulty === 'easy' ? '简单' : '中等';
                html += `<div class="wrong-item">
                    <div><strong>${escapeHtml(w.question_title)}</strong> <span class="badge badge-${w.difficulty}">${diffLabel}</span></div>
                    <div class="muted">${formatDate(w.last_submitted_at)}</div>`;
                if (w.last_student_sql) html += `<pre class="sql-block">${escapeHtml(w.last_student_sql)}</pre>`;
                if (w.last_ai_analysis) html += `<div class="ai-analysis"><strong>AI 分析:</strong> ${escapeHtml(w.last_ai_analysis)}</div>`;
                html += '</div>';
            }
            html += '</div>';
            wrongList.innerHTML = html;
        } catch (err) {
            wrongList.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
        }
    }

    const cpForm = document.getElementById('me-change-password-form');
    const cpOld = document.getElementById('me-cp-old');
    const cpNew = document.getElementById('me-cp-new');
    const cpConfirm = document.getElementById('me-cp-confirm');
    const cpError = document.getElementById('me-cp-error');

    cpForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        cpError.style.display = 'none';
        if (cpNew.value.length < 6) {
            cpError.textContent = '新密码至少 6 位';
            cpError.style.display = 'block';
            return;
        }
        if (cpNew.value !== cpConfirm.value) {
            cpError.textContent = '两次输入的新密码不一致';
            cpError.style.display = 'block';
            return;
        }
        try {
            await apiChangePassword(cpOld.value, cpNew.value);
            alert('密码修改成功,请重新登录');
            navigate('#login');
        } catch (err) {
            cpError.textContent = err.message || '修改失败';
            cpError.style.display = 'block';
        }
    });

    window.addEventListener('view:show', (e) => {
        if (!e.detail || e.detail.view !== 'me') return;
        switchTab('sessions');
    });
}

function formatDate(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const pad = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : text;
    return div.innerHTML;
}
