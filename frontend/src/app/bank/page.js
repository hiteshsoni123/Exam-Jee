'use client';
import { useEffect, useState, useCallback } from 'react';
import Nav from '../../components/Nav';
import { api, token } from '../../lib/api';

const STATUS_BADGE = { validated: 'green', needs_review: 'amber', low_confidence: 'red', rejected: 'gray' };
const DIFF_BADGE = { easy: 'green', medium: 'amber', hard: 'red' };

function SourceImage({ q }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    if (!q.upload_id) return;
    fetch(`/api/v1/pages/${q.upload_id}/${q.source_page}`, {
      headers: { Authorization: `Bearer ${token()}` },
    }).then(r => (r.ok ? r.blob() : null)).then(b => b && setSrc(URL.createObjectURL(b)));
  }, [q]);
  if (!q.upload_id) return <div className="muted">Manually added — no source image.</div>;
  if (!src) return <div className="muted">Loading original page…</div>;
  return <img src={src} alt="original page" style={{ maxWidth: '100%', border: '1px solid var(--line)', borderRadius: 8 }} />;
}

function Detail({ q, onClose, onChanged }) {
  const [showSource, setShowSource] = useState(false);
  async function setStatus(status) {
    await api(`/questions/${q.id}`, { method: 'PATCH', body: JSON.stringify({ validation_status: status }) });
    onChanged();
  }
  async function del() {
    if (!confirm('Delete this question?')) return;
    await api(`/questions/${q.id}`, { method: 'DELETE' });
    onChanged(); onClose();
  }
  return (
    <div className="modal-back" onClick={onClose}>
      <div className="modal" onClick={e => e.stopPropagation()}>
        <div className="split mb">
          <div className="row">
            <span className="badge blue">{q.subject}</span>
            <span className="badge gray">{q.chapter}{q.topic ? ` · ${q.topic}` : ''}</span>
            <span className={`badge ${DIFF_BADGE[q.difficulty] || 'gray'}`}>{q.difficulty}</span>
            <span className={`badge ${STATUS_BADGE[q.validation_status] || 'gray'}`}>{q.validation_status}{q.ai_confidence != null ? ` (${Math.round(q.ai_confidence * 100)}%)` : ''}</span>
          </div>
          <button className="btn ghost sm" onClick={onClose}>✕</button>
        </div>
        <div className="row mb">
          <span className={`badge ${q.options_source === 'extracted' ? 'gray' : 'purple'}`}>
            options: {q.options_source === 'extracted' ? 'from source' : 'AI-generated'}</span>
          <span className={`badge ${q.answer_source === 'extracted' ? 'gray' : 'purple'}`}>
            answer: {q.answer_source === 'extracted' ? 'from source' : 'AI-generated'}</span>
          <span className="badge gray">{q.question_type}</span>
        </div>
        <div className="qtext mb">{q.question_text}</div>
        {(q.options || []).map(o => (
          <div key={o.key} className={`opt ${q.correct_answer?.keys?.includes(o.key) ? 'correct' : ''}`}>
            <span className="key">{o.key}.</span><span>{o.text}</span>
            {q.correct_answer?.keys?.includes(o.key) && <span style={{ marginLeft: 'auto' }}>✅</span>}
          </div>
        ))}
        {q.correct_answer?.value != null && (
          <div className="ok">Numerical answer: <b>{q.correct_answer.exact || q.correct_answer.value}</b></div>
        )}
        {q.explanation && (<><b className="mt" style={{ display: 'block' }}>Explanation</b>
          <div className="qtext muted">{q.explanation}</div></>)}

        <div className="row mt">
          <button className="btn ghost sm" onClick={() => setShowSource(s => !s)}>
            {showSource ? 'Hide' : 'Show'} original source</button>
          {q.validation_status !== 'validated' &&
            <button className="btn green sm" onClick={() => setStatus('validated')}>✓ Approve</button>}
          <button className="btn ghost sm" onClick={() => setStatus('rejected')}>Reject</button>
          <button className="btn danger sm" onClick={del}>Delete</button>
        </div>
        {showSource && (<div className="mt">
          <div className="muted mb">Original upload (page {q.source_page}) — verify AI read it correctly. Model: {q.model_used}</div>
          <SourceImage q={q} />
          {q.original_text !== q.question_text && (<>
            <b className="mt" style={{ display: 'block' }}>Verbatim extraction</b>
            <div className="qtext muted">{q.original_text}</div></>)}
        </div>)}
      </div>
    </div>
  );
}

