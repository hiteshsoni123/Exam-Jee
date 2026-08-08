'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { api, setAuth } from '../../lib/api';

export default function Login() {
  const router = useRouter();
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ email: '', password: '', full_name: '' });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setErr(''); setBusy(true);
    try {
      const data = await api(`/auth/${mode}`, {
        method: 'POST',
        body: JSON.stringify(mode === 'login'
          ? { email: form.email, password: form.password } : form),
      });
      setAuth(data.access_token, data.user);
      router.push('/dashboard');
    } catch (e2) { setErr(e2.message); }
    setBusy(false);
  }

  return (
    <div className="auth-wrap">
      <div className="card auth-card">
        <div className="center mb">
          <div style={{ fontSize: 34 }}>⚡</div>
          <div className="h1">JEE AI Prep</div>
          <div className="muted">Upload question papers → get instant AI-powered mock tests</div>
        </div>
        <form onSubmit={submit}>
          {mode === 'register' && (<>
            <label className="fld">Full Name</label>
            <input required value={form.full_name}
              onChange={e => setForm({ ...form, full_name: e.target.value })} />
          </>)}
          <label className="fld">Email</label>
          <input type="email" required value={form.email}
            onChange={e => setForm({ ...form, email: e.target.value })} />
          <label className="fld">Password</label>
          <input type="password" required minLength={6} value={form.password}
            onChange={e => setForm({ ...form, password: e.target.value })} />
          {err && <div className="err">{err}</div>}
          <button className="btn mt" style={{ width: '100%', justifyContent: 'center' }} disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Login' : 'Create Account'}
          </button>
        </form>
        <div className="center mt muted">
          {mode === 'login' ? (
            <>New here? <a href="#" onClick={() => { setMode('register'); setErr(''); }}>Create an account</a></>
          ) : (
            <>Already registered? <a href="#" onClick={() => { setMode('login'); setErr(''); }}>Login</a></>
          )}
        </div>
      </div>
    </div>
  );
}
