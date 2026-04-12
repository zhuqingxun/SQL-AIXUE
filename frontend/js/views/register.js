import { apiRegister, apiPublicClasses } from '../api.js';

export function initRegisterView({ navigate }) {
    const form = document.getElementById('register-form');
    const snoInput = document.getElementById('register-sno');
    const snameInput = document.getElementById('register-sname');
    const classSelect = document.getElementById('register-class-select');
    const passwordInput = document.getElementById('register-password');
    const errorBox = document.getElementById('register-error');
    const backBtn = document.getElementById('register-back-btn');

    backBtn.addEventListener('click', () => navigate('#home'));

    let classesLoaded = false;
    async function loadClasses() {
        if (classesLoaded) return;
        try {
            const data = await apiPublicClasses();
            classSelect.innerHTML = '';
            for (const c of data.items) {
                const opt = document.createElement('option');
                opt.value = c.id;
                opt.textContent = c.name;
                classSelect.appendChild(opt);
            }
            classesLoaded = true;
        } catch (err) {
            errorBox.textContent = '班级列表加载失败';
            errorBox.style.display = 'block';
        }
    }

    window.addEventListener('view:show', (e) => {
        if (e.detail && e.detail.view === 'register') loadClasses();
    });

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        errorBox.style.display = 'none';
        const sno = snoInput.value.trim();
        const sname = snameInput.value.trim();
        const class_id = parseInt(classSelect.value, 10);
        const password = passwordInput.value;
        if (!sno || !sname || !class_id || password.length < 6) return;
        try {
            await apiRegister({ sno, sname, class_id, password });
            alert('注册成功,请登录');
            navigate('#login');
        } catch (err) {
            errorBox.textContent = err.message || '注册失败';
            errorBox.style.display = 'block';
        }
    });
}
