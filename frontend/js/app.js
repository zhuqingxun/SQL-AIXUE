import { initEditor, getSQL, clearEditor } from './editor.js';
import { startPractice, submitAnswer, skipQuestion, getSummary, getTableSchema } from './api.js';

// 状态管理
let currentSessionId = null;
let questions = [];
let currentIndex = 0;
let attemptsUsed = {};
let questionDone = {};

// DOM 元素
const startScreen = document.getElementById('start-screen');
const practiceScreen = document.getElementById('practice-screen');
const summaryScreen = document.getElementById('summary-screen');
const startBtn = document.getElementById('start-btn');
const submitBtn = document.getElementById('submit-btn');
const skipBtn = document.getElementById('skip-btn');
const nextBtn = document.getElementById('next-btn');
const restartBtn = document.getElementById('restart-btn');
const progress = document.getElementById('progress');
const difficultyBadge = document.getElementById('difficulty-badge');
const questionDesc = document.getElementById('question-desc');
const attemptsInfo = document.getElementById('attempts-info');
const feedback = document.getElementById('feedback');
const feedbackHeader = document.getElementById('feedback-header');
const feedbackBody = document.getElementById('feedback-body');
const schemaContent = document.getElementById('schema-content');
const tableSchema = document.getElementById('table-schema');

// 初始化编辑器
const editorContainer = document.getElementById('editor-container');
initEditor(editorContainer);

// 事件绑定
startBtn.addEventListener('click', handleStart);
submitBtn.addEventListener('click', handleSubmit);
skipBtn.addEventListener('click', handleSkip);
nextBtn.addEventListener('click', handleNext);
restartBtn.addEventListener('click', handleStart);
tableSchema.addEventListener('toggle', handleSchemaToggle);

async function handleStart() {
    try {
        setLoading(startBtn, true);
        const data = await startPractice();
        currentSessionId = data.session_id;
        questions = data.questions;
        currentIndex = 0;
        attemptsUsed = {};
        questionDone = {};

        startScreen.style.display = 'none';
        summaryScreen.style.display = 'none';
        practiceScreen.style.display = 'block';

        showQuestion();
    } catch (err) {
        alert('启动练习失败，请检查后端服务是否运行。');
    } finally {
        setLoading(startBtn, false);
    }
}

function showQuestion() {
    const q = questions[currentIndex];
    progress.textContent = `第 ${currentIndex + 1}/${questions.length} 题`;

    difficultyBadge.textContent = q.difficulty === 'easy' ? '简单' : '中等';
    difficultyBadge.className = `badge badge-${q.difficulty}`;

    questionDesc.textContent = q.description;

    const used = attemptsUsed[q.id] || 0;
    attemptsInfo.textContent = `剩余 ${q.max_attempts - used} 次机会`;

    clearEditor();
    feedback.style.display = 'none';
    nextBtn.style.display = 'none';
    submitBtn.disabled = false;
    skipBtn.disabled = false;

    // 重置表结构面板
    tableSchema.removeAttribute('open');
    schemaContent.innerHTML = '';

    // 如果该题已完成，直接显示下一题按钮
    if (questionDone[q.id]) {
        submitBtn.disabled = true;
        skipBtn.disabled = true;
        nextBtn.style.display = 'block';
    }
}

async function handleSchemaToggle() {
    if (!tableSchema.open || schemaContent.innerHTML) return;

    const q = questions[currentIndex];
    schemaContent.innerHTML = '<p class="loading-text">加载表结构中...</p>';

    try {
        let html = '';
        for (const tableName of q.tables) {
            const schema = await getTableSchema(tableName);
            html += renderTableSchema(schema);
        }
        schemaContent.innerHTML = html;
    } catch (err) {
        schemaContent.innerHTML = '<p class="error-text">加载表结构失败</p>';
    }
}

function renderTableSchema(schema) {
    let html = `<h4>${schema.table_name} 表</h4>`;

    // 列信息
    html += '<table class="schema-table"><thead><tr><th>列名</th><th>类型</th><th>可空</th><th>键</th><th>注释</th></tr></thead><tbody>';
    for (const col of schema.columns) {
        html += `<tr><td>${col.name}</td><td>${col.type}</td><td>${col.nullable ? 'YES' : 'NO'}</td><td>${col.key}</td><td>${col.comment}</td></tr>`;
    }
    html += '</tbody></table>';

    // 示例数据
    if (schema.sample_data.length > 0) {
        const keys = Object.keys(schema.sample_data[0]);
        html += '<p class="sample-label">示例数据 (前 5 行):</p>';
        html += '<table class="data-table"><thead><tr>';
        for (const k of keys) {
            html += `<th>${k}</th>`;
        }
        html += '</tr></thead><tbody>';
        for (const row of schema.sample_data) {
            html += '<tr>';
            for (const k of keys) {
                html += `<td>${row[k] !== null ? row[k] : 'NULL'}</td>`;
            }
            html += '</tr>';
        }
        html += '</tbody></table>';
    }

    return html;
}

