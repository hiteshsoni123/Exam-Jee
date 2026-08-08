const BASE = '/api/v1';

export function token() {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('jee_token');
}

export function setAuth(tok, user) {
  localStorage.setItem('jee_token', tok);
  localStorage.setItem('jee_user', JSON.stringify(user));
}

export function logout() {
  localStorage.removeItem('jee_token');
  localStorage.removeItem('jee_user');
  window.location.href = '/login';
}

export function currentUser() {
  try { return JSON.parse(localStorage.getItem('jee_user')); } catch { return null; }
}

export async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (!(opts.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const t = token();
  if (t) headers['Authorization'] = `Bearer ${t}`;
  const res = await fetch(BASE + path, { ...opts, headers });
  if (res.status === 401 && typeof window !== 'undefined' && !path.startsWith('/auth')) {
    logout();
    throw new Error('Session expired');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}