export default function Bank() {
  const [syllabus, setSyllabus] = useState({});
  const [f, setF] = useState({ subject: '', chapter: '', difficulty: '', status: '', q: '' });
  const [data, setData] = useState({ items: [], total: 0 });
  const [page, setPage] = useState(1);
  const [sel, setSel] = useState(null);

  const load = useCallback(async () => {
    const params = new URLSearchParams({ page, page_size: 20 });
    Object.entries(f).forEach(([k, v]) => v && params.set(k, v));
    setData(await api(`/questions?${params}`));
  }, [f, page]);

  useEffect(() => { api('/syllabus').then(setSyllabus); }, []);
  useEffect(() => { load().catch(() => {}); }, [load]);

  return (<>
    <Nav />
    <div className="page">
      <div className="h1">Question Bank</div>
      <div className="sub">{data.total} questions · search, filter, verify AI extractions</div>

      <div className="filters">
        <input placeholder="Search text / topic…" value={f.q}
          onChange={e => { setF({ ...f, q: e.target.value }); setPage(1); }} />
        <select value={f.subject} onChange={e => { setF({ ...f, subject: e.target.value, chapter: '' }); setPage(1); }}>
          <option value="">All Subjects</option>
          {Object.keys(syllabus).map(s => <option key={s}>{s}</option>)}
        </select>
        <select value={f.chapter} onChange={e => { setF({ ...f, chapter: e.target.value }); setPage(1); }}>
          <option value="">All Chapters</option>
          {f.subject && Object.keys(syllabus[f.subject] || {}).map(c => <option key={c}>{c}</option>)}
        </select>
        <select value={f.difficulty} onChange={e => { setF({ ...f, difficulty: e.target.value }); setPage(1); }}>
          <option value="">Any Difficulty</option>
          <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
        </select>
        <select value={f.status} onChange={e => { setF({ ...f, status: e.target.value }); setPage(1); }}>
          <option value="">Any Status</option>
          <option value="validated">Validated</option>
          <option value="needs_review">Needs Review</option>
          <option value="low_confidence">Low Confidence</option>
        </select>
      </div>

      {data.items.map(q => (
        <div key={q.id} className="card" style={{ cursor: 'pointer' }} onClick={() => setSel(q)}>
          <div className="row mb">
            <span className="badge blue">{q.subject}</span>
            <span className="badge gray">{q.chapter}</span>
            <span className={`badge ${DIFF_BADGE[q.difficulty] || 'gray'}`}>{q.difficulty}</span>
            <span className={`badge ${STATUS_BADGE[q.validation_status] || 'gray'}`}>{q.validation_status}</span>
            {q.ai_generated && <span className="badge purple">AI-assisted</span>}
          </div>
          <div className="qtext" style={{ fontSize: 14 }}>
            {q.question_text.length > 220 ? q.question_text.slice(0, 220) + '…' : q.question_text}
          </div>
        </div>
      ))}
      {data.items.length === 0 && <div className="card muted center">No questions match. Upload some papers first!</div>}

      <div className="row mt" style={{ justifyContent: 'center' }}>
        <button className="btn ghost sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
        <span className="muted">Page {page} of {Math.max(1, Math.ceil(data.total / 20))}</span>
        <button className="btn ghost sm" disabled={page >= Math.ceil(data.total / 20)} onClick={() => setPage(p => p + 1)}>Next →</button>
      </div>

      {sel && <Detail q={sel} onClose={() => setSel(null)}
        onChanged={() => { load(); api(`/questions/${sel.id}`).then(setSel).catch(() => setSel(null)); }} />}
    </div>
  </>);
}