async function handleSubmit() {
    const sqlText = getSQL().trim();
    if (!sqlText) {
        showFeedback(false, 'SQL 语句不能为空', '');
        return;
    }

    const q = questions[currentIndex];
    setLoading(submitBtn, true);
    submitBtn.disabled = true;
    skipBtn.disabled = true;

    try {
        const data = await submitAnswer(currentSessionId, q.id, sqlText);
        attemptsUsed[q.id] = data.attempts_used;
        attemptsInfo.textContent = `剩余 ${data.attempts_remaining} 次机会`;

        if (data.correct) {
            questionDone[q.id] = true;
            let body = '';
            if (data.student_result) {
                body += renderResultTable(data.student_result);
            }
            showFeedback(true, '回答正确!', body);
            submitBtn.disabled = true;
            skipBtn.disabled = true;
            nextBtn.style.display = 'block';
        } else {
            let body = '';
            if (data.ai_analysis) {
                body += `<div class="ai-analysis"><strong>AI 分析:</strong><p>${escapeHtml(data.ai_analysis)}</p></div>`;
            }
            if (data.student_result) {
                body += '<div class="result-section"><strong>你的查询结果:</strong>' + renderResultTable(data.student_result) + '</div>';
            }
            if (data.correct_sql) {
                body += `<div class="answer-section"><strong>正确答案:</strong><pre>${escapeHtml(data.correct_sql)}</pre>`;
                if (data.correct_result) {
                    body += renderResultTable(data.correct_result);
                }
                body += '</div>';
            }
            showFeedback(false, data.message || '答案不正确', body);

            if (data.attempts_remaining <= 0) {
                questionDone[q.id] = true;
                submitBtn.disabled = true;
                skipBtn.disabled = true;
                nextBtn.style.display = 'block';
            } else {
                submitBtn.disabled = false;
                skipBtn.disabled = false;
            }
        }
    } catch (err) {
        showFeedback(false, '提交失败，请重试', '');
        submitBtn.disabled = false;
        skipBtn.disabled = false;
    } finally {
        setLoading(submitBtn, false);
    }
}

async function handleSkip() {
    const q = questions[currentIndex];
    setLoading(skipBtn, true);
    submitBtn.disabled = true;
    skipBtn.disabled = true;

    try {
        const data = await skipQuestion(currentSessionId, q.id);
        questionDone[q.id] = true;

        let body = `<div class="answer-section"><strong>正确答案:</strong><pre>${escapeHtml(data.correct_sql)}</pre>`;
        if (data.correct_result) {
            body += renderResultTable(data.correct_result);
        }
        body += '</div>';

        showFeedback(false, '已跳过此题', body);
        nextBtn.style.display = 'block';
    } catch (err) {
        showFeedback(false, '跳过失败，请重试', '');
        submitBtn.disabled = false;
        skipBtn.disabled = false;
    } finally {
        setLoading(skipBtn, false);
    }
}

async function handleNext() {
    currentIndex++;
    if (currentIndex < questions.length) {
        showQuestion();
    } else {
        await showSummary();
    }
}

async function showSummary() {
    practiceScreen.style.display = 'none';

    try {
        const data = await getSummary(currentSessionId);
        const scoreEl = document.getElementById('score');
        scoreEl.innerHTML = `<div class="score-display"><span class="score-num">${data.score}</span> / <span class="score-total">${data.total}</span></div>`;

        const resultList = document.getElementById('result-list');
        let listHtml = '<div class="result-details">';
        for (const d of data.details) {
            const icon = d.correct ? '<span class="icon-correct">&#10003;</span>' : '<span class="icon-wrong">&#10007;</span>';
            const diffLabel = d.difficulty === 'easy' ? '简单' : '中等';
            listHtml += `<div class="result-item ${d.correct ? 'correct' : 'wrong'}">
                ${icon}
                <span class="result-title">${escapeHtml(d.title)}</span>
                <span class="badge badge-${d.difficulty}">${diffLabel}</span>
                <span class="attempts-label">尝试 ${d.attempts_used} 次</span>
            </div>`;
        }
        listHtml += '</div>';
        resultList.innerHTML = listHtml;

        const aiSuggestion = document.getElementById('ai-suggestion');
        aiSuggestion.innerHTML = `<div class="suggestion-box"><strong>AI 学习建议:</strong><p>${escapeHtml(data.ai_suggestion)}</p></div>`;

        summaryScreen.style.display = 'block';
    } catch (err) {
        alert('获取总结失败');
        summaryScreen.style.display = 'block';
    }
}

function renderResultTable(resultSet) {
    if (!resultSet || !resultSet.columns || resultSet.columns.length === 0) {
        return '<p>无结果</p>';
    }
    const maxRows = 20;
    let html = '<table class="data-table"><thead><tr>';
    for (const col of resultSet.columns) {
        html += `<th>${escapeHtml(col)}</th>`;
    }
    html += '</tr></thead><tbody>';
    const rows = resultSet.rows.slice(0, maxRows);
    for (const row of rows) {
        html += '<tr>';
        for (const val of row) {
            html += `<td>${val !== null ? escapeHtml(String(val)) : 'NULL'}</td>`;
        }
        html += '</tr>';
    }
    html += '</tbody></table>';
    if (resultSet.rows.length > maxRows) {
        html += `<p class="truncated">... 共 ${resultSet.rows.length} 行，仅显示前 ${maxRows} 行</p>`;
    }
    return html;
}

function showFeedback(isCorrect, headerText, bodyHtml) {
    feedback.style.display = 'block';
    feedback.className = isCorrect ? 'feedback-correct' : 'feedback-wrong';
    feedbackHeader.textContent = headerText;
    feedbackBody.innerHTML = bodyHtml;
}

function setLoading(btn, loading) {
    if (loading) {
        btn.dataset.originalText = btn.textContent;
        btn.textContent = '处理中...';
        btn.disabled = true;
    } else {
        btn.textContent = btn.dataset.originalText || btn.textContent;
        // disabled 状态由调用者控制
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
