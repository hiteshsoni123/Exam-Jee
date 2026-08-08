'use client';
import { useEffect, useRef, useState } from 'react';
import Nav from '../../components/Nav';
import { api, token } from '../../lib/api';

export default function Upload() {
  const [files, setFiles] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const pollRef = useRef(null);

  async function refreshJobs() {
    try {
      const list = await api('/jobs');
      setJobs(list);
      const active = list.some(j => ['queued', 'processing'].includes(j.status));
      if (!active && pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
    } catch {}
  }

  useEffect(() => { refreshJobs(); return () => pollRef.current && clearInterval(pollRef.current); }, []);

  async function upload() {
    if (!files.length) return;
    setErr(''); setBusy(true);
    const fd = new FormData();
    for (const f of files) fd.append('files', f);
    try {
      const res = await fetch('/api/v1/uploads', {
        method: 'POST', body: fd,
        headers: { Authorization: `Bearer ${token()}` },
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Upload failed');
      setFiles([]);
      await refreshJobs();
      if (!pollRef.current) pollRef.current = setInterval(refreshJobs, 2500);
    } catch (e) { setErr(e.message); }
    setBusy(false);
  }

  return (<>
    <Nav />
    <div className="page">
      <div className="h1">Upload Questions</div>
      <div className="sub">Single/multiple images or multi-page PDFs. AI extracts questions, classifies them (subject → chapter → topic), generates options for subjective questions, and validates answers with SymPy.</div>

      <div className="card">
        <input type="file" multiple accept=".png,.jpg,.jpeg,.webp,.bmp,.tiff,.pdf"
          onChange={e => setFiles([...e.target.files])} />
        {files.length > 0 && <div className="muted mt">{files.length} file(s) selected: {files.map(f => f.name).join(', ')}</div>}
        {err && <div className="err">{err}</div>}
        <button className="btn mt" disabled={busy || !files.length} onClick={upload}>
          {busy ? 'Uploading…' : `Upload & Process ${files.length || ''} file(s)`}
        </button>
      </div>

      <div className="card">
        <div className="split mb"><b>Processing Jobs</b>
          <button className="btn ghost sm" onClick={refreshJobs}>Refresh</button></div>
        {jobs.length === 0 && <div className="muted">No uploads yet.</div>}
        {jobs.map(j => {
          const p = j.progress || {};
          const pct = j.status === 'completed' ? 100
            : p.total_pages ? Math.round(((p.page || 0) - 1) / p.total_pages * 100) : 5;
          return (
            <div key={j.job_id} style={{ padding: '10px 0', borderBottom: '1px solid var(--line)' }}>
              <div className="split">
                <b>{j.filename}</b>
                <span className={`badge ${j.status === 'completed' ? 'green' : j.status === 'failed' ? 'red' : j.status === 'partial' ? 'amber' : 'blue'}`}>{j.status}</span>
              </div>
              <div className="progressbar mt"><div style={{ width: `${pct}%` }} /></div>
              <div className="muted mt">
                {p.stage ? `Stage: ${p.stage}` : ''} {p.page ? `· page ${p.page}/${p.total_pages}` : ''}
                {' · '}{j.extracted_count || 0} question(s) saved
                {j.error ? ` · ${j.error.slice(0, 120)}` : ''}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  </>);
}
