import {
    apiListClasses, apiCreateClass, apiUpdateClass, apiDeleteClass,
    apiClassStudents, apiImportCsv, apiAddStudent, apiUpdateStudent,
    apiResetStudentPassword, apiStudentDetail, apiStudentSessions, apiSessionAttempts,
} from '../api.js';

let nav = null;

export function initAdminView({ navigate }) {
    nav = navigate;
    initClassesScreen();
    initClassStudentsScreen();
    initStudentDetailScreen();

    window.addEventListener('view:show', (e) => {
        if (!e.detail) return;
        if (e.detail.view === 'admin-classes') loadClasses();
        else if (e.detail.view === 'admin-class-students') {
            const cid = parseInt(e.detail.params.class_id, 10);
            if (cid) loadClassStudents(cid);
        } else if (e.detail.view === 'admin-student-detail') {
            const sno = e.detail.params.sno;
            if (sno) loadStudentDetail(sno);
        }
    });
}

function initClassesScreen() {
    const newBtn = document.getElementById('admin-new-class-btn');
    newBtn.addEventListener('click', async () => {
        const name = prompt('请输入新班级名称');
        if (!name) return;
        try {
            await apiCreateClass(name.trim());
            await loadClasses();
        } catch (err) {
            alert(err.message || '创建失败');
        }
    });
}

async function loadClasses() {
    const list = document.getElementById('admin-classes-list');
    list.innerHTML = '<p class="loading-text">加载中...</p>';
    try {
        const data = await apiListClasses();
        if (!data.items.length) {
            list.innerHTML = '<p>暂无班级</p>';
            return;
        }
        let html = '<table class="data-table"><thead><tr><th>ID</th><th>名称</th><th>学生数</th><th>操作</th></tr></thead><tbody>';
        for (const c of data.items) {
            html += `<tr>
                <td>${c.id}</td>
                <td>${escapeHtml(c.name)}</td>
                <td>${c.student_count}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" data-action="view" data-cid="${c.id}">查看学生</button>
                    <button class="btn btn-secondary btn-sm" data-action="rename" data-cid="${c.id}" data-name="${escapeHtml(c.name)}" ${c.deletable ? '' : 'disabled'}>改名</button>
                    <button class="btn btn-secondary btn-sm" data-action="delete" data-cid="${c.id}" ${c.deletable ? '' : 'disabled'}>删除</button>
                </td>
            </tr>`;
        }
        html += '</tbody></table>';
        list.innerHTML = html;
        list.querySelectorAll('button[data-action]').forEach((btn) => {
            btn.addEventListener('click', () => handleClassAction(btn));
        });
    } catch (err) {
        list.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
    }
}

async function handleClassAction(btn) {
    const cid = parseInt(btn.dataset.cid, 10);
    const action = btn.dataset.action;
    if (action === 'view') {
        nav(`#admin/class-students?class_id=${cid}`);
    } else if (action === 'rename') {
        const newName = prompt('输入新名称', btn.dataset.name);
        if (!newName) return;
        try {
            await apiUpdateClass(cid, newName.trim());
            await loadClasses();
        } catch (err) {
            alert(err.message || '改名失败');
        }
    } else if (action === 'delete') {
        if (!confirm('确定删除该班级?')) return;
        try {
            await apiDeleteClass(cid);
            await loadClasses();
        } catch (err) {
            alert(err.message || '删除失败');
        }
    }
}

let currentClassId = null;

