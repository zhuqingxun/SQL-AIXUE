import { apiLogin } from '../api.js';
import { saveAuth } from '../auth.js';

export function initLoginView({ navigate }) {
    const form = document.getElementById('login-form');
    const usernameInput = document.getElementById('login-username');
    const passwordInput = document.getElementById('login-password');
    const errorBox = document.getElementById('login-error');
    const backBtn = document.getElementById('login-back-btn');

    backBtn.addEventListener('click', () => navigate('#home'));

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        errorBox.style.display = 'none';
        const username = usernameInput.value.trim();
        const password = passwordInput.value;
        if (!username || !password) return;
        try {
            const data = await apiLogin(username, password);
            saveAuth(data.token, {
                role: data.role,
                sno: data.sno || null,
                username: data.role === 'admin' ? username : null,
                sname: data.sname || null,
                must_change_password: data.must_change_password,
            });
            if (data.must_change_password) {
                navigate('#change-password');
            } else if (data.role === 'admin') {
                navigate('#admin/classes');
            } else {
                navigate('#me');
            }
        } catch (err) {
            errorBox.textContent = err.message || '登录失败';
            errorBox.style.display = 'block';
        }
    });
}
