'use client';
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import Nav from '../../../components/Nav';
import { api } from '../../../lib/api';

function fmtTime(s) {
  if (!s) return '0m';
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? `${h}h ${m}m` : `${m}m ${s % 60}s`;
}

function BucketTable({ title, data, splitKey }) {
  if (!data || !Object.keys(data).length) return null;
  return (
    <div className="card">
      <b className="mb" style={{ display: 'block' }}>{title}</b>
      <div style={{ overflowX: 'auto' }}>
        <table className="tbl">
          <thead><tr><th>{splitKey}</th><th>Correct</th><th>Incorrect</th><th>Unattempted</th><th>Accuracy</th><th>Marks</th><th>Time</th></tr></thead>
          <tbody>
            {Object.entries(data).map(([k, b]) => (
              <tr key={k}>
                <td><b>{k.split('|').slice(-1)[0]}</b>{k.includes('|') && <div className="muted">{k.split('|').slice(0, -1).join(' · ')}</div>}</td>
                <td style={{ color: 'var(--green)' }}>{b.correct}</td>
                <td style={{ color: 'var(--red)' }}>{b.incorrect}</td>
                <td>{b.unattempted}</td>
                <td>{b.accuracy}%</td>
                <td>{b.marks}</td>
                <td>{fmtTime(b.time_spent_s)}</td>
              </tr>))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ReviewItem({ item, i }) {
  const q = item.question;
  const userKeys = item.user_answer?.keys || [];
  const correctKeys = q.correct_answer?.keys || [];
  const verdict = item.is_correct === true ? ['✅ Correct', 'green']
    : item.is_correct === false ? ['❌ Incorrect', 'red'] : ['⭘ Unanswered', 'gray'];
  return (
    <div className="card">
      <div className="row mb">
        <b>Q{i + 1}</b>
        <span className={`badge ${verdict[1]}`}>{verdict[0]}</span>
        <span className="badge blue">{q.subject}</span>
        <span className="badge gray">{q.chapter}{q.topic ? ` · ${q.topic}` : ''}</span>
        <span className={`badge ${q.difficulty === 'easy' ? 'green' : q.difficulty === 'hard' ? 'red' : 'amber'}`}>{q.difficulty}</span>
        <span className="badge gray">{item.marks_awarded > 0 ? '+' : ''}{item.marks_awarded} marks</span>
        <span className="badge gray">{fmtTime(item.time_spent_s)}</span>
        {q.options_source === 'ai_generated' && <span className="badge purple">AI options</span>}
      </div>
      <div className="qtext mb">{q.question_text}</div>
      {(q.options || []).map(o => {
        const isC = correctKeys.includes(o.key), isU = userKeys.includes(o.key);
        return (
          <div key={o.key} className={`opt ${isC ? 'correct' : isU ? 'wrong' : ''}`}>
            <span className="key">{o.key}.</span><span>{o.text}</span>
            <span style={{ marginLeft: 'auto' }}>{isC ? '✅' : isU ? '❌ your answer' : ''}</span>
          </div>);
      })}
      {q.correct_answer?.value != null && (
        <div className="row mt">
          <span className="badge red">Your: {item.user_answer?.value ?? '—'}</span>
          <span className="badge green">Correct: {q.correct_answer.exact || q.correct_answer.value}</span>
        </div>)}
      {q.explanation && (<>
        <b className="mt" style={{ display: 'block' }}>Explanation</b>
        <div className="qtext muted">{q.explanation}</div></>)}
    </div>
  );
}

export default function Results() {
  const { attemptId } = useParams();
  const [tab, setTab] = useState('result');
  const [res, setRes] = useState(null);
  const [review, setReview] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [err, setErr] = useState('');

  useEffect(() => { api(`/attempts/${attemptId}/result`).then(setRes).catch(e => setErr(e.message)); }, [attemptId]);
  useEffect(() => {
    if (tab === 'review' && !review) api(`/attempts/${attemptId}/review`).then(setReview).catch(() => {});
    if (tab === 'analysis' && !analysis) api(`/attempts/${attemptId}/analysis`).then(setAnalysis).catch(() => {});
  }, [tab, attemptId, review, analysis]);

  if (err) return (<><Nav /><div className="page"><div className="err">{err}</div></div></>);
  if (!res) return (<><Nav /><div className="page muted">Loading result…</div></>);
  const s = res.summary || {};

  return (<>
    <Nav />
    <div className="page">
      <div className="split">
        <div><div className="h1">🏁 {res.exam_name}</div>
          <div className="sub">Attempted {new Date(res.started_at).toLocaleString()} · {res.status}</div></div>
        <Link href="/exams" className="btn ghost sm">Take another mock →</Link>
      </div>

      <div className="tabs">
        {['result', 'review', 'analysis'].map(t => (
          <button key={t} className={`tab ${tab === t ? 'active' : ''}`} onClick={() => setTab(t)}>
            {t === 'result' ? 'Result' : t === 'review' ? 'Question Review' : 'AI Analysis'}
          </button>))}
      </div>

      {tab === 'result' && (<>
        <div className="grid cols4">
          <div className="card stat"><div className="num">{res.score} / {res.max_score}</div><div className="lbl">Score</div></div>
          <div className="card stat"><div className="num">{s.accuracy}%</div><div className="lbl">Accuracy</div></div>
          <div className="card stat"><div className="num" style={{ color: 'var(--green)' }}>{s.correct}</div><div className="lbl">Correct</div></div>
          <div className="card stat"><div className="num" style={{ color: 'var(--red)' }}>{s.incorrect}</div><div className="lbl">Incorrect</div></div>
          <div className="card stat"><div className="num" style={{ color: 'var(--muted)' }}>{s.unanswered}</div><div className="lbl">Unanswered</div></div>
          <div className="card stat"><div className="num">{fmtTime(s.time_taken_s)}</div><div className="lbl">Time on Questions</div></div>
        </div>
        <BucketTable title="Subject-wise Analysis" data={s.by_subject} splitKey="Subject" />
        <BucketTable title="Chapter-wise Performance" data={s.by_chapter} splitKey="Chapter" />
        <BucketTable title="Topic-wise Performance" data={s.by_topic} splitKey="Topic" />
        <BucketTable title="Difficulty-wise Performance" data={s.by_difficulty} splitKey="Difficulty" />
      </>)}

      {tab === 'review' && (review
        ? review.items.map((it, i) => <ReviewItem key={i} item={it} i={i} />)
        : <div className="muted">Loading review…</div>)}

      {tab === 'analysis' && (analysis ? (<>
        <div className="card"><b>🧠 AI Performance Analysis</b>
          <p className="qtext mt">{analysis.narrative}</p></div>
        <div className="grid cols3">
          <div className="card"><b style={{ color: 'var(--red)' }}>Weak Areas</b>
            <ol style={{ paddingLeft: 20, marginTop: 8 }}>
              {analysis.weak_areas.map((w, i) => <li key={i}>{w}</li>)}
              {analysis.weak_areas.length === 0 && <div className="muted">None detected 🎉</div>}
            </ol></div>
          <div className="card"><b style={{ color: 'var(--green)' }}>Strong Areas</b>
            <ol style={{ paddingLeft: 20, marginTop: 8 }}>
              {analysis.strong_areas.map((w, i) => <li key={i}>{w}</li>)}
            </ol></div>
          <div className="card"><b style={{ color: 'var(--brand)' }}>Recommendations</b>
            <ul style={{ paddingLeft: 20, marginTop: 8 }}>
              {analysis.recommendations.map((w, i) => <li key={i} className="mb">{w}</li>)}
            </ul></div>
        </div>
      </>) : <div className="muted">Generating AI analysis…</div>)}
    </div>
  </>);
}
