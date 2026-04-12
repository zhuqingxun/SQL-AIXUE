const TOKEN_KEY = 'sql_aixue_token';
const USER_KEY = 'sql_aixue_user';

export function saveAuth(token, user) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
}

export function getToken() {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) return null;
    if (isTokenExpired(token)) {
        clearAuth();
        return null;
    }
    return token;
}

export function getUser() {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    try {
        return JSON.parse(raw);
    } catch (e) {
        return null;
    }
}

export function isLoggedIn() {
    return getToken() !== null;
}

export function isTokenExpired(token) {
    try {
        const payload = decodeJwtPayload(token);
        if (!payload || !payload.exp) return true;
        const nowSec = Math.floor(Date.now() / 1000);
        return payload.exp <= nowSec;
    } catch (e) {
        return true;
    }
}

function decodeJwtPayload(token) {
    const parts = token.split('.');
    if (parts.length !== 3) return null;
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64 + '='.repeat((4 - base64.length % 4) % 4);
    const json = atob(padded);
    return JSON.parse(decodeURIComponent(escape(json)));
}

export function getRole() {
    const user = getUser();
    return user ? user.role : null;
}

export function isAdmin() {
    return getRole() === 'admin';
}

export function isStudent() {
    return getRole() === 'student';
}

export function mustChangePassword() {
    const user = getUser();
    return user ? !!user.must_change_password : false;
}

export function updateUser(patch) {
    const user = getUser();
    if (!user) return;
    Object.assign(user, patch);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
}
