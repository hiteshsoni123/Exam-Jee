'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '../../../lib/api';

function fmt(s) {
  const h = String(Math.floor(s / 3600)).padStart(2, '0');
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
  const sec = String(s % 60).padStart(2, '0');
  return `${h}:${m}:${sec}`;
}

export default function ExamPage() {
  const { attemptId } = useParams();
  const router = useRouter();
  const [data, setData] = useState(null);
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState({});   // qid -> {answer, state, time_spent_s}
  const [left, setLeft] = useState(null);
  const [confirmSubmit, setConfirmSubmit] = useState(false);
  const [err, setErr] = useState('');
  const enteredAt = useRef(Date.now());
  const submittedRef = useRef(false);

  // load / resume
  useEffect(() => {
    api(`/attempts/${attemptId}`).then(d => {
      if (d.status !== 'in_progress') { router.replace(`/results/${attemptId}`); return; }
      setData(d);
      setAnswers(d.answers || {});
      setLeft(d.time_left_seconds);
      const saved = localStorage.getItem(`exam_idx_${attemptId}`);
      if (saved) setIdx(Math.min(+saved, d.questions.length - 1));
    }).catch(e => setErr(e.message));
  }, [attemptId, router]);

  const doSubmit = useCallback(async (auto = false) => {
    if (submittedRef.current) return;
    submittedRef.current = true;
    try { await api(`/attempts/${attemptId}/submit`, { method: 'POST' }); } catch {}
    localStorage.removeItem(`exam_idx_${attemptId}`);
    router.replace(`/results/${attemptId}`);
  }, [attemptId, router]);

  // timer
  useEffect(() => {
    if (left == null) return;
    if (left <= 0) { doSubmit(true); return; }
    const t = setInterval(() => setLeft(l => {
      if (l <= 1) { clearInterval(t); doSubmit(true); return 0; }
      return l - 1;
    }), 1000);
    return () => clearInterval(t);
  }, [left != null, doSubmit]); // eslint-disable-line

  const questions = data?.questions || [];
  const q = questions[idx];

  const save = useCallback(async (qid, patch) => {
    const prev = answers[qid] || { answer: null, state: 'not_visited', time_spent_s: 0 };
    const spent = Math.round((Date.now() - enteredAt.current) / 1000);
    const next = { ...prev, ...patch, time_spent_s: (prev.time_spent_s || 0) + (patch.addTime ? spent : 0) };
    delete next.addTime;
    setAnswers(a => ({ ...a, [qid]: next }));
    try {
      const r = await api(`/attempts/${attemptId}/answers/${qid}`, {
        method: 'PUT', body: JSON.stringify(next),
      });
      if (r.time_left_seconds != null) setLeft(l => Math.min(l ?? r.time_left_seconds, r.time_left_seconds));
    } catch (e) {
      if (String(e.message).includes('auto-submitted') || String(e.message).includes('submitted')) doSubmit(true);
    }
  }, [answers, attemptId, doSubmit]);

  // mark visited on question entry
  useEffect(() => {
    if (!q) return;
    enteredAt.current = Date.now();
    localStorage.setItem(`exam_idx_${attemptId}`, String(idx));
    const cur = answers[q.id];
    if (!cur || cur.state === 'not_visited') save(q.id, { state: 'visited' });
  }, [idx, q?.id]); // eslint-disable-line

  function go(newIdx) {
    if (!q) return;
    save(q.id, { addTime: true, state: answers[q.id]?.state || 'visited' });
    setIdx(Math.max(0, Math.min(questions.length - 1, newIdx)));
  }

  function chooseOption(key) {
    const cur = answers[q.id] || {};
    const marked = ['marked_review', 'answered_marked'].includes(cur.state);
    save(q.id, { answer: { keys: [key] }, state: marked ? 'answered_marked' : 'answered' });
  }

  function setNumeric(v) {
    const cur = answers[q.id] || {};
    const marked = ['marked_review', 'answered_marked'].includes(cur.state);
    save(q.id, {
      answer: v === '' ? null : { value: v },
      state: v === '' ? 'visited' : (marked ? 'answered_marked' : 'answered'),
    });
  }

  function toggleMark() {
    const cur = answers[q.id] || {};
    const hasAns = !!cur.answer;
    const isMarked = ['marked_review', 'answered_marked'].includes(cur.state);
    save(q.id, { state: isMarked ? (hasAns ? 'answered' : 'visited') : (hasAns ? 'answered_marked' : 'marked_review') });
  }

  function clearResponse() { save(q.id, { answer: null, state: 'visited' }); }

  if (err) return <div className="page"><div className="err">{err}</div></div>;
  if (!data || !q) return <div className="page muted">Loading exam…</div>;

  const answeredCount = Object.values(answers).filter(a => a.answer).length;
  const stateOf = qid => answers[qid]?.state || 'not_visited';
  const palClass = s => s === 'answered' ? 'answered'
    : s === 'answered_marked' ? 'answered_marked'
    : s === 'marked_review' ? 'marked'
    : s === 'visited' ? 'visited' : '';
  const curAns = answers[q.id]?.answer;

  return (
    <div className="page" style={{ maxWidth: 1200 }}>
      <div className="card split">
        <div><b>{data.exam_name}</b>
          <div className="muted">Question {idx + 1} of {questions.length} · {q.subject} · {q.chapter}</div></div>
        <div className={`timer ${left < 300 ? 'low' : ''}`}>⏱ {fmt(left ?? 0)}</div>
      </div>

      <div className="exam-wrap">
        <div>
          <div className="card">
            <div className="row mb">
              <span className="badge blue">{q.subject}</span>
              <span className={`badge ${q.difficulty === 'easy' ? 'green' : q.difficulty === 'hard' ? 'red' : 'amber'}`}>{q.difficulty}</span>
              <span className="badge gray">{q.question_type.replace('_', ' ')}</span>
              {q.options_source === 'ai_generated' && <span className="badge purple">AI-generated options</span>}
            </div>
            <div className="qtext mb"><b>Q{idx + 1}.</b> {q.question_text}</div>

            {q.options ? q.options.map(o => (
              <div key={o.key}
                className={`opt ${curAns?.keys?.includes(o.key) ? 'sel' : ''}`}
                onClick={() => chooseOption(o.key)}>
                <span className="key">{o.key}.</span><span>{o.text}</span>
              </div>
            )) : (
              <>
                <label className="fld">Your numerical answer</label>
                <input value={curAns?.value || ''} placeholder="e.g. 6.28 or 2*pi"
                  onChange={e => setNumeric(e.target.value)} />
              </>
            )}

            <div className="row mt">
              <button className="btn ghost" disabled={idx === 0} onClick={() => go(idx - 1)}>← Previous</button>
              <button className="btn" disabled={idx === questions.length - 1} onClick={() => go(idx + 1)}>Save & Next →</button>
              <button className="btn ghost" onClick={toggleMark}>
                {['marked_review', 'answered_marked'].includes(answers[q.id]?.state) ? '★ Unmark' : '☆ Mark for Review'}
              </button>
              <button className="btn ghost" onClick={clearResponse}>Clear Response</button>
            </div>
          </div>
        </div>

        <div>
          <div className="card">
            <b className="mb" style={{ display: 'block' }}>Question Palette</b>
            <div className="palette">
              {questions.map((qq, i) => (
                <button key={qq.id} className={`pal ${palClass(stateOf(qq.id))} ${i === idx ? 'current' : ''}`}
                  onClick={() => go(i)}>{i + 1}</button>
              ))}
            </div>
            <div className="legend">
              <span><span className="dot" style={{ background: '#fff', border: '1px solid var(--line)' }} />Not visited</span>
              <span><span className="dot" style={{ background: 'var(--red)' }} />Not answered</span>
              <span><span className="dot" style={{ background: 'var(--green)' }} />Answered</span>
              <span><span className="dot" style={{ background: 'var(--purple)' }} />Marked</span>
            </div>
            <button className="btn danger mt" style={{ width: '100%', justifyContent: 'center' }}
              onClick={() => setConfirmSubmit(true)}>Submit Exam</button>
            <div className="muted center mt">{answeredCount}/{questions.length} answered</div>
          </div>
        </div>
      </div>

      {confirmSubmit && (
        <div className="modal-back" onClick={() => setConfirmSubmit(false)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 440 }}>
            <div className="h1">Submit Exam?</div>
            <p className="mt">You have answered <b>{answeredCount}</b> out of <b>{questions.length}</b> questions.
              {questions.length - answeredCount > 0 && <> <b>{questions.length - answeredCount}</b> will be counted as unattempted.</>}</p>
            <p className="muted mt">Once submitted, answers are locked and evaluation starts immediately.</p>
            <div className="row mt">
              <button className="btn danger" onClick={() => doSubmit(false)}>Yes, Submit</button>
              <button className="btn ghost" onClick={() => setConfirmSubmit(false)}>Continue Exam</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
