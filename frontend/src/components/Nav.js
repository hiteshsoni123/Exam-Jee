'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { currentUser, logout } from '../lib/api';
import { useEffect, useState } from 'react';

const LINKS = [
  ['/dashboard', 'Dashboard'],
  ['/upload', 'Upload'],
  ['/bank', 'Question Bank'],
  ['/exams', 'Exams'],
  ['/attempts', 'My Results'],
];

export default function Nav() {
  const path = usePathname();
  const [user, setUser] = useState(null);
  useEffect(() => setUser(currentUser()), []);
  return (
    <div className="nav">
      <span className="logo">⚡ JEE AI Prep</span>
      {LINKS.map(([href, label]) => (
        <Link key={href} href={href}
          className={`link ${path?.startsWith(href) ? 'active' : ''}`}>{label}</Link>
      ))}
      <span className="spacer" />
      {user && <span className="muted" style={{ marginRight: 10 }}>{user.full_name}</span>}
      <button className="btn ghost sm" onClick={logout}>Logout</button>
    </div>
  );
}