function initClassStudentsScreen() {
    const backBtn = document.getElementById('admin-back-to-classes');
    const searchInput = document.getElementById('admin-student-search');
    const sortSelect = document.getElementById('admin-student-sort');
    const orderSelect = document.getElementById('admin-student-order');
    const refreshBtn = document.getElementById('admin-refresh-students');
    const newStudentBtn = document.getElementById('admin-new-student-btn');
    const csvInput = document.getElementById('admin-csv-file');

    backBtn.addEventListener('click', () => nav('#admin/classes'));
    refreshBtn.addEventListener('click', () => {
        if (currentClassId) loadClassStudents(currentClassId);
    });
    let searchTimer = null;
    searchInput.addEventListener('input', () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
            if (currentClassId) loadClassStudents(currentClassId);
        }, 300);
    });
    sortSelect.addEventListener('change', () => currentClassId && loadClassStudents(currentClassId));
    orderSelect.addEventListener('change', () => currentClassId && loadClassStudents(currentClassId));

    newStudentBtn.addEventListener('click', async () => {
        if (!currentClassId) return;
        const sno = prompt('学号');
        if (!sno) return;
        const sname = prompt('姓名');
        if (!sname) return;
        try {
            await apiAddStudent(currentClassId, sno.trim(), sname.trim());
            await loadClassStudents(currentClassId);
        } catch (err) {
            alert(err.message || '新增失败');
        }
    });

    document.getElementById('admin-csv-template-btn').addEventListener('click', () => {
        const tpl = 'sno,sname\n20230001,张三\n20230002,李四\n';
        const blob = new Blob(['\uFEFF' + tpl], { type: 'text/csv;charset=utf-8' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'student_import_template.csv';
        a.click();
        URL.revokeObjectURL(a.href);
    });

    csvInput.addEventListener('change', async (e) => {
        if (!currentClassId) return;
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        try {
            const res = await apiImportCsv(currentClassId, file);
            let msg = `导入完成:共 ${res.total_rows} 行,成功 ${res.imported} 条`;
            if (res.skipped && res.skipped.length) {
                msg += `,跳过 ${res.skipped.length} 条:\n` + res.skipped.map(s => `行 ${s.row} ${s.sno}: ${s.reason}`).join('\n');
            }
            alert(msg);
            csvInput.value = '';
            await loadClassStudents(currentClassId);
        } catch (err) {
            alert(err.message || '导入失败');
        }
    });
}

async function loadClassStudents(classId) {
    currentClassId = classId;
    const title = document.getElementById('admin-class-title');
    const list = document.getElementById('admin-students-list');
    list.innerHTML = '<p class="loading-text">加载中...</p>';
    const sort = document.getElementById('admin-student-sort').value;
    const order = document.getElementById('admin-student-order').value;
    const search = document.getElementById('admin-student-search').value.trim();
    try {
        const data = await apiClassStudents(classId, { sort, order, search });
        title.textContent = `${data.class_name} (${data.items.length} 人)`;
        if (!data.items.length) {
            list.innerHTML = '<p>该班级暂无学生</p>';
            return;
        }
        let html = '<table class="data-table"><thead><tr><th>学号</th><th>姓名</th><th>登录</th><th>练习次数</th><th>答题</th><th>正确率</th><th>最后活跃</th><th>状态</th><th>操作</th></tr></thead><tbody>';
        for (const s of data.items) {
            const accuracy = (s.accuracy * 100).toFixed(0) + '%';
            const active = s.is_active ? '启用' : '停用';
            html += `<tr>
                <td><a href="#admin/student-detail?sno=${encodeURIComponent(s.sno)}">${escapeHtml(s.sno)}</a></td>
                <td>${escapeHtml(s.sname)}</td>
                <td>${s.login_count}</td>
                <td>${s.session_count}</td>
                <td>${s.correct_count}/${s.total_questions}</td>
                <td>${accuracy}</td>
                <td>${formatDate(s.last_active_at)}</td>
                <td>${active}</td>
                <td>
                    <button class="btn btn-secondary btn-sm" data-sno="${escapeHtml(s.sno)}" data-action="reset">重置密码</button>
                    <button class="btn btn-secondary btn-sm" data-sno="${escapeHtml(s.sno)}" data-action="toggle" data-active="${s.is_active ? 1 : 0}">${s.is_active ? '停用' : '启用'}</button>
                    <button class="btn btn-secondary btn-sm" data-sno="${escapeHtml(s.sno)}" data-action="transfer">转班</button>
                </td>
            </tr>`;
        }
        html += '</tbody></table>';
        list.innerHTML = html;
        list.querySelectorAll('button[data-sno]').forEach((btn) => {
            btn.addEventListener('click', () => handleStudentAction(btn));
        });
    } catch (err) {
        list.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
    }
}

async function handleStudentAction(btn) {
    const sno = btn.dataset.sno;
    const action = btn.dataset.action;
    if (action === 'reset') {
        if (!confirm(`确定重置 ${sno} 的密码?新密码将是其学号`)) return;
        try {
            const res = await apiResetStudentPassword(sno);
            alert(`重置成功,新密码:${res.new_password}`);
        } catch (err) {
            alert(err.message || '重置失败');
        }
    } else if (action === 'toggle') {
        const active = btn.dataset.active === '1';
        try {
            await apiUpdateStudent(sno, { is_active: !active });
            if (currentClassId) loadClassStudents(currentClassId);
        } catch (err) {
            alert(err.message || '操作失败');
        }
    } else if (action === 'transfer') {
        const newClassId = prompt('输入目标班级 ID');
        if (!newClassId) return;
        try {
            await apiUpdateStudent(sno, { class_id: parseInt(newClassId, 10) });
            if (currentClassId) loadClassStudents(currentClassId);
        } catch (err) {
            alert(err.message || '转班失败');
        }
    }
}

function initStudentDetailScreen() {
    const backBtn = document.getElementById('admin-back-to-class');
    backBtn.addEventListener('click', () => {
        if (currentClassId) nav(`#admin/class-students?class_id=${currentClassId}`);
        else nav('#admin/classes');
    });
}

async function loadStudentDetail(sno) {
    const title = document.getElementById('admin-student-title');
    const body = document.getElementById('admin-student-detail-body');
    const sessionsList = document.getElementById('admin-student-sessions');
    const sessionDetail = document.getElementById('admin-student-session-detail');
    sessionDetail.style.display = 'none';
    body.innerHTML = '<p class="loading-text">加载中...</p>';
    sessionsList.innerHTML = '';
    try {
        const detail = await apiStudentDetail(sno);
        if (detail.class_id) currentClassId = detail.class_id;
        title.textContent = `${detail.sname} (${detail.sno})`;
        const accuracy = (detail.accuracy * 100).toFixed(0) + '%';
        body.innerHTML = `<div class="student-meta">
            <div>班级:${escapeHtml(detail.class_name || '-')}</div>
            <div>登录次数:${detail.login_count}</div>
            <div>练习次数:${detail.session_count}</div>
            <div>答题:${detail.correct_count}/${detail.total_questions}</div>
            <div>正确率:${accuracy}</div>
            <div>最后活跃:${formatDate(detail.last_active_at)}</div>
            <div>状态:${detail.is_active ? '启用' : '停用'}</div>
        </div>`;
        const sessions = await apiStudentSessions(sno, 1, 50);
        if (!sessions.items.length) {
            sessionsList.innerHTML = '<p>暂无练习记录</p>';
            return;
        }
        let html = '<table class="data-table"><thead><tr><th>时间</th><th>得分</th><th>用时</th><th>状态</th><th></th></tr></thead><tbody>';
        for (const s of sessions.items) {
            const dur = s.duration_seconds ? `${Math.round(s.duration_seconds / 60)} 分` : '-';
            html += `<tr><td>${formatDate(s.started_at)}</td><td>${s.score}/${s.total}</td><td>${dur}</td><td>${s.status}</td><td><button class="btn btn-secondary btn-sm" data-session="${s.id}">查看</button></td></tr>`;
        }
        html += '</tbody></table>';
        sessionsList.innerHTML = html;
        sessionsList.querySelectorAll('[data-session]').forEach((btn) => {
            btn.addEventListener('click', () => showAdminSessionDetail(parseInt(btn.dataset.session, 10)));
        });
    } catch (err) {
        body.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
    }
}

async function showAdminSessionDetail(sessionId) {
    const sessionDetail = document.getElementById('admin-student-session-detail');
    sessionDetail.style.display = 'block';
    sessionDetail.innerHTML = '<p class="loading-text">加载中...</p>';
    try {
        const data = await apiSessionAttempts(sessionId);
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
        html += '<button class="btn btn-secondary btn-sm" id="admin-session-close">关闭</button>';
        sessionDetail.innerHTML = html;
        document.getElementById('admin-session-close').addEventListener('click', () => {
            sessionDetail.style.display = 'none';
        });
    } catch (err) {
        sessionDetail.innerHTML = `<p class="error-text">${err.message || '加载失败'}</p>`;
    }
}

function formatDate(iso) {
    if (!iso) return '-';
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
