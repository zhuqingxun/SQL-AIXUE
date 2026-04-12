import { getUser, isLoggedIn, isAdmin, isStudent, mustChangePassword, clearAuth } from './auth.js';
import { apiLogout, apiMe } from './api.js';
import { initPracticeView, startPracticeFlow } from './views/practice.js';
import { initLoginView } from './views/login.js';
import { initRegisterView } from './views/register.js';
import { initChangePasswordView } from './views/change-password.js';
import { initMeView } from './views/me.js';
import { initAdminView } from './views/admin.js';

const VIEWS = [
    'home', 'login', 'register', 'change-password', 'me',
    'admin-classes', 'admin-class-students', 'admin-student-detail',
    'practice', 'summary',
];

const sections = {};
for (const v of VIEWS) {
    const el = document.querySelector(`[data-view="${v}"]`);
    if (el) sections[v] = el;
}

const topnav = document.getElementById('topnav');
const navLinks = document.getElementById('nav-links');
const navUserLabel = document.getElementById('nav-user-label');
const navChangePwdBtn = document.getElementById('nav-changepwd-btn');
const navLogoutBtn = document.getElementById('nav-logout-btn');
const header = document.getElementById('header');

export function showView(view, params = {}) {
    for (const v of VIEWS) {
        if (sections[v]) sections[v].style.display = 'none';
    }
    if (sections[view]) sections[view].style.display = 'block';
    updateNav();
    window.dispatchEvent(new CustomEvent('view:show', { detail: { view, params } }));
}

export function navigate(hash) {
    if (!hash.startsWith('#')) hash = '#' + hash;
    if (window.location.hash === hash) {
        handleRoute();
    } else {
        window.location.hash = hash;
    }
}

function parseHash() {
    const raw = window.location.hash.replace(/^#/, '');
    if (!raw) return { path: '', params: {} };
    const [path, qs] = raw.split('?');
    const params = {};
    if (qs) {
        for (const pair of qs.split('&')) {
            const [k, v] = pair.split('=');
            if (k) params[decodeURIComponent(k)] = decodeURIComponent(v || '');
        }
    }
    return { path, params };
}

function handleRoute() {
    const { path, params } = parseHash();
    const user = getUser();
    const loggedIn = isLoggedIn();

    if (loggedIn && mustChangePassword() && path !== 'change-password') {
        navigate('#change-password');
        return;
    }

    if (!path || path === 'home') {
        showView('home');
        return;
    }

    if (path === 'login') {
        if (loggedIn) { navigate(defaultHomeFor(user)); return; }
        showView('login');
        return;
    }

    if (path === 'register') {
        if (loggedIn) { navigate(defaultHomeFor(user)); return; }
        showView('register');
        return;
    }

    if (path === 'change-password') {
        if (!loggedIn) { navigate('#login'); return; }
        showView('change-password');
        return;
    }

    if (path === 'practice') {
        showView('practice', params);
        startPracticeFlow();
        return;
    }

    if (path === 'summary') {
        showView('summary', params);
        return;
    }

    if (path === 'me') {
        if (!loggedIn || !isStudent()) { navigate('#login'); return; }
        showView('me', params);
        return;
    }

    if (path.startsWith('admin')) {
        if (!loggedIn || !isAdmin()) { navigate('#login'); return; }
        if (path === 'admin/classes') { showView('admin-classes'); return; }
        if (path === 'admin/class-students') { showView('admin-class-students', params); return; }
        if (path === 'admin/student-detail') { showView('admin-student-detail', params); return; }
        navigate('#admin/classes');
        return;
    }

    showView('home');
}

function defaultHomeFor(user) {
    if (!user) return '#home';
    if (user.role === 'admin') return '#admin/classes';
    return '#me';
}

function updateNav() {
    const user = getUser();
    if (!user) {
        topnav.style.display = 'none';
        if (header) header.style.display = '';
        return;
    }
    topnav.style.display = 'flex';
    if (header) header.style.display = 'none';
    navUserLabel.textContent = user.role === 'admin'
        ? `${user.username || '管理员'}(管理员)`
        : `${user.sname || ''}(${user.sno || ''})`;

    const links = [];
    if (user.role === 'student') {
        links.push({ href: '#home', text: '开始练习' });
        links.push({ href: '#me', text: '个人中心' });
    } else if (user.role === 'admin') {
        links.push({ href: '#admin/classes', text: '班级管理' });
    }
    navLinks.innerHTML = links.map(l => `<a href="${l.href}">${l.text}</a>`).join('');
    navChangePwdBtn.style.display = user.role === 'admin' ? '' : 'none';
}

async function handleLogout() {
    try { await apiLogout(); } catch (e) { /* 忽略 */ }
    clearAuth();
    navigate('#home');
}

async function refreshMeOnBoot() {
    if (!isLoggedIn()) return;
    try {
        const me = await apiMe();
        const stored = getUser() || {};
        const merged = Object.assign({}, stored, {
            id: me.id, role: me.role, sno: me.sno, username: me.username,
            sname: me.sname, class_id: me.class_id, class_name: me.class_name,
            must_change_password: me.must_change_password,
        });
        localStorage.setItem('sql_aixue_user', JSON.stringify(merged));
    } catch (e) {
        if (e.status === 401) clearAuth();
    }
}

function bootHomeButtons() {
    const startBtn = document.getElementById('start-btn');
    const loginBtn = document.getElementById('home-login-btn');
    const registerBtn = document.getElementById('home-register-btn');
    if (startBtn) startBtn.addEventListener('click', () => navigate('#practice'));
    if (loginBtn) loginBtn.addEventListener('click', () => navigate('#login'));
    if (registerBtn) registerBtn.addEventListener('click', () => navigate('#register'));

    window.addEventListener('view:show', (e) => {
        if (e.detail && e.detail.view === 'home') updateHomeButtons();
    });
}

function updateHomeButtons() {
    const startBtn = document.getElementById('start-btn');
    const loginBtn = document.getElementById('home-login-btn');
    const registerBtn = document.getElementById('home-register-btn');
    const loggedIn = isLoggedIn();
    if (startBtn) startBtn.textContent = loggedIn ? '开始练习' : '游客练习';
    if (loginBtn) loginBtn.style.display = loggedIn ? 'none' : '';
    // 注册暂时关闭(学生由老师 CSV 导入),始终隐藏
    if (registerBtn) registerBtn.style.display = 'none';
}

async function main() {
    bootHomeButtons();
    if (navChangePwdBtn) navChangePwdBtn.addEventListener('click', () => navigate('#change-password'));
    if (navLogoutBtn) navLogoutBtn.addEventListener('click', handleLogout);

    initPracticeView({ navigate });
    initLoginView({ navigate });
    initRegisterView({ navigate });
    initChangePasswordView({ navigate });
    initMeView({ navigate });
    initAdminView({ navigate });

    await refreshMeOnBoot();

    window.addEventListener('hashchange', handleRoute);
    handleRoute();
}

main();
