'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import Nav from '../../components/Nav';
import { api } from '../../lib/api';

export default function Attempts() {
  const [rows, setRows] = useState([]);
  useEffect(() => { api('/attempts').then(setRows).catch(() => {}); }, []);
  return (<>
    <Nav />
    <div className="page">
      <div className="h1">My Results</div>
      <div className="sub">All your exam attempts</div>
      <div className="card">
        {rows.length === 0 && <div className="muted">No attempts yet.</div>}
        {rows.length > 0 && (
          <table className="tbl">
            <thead><tr><th>Exam</th><th>Date</th><th>Status</th><th>Score</th><th></th></tr></thead>
            <tbody>{rows.map(a => (
              <tr key={a.attempt_id}>
                <td><b>{a.exam_name}</b></td>
                <td className="muted">{new Date(a.started_at).toLocaleString()}</td>
                <td><span className={`badge ${a.status === 'evaluated' ? 'green' : 'amber'}`}>{a.status}</span></td>
                <td>{a.score != null ? `${a.score} / ${a.max_score}` : '—'}</td>
                <td>{a.status === 'evaluated'
                  ? <Link href={`/results/${a.attempt_id}`}>View result →</Link>
                  : <Link href={`/exam/${a.attempt_id}`}>Resume →</Link>}</td>
              </tr>))}</tbody>
          </table>)}
      </div>
    </div>
  </>);
}
