import { apiChangePassword } from '../api.js';
import { mustChangePassword, updateUser, clearAuth } from '../auth.js';

export function initChangePasswordView({ navigate }) {
    const form = document.getElementById('change-password-form');
    const oldInput = document.getElementById('cp-old');
    const newInput = document.getElementById('cp-new');
    const confirmInput = document.getElementById('cp-confirm');
    const errorBox = document.getElementById('cp-error');
    const warningBox = document.getElementById('cp-warning');

    window.addEventListener('view:show', (e) => {
        if (!e.detail || e.detail.view !== 'change-password') return;
        warningBox.style.display = mustChangePassword() ? 'block' : 'none';
        errorBox.style.display = 'none';
        oldInput.value = '';
        newInput.value = '';
        confirmInput.value = '';
    });

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        errorBox.style.display = 'none';
        const oldPassword = oldInput.value;
        const newPassword = newInput.value;
        const confirm = confirmInput.value;
        if (newPassword.length < 6) {
            errorBox.textContent = '新密码至少 6 位';
            errorBox.style.display = 'block';
            return;
        }
        if (newPassword !== confirm) {
            errorBox.textContent = '两次输入的新密码不一致';
            errorBox.style.display = 'block';
            return;
        }
        try {
            await apiChangePassword(oldPassword, newPassword);
            updateUser({ must_change_password: false });
            alert('密码修改成功,请重新登录');
            clearAuth();
            navigate('#login');
        } catch (err) {
            errorBox.textContent = err.message || '修改失败';
            errorBox.style.display = 'block';
        }
    });
}
