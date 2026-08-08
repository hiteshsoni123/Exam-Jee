'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import Nav from '../../components/Nav';
import { api } from '../../lib/api';

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api('/questions?page_size=1').then(d => setStats(s => ({ ...s, questions: d.total }))).catch(() => {});
    api('/exams').then(d => setStats(s => ({ ...s, exams: d.length }))).catch(() => {});
    api('/attempts').then(d => { setAttempts(d.slice(0, 5)); setStats(s => ({ ...s, attempts: d.length })); }).catch(() => {});
    api('/health').then(setHealth).catch(() => {});
  }, []);

  return (<>
    <Nav />
    <div className="page">
      <div className="h1">Dashboard</div>
      <div className="sub">Your JEE preparation at a glance</div>

      {health && (
        <div className={health.ollama_reachable ? 'ok' : 'err'} style={{ background: health.ollama_reachable ? undefined : '#fdf1dc', color: health.ollama_reachable ? undefined : '#e8930c' }}>
          AI engine: <b>{health.ai_provider}</b> — vision: {health.vision_model}, text: {health.text_model}
          {!health.ollama_reachable && ' · Start Ollama locally to enable real AI extraction.'}
        </div>
      )}

      <div className="grid cols3">
        <div className="card stat"><div className="num">{stats?.questions ?? '—'}</div><div className="lbl">Questions in Bank</div></div>
        <div className="card stat"><div className="num">{stats?.exams ?? '—'}</div><div className="lbl">Exams Created</div></div>
        <div className="card stat"><div className="num">{stats?.attempts ?? '—'}</div><div className="lbl">Attempts</div></div>
      </div>

      <div className="grid cols3 mt">
        <Link href="/upload" className="card" style={{ display: 'block' }}>
          <div style={{ fontSize: 26 }}>📤</div><b>Upload Questions</b>
          <div className="muted">Images or PDFs → AI extracts JEE questions automatically</div>
        </Link>
        <Link href="/bank" className="card" style={{ display: 'block' }}>
          <div style={{ fontSize: 26 }}>🗂️</div><b>Question Bank</b>
          <div className="muted">Search, filter, review provenance & validation status</div>
        </Link>
        <Link href="/exams" className="card" style={{ display: 'block' }}>
          <div style={{ fontSize: 26 }}>📝</div><b>Create / Take Exam</b>
          <div className="muted">Auto-generate JEE mocks with difficulty mix & timer</div>
        </Link>
      </div>

      <div className="card mt">
        <div className="split mb"><b>Recent Attempts</b><Link href="/attempts">View all →</Link></div>
        {attempts.length === 0 && <div className="muted">No attempts yet. Create an exam and take your first mock!</div>}
        {attempts.length > 0 && (
          <table className="tbl"><thead><tr><th>Exam</th><th>Status</th><th>Score</th><th></th></tr></thead>
            <tbody>{attempts.map(a => (
              <tr key={a.attempt_id}>
                <td>{a.exam_name}</td>
                <td><span className={`badge ${a.status === 'evaluated' ? 'green' : 'amber'}`}>{a.status}</span></td>
                <td>{a.score != null ? `${a.score} / ${a.max_score}` : '—'}</td>
                <td>{a.status === 'evaluated'
                  ? <Link href={`/results/${a.attempt_id}`}>Result →</Link>
                  : <Link href={`/exam/${a.attempt_id}`}>Resume →</Link>}</td>
              </tr>))}</tbody>
          </table>
        )}
      </div>
    </div>
  </>);
}
