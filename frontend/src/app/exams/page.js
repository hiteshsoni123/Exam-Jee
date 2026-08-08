'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Nav from '../../components/Nav';
import { api } from '../../lib/api';

export default function Exams() {
  const router = useRouter();
  const [exams, setExams] = useState([]);
  const [syllabus, setSyllabus] = useState({});
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [starting, setStarting] = useState(null);
  const [form, setForm] = useState({
    name: 'JEE Practice Test', duration_minutes: 60, count: 10,
    subjects: [], chapters: [], easy: 30, medium: 50, hard: 20,
  });

  useEffect(() => {
    api('/exams').then(setExams).catch(() => {});
    api('/syllabus').then(setSyllabus).catch(() => {});
  }, []);

  async function create() {
    setErr(''); setBusy(true);
    try {
      const body = {
        name: form.name, duration_minutes: +form.duration_minutes, count: +form.count,
        subjects: form.subjects.length ? form.subjects : null,
        chapters: form.chapters.length ? form.chapters : null,
        difficulty_mix: { easy: form.easy / 100, medium: form.medium / 100, hard: form.hard / 100 },
      };
      await api('/exams/generate', { method: 'POST', body: JSON.stringify(body) });
      setExams(await api('/exams'));
    } catch (e) { setErr(e.message); }
    setBusy(false);
  }

  async function start(exam) { setStarting(exam); }

  async function confirmStart() {
    const at = await api(`/exams/${starting.id}/attempts`, { method: 'POST' });
    router.push(`/exam/${at.attempt_id}`);
  }

  const chapterPool = form.subjects.length
    ? form.subjects.flatMap(s => Object.keys(syllabus[s] || {}))
    : [];

  return (<>
    <Nav />
    <div className="page">
      <div className="h1">Exams</div>
      <div className="sub">Auto-generate JEE mocks from your question bank (JEE Main marking: +4 / −1)</div>

      <div className="card">
        <b>Create JEE Mock Test</b>
        <div className="grid cols3">
          <div><label className="fld">Exam Name</label>
            <input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} /></div>
          <div><label className="fld">Questions</label>
            <input type="number" min="1" max="90" value={form.count}
              onChange={e => setForm({ ...form, count: e.target.value })} /></div>
          <div><label className="fld">Duration (minutes)</label>
            <input type="number" min="5" max="200" value={form.duration_minutes}
              onChange={e => setForm({ ...form, duration_minutes: e.target.value })} /></div>
        </div>
        <label className="fld">Subjects (empty = all)</label>
        <div className="row">
          {Object.keys(syllabus).map(s => (
            <label key={s} className="row" style={{ gap: 5 }}>
              <input type="checkbox" style={{ width: 'auto' }}
                checked={form.subjects.includes(s)}
                onChange={e => setForm({
                  ...form,
                  subjects: e.target.checked ? [...form.subjects, s] : form.subjects.filter(x => x !== s),
                  chapters: [],
                })} /> {s}
            </label>))}
        </div>
        {chapterPool.length > 0 && (<>
          <label className="fld">Chapters (empty = all in selected subjects)</label>
          <select multiple size={5} value={form.chapters}
            onChange={e => setForm({ ...form, chapters: [...e.target.selectedOptions].map(o => o.value) })}>
            {chapterPool.map(c => <option key={c}>{c}</option>)}
          </select>
        </>)}
        <label className="fld">Difficulty Mix (%)</label>
        <div className="grid cols3">
          {['easy', 'medium', 'hard'].map(d => (
            <div key={d}><span className="muted">{d}</span>
              <input type="number" min="0" max="100" value={form[d]}
                onChange={e => setForm({ ...form, [d]: +e.target.value })} /></div>))}
        </div>
        {err && <div className="err">{err}</div>}
        <button className="btn mt" onClick={create} disabled={busy}>
          {busy ? 'Generating…' : '⚙ Generate Exam'}</button>
      </div>

      <div className="card">
        <b className="mb" style={{ display: 'block' }}>Your Exams</b>
        {exams.length === 0 && <div className="muted">No exams yet.</div>}
        {exams.length > 0 && (
          <table className="tbl">
            <thead><tr><th>Name</th><th>Questions</th><th>Duration</th><th></th></tr></thead>
            <tbody>{exams.map(e => (
              <tr key={e.id}>
                <td><b>{e.name}</b></td>
                <td>{e.question_count}</td>
                <td>{Math.round(e.duration_seconds / 60)} min</td>
                <td className="row">
                  <button className="btn sm" onClick={() => start(e)}>Start ▶</button>
                  <button className="btn ghost sm" onClick={async () => {
                    await api(`/exams/${e.id}`, { method: 'DELETE' });
                    setExams(await api('/exams'));
                  }}>Delete</button>
                </td>
              </tr>))}</tbody>
          </table>
        )}
      </div>

      {starting && (
        <div className="modal-back" onClick={() => setStarting(null)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="h1">📋 Exam Instructions</div>
            <div className="card" style={{ background: '#f8f9fd' }}>
              <b>{starting.name}</b>
              <div className="muted mt">
                • Total questions: <b>{starting.question_count}</b><br />
                • Time: <b>{Math.round(starting.duration_seconds / 60)} minutes</b> — the timer starts immediately and keeps running on the server.<br />
                • Marking: <b>+4</b> correct, <b>−1</b> incorrect (single-correct MCQ), <b>0</b> unattempted.<br />
                • The palette shows: not visited (white), visited (red), answered (green), marked for review (purple).<br />
                • Answers autosave — a refresh or crash will not lose them.<br />
                • The exam auto-submits when time reaches zero.
              </div>
            </div>
            <div className="row mt">
              <button className="btn green" onClick={confirmStart}>I'm ready — Start Exam</button>
              <button className="btn ghost" onClick={() => setStarting(null)}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  </>);
}
