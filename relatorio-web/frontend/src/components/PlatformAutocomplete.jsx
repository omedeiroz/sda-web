import React, { useEffect, useMemo, useRef, useState } from 'react';
import { cleanDomain } from '../utils.js';

export default function PlatformAutocomplete({ value, onChange, plataformas, autoFocus, placeholder = 'Digite o nome da plataforma (ex: Fortaleza)' }) {
  const [query, setQuery] = useState(value?.nome || '');
  const [open, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(0);
  const wrapRef = useRef(null);

  const nomes = useMemo(() => Object.keys(plataformas || {}).sort(), [plataformas]);

  useEffect(() => { setQuery(value?.nome || ''); }, [value?.nome]);

  useEffect(() => {
    function onDoc(e) { if (!wrapRef.current?.contains(e.target)) setOpen(false); }
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, []);

  const filtered = useMemo(() => {
    const t = query.trim().toLowerCase();
    if (!t) return nomes;
    return nomes.filter((n) => n.toLowerCase().includes(t));
  }, [query, nomes]);

  function pick(nome) {
    const url = plataformas[nome];
    onChange({ nome, url });
    setQuery(nome);
    setOpen(false);
  }

  return (
    <div ref={wrapRef} style={{ position: 'relative' }}>
      <div style={{ position: 'relative' }}>
        <span style={{
          position: 'absolute', left: 11, top: '50%', transform: 'translateY(-50%)',
          color: 'var(--text-muted)', pointerEvents: 'none',
        }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
        </span>
        <input
          className="rel-input"
          autoFocus={autoFocus}
          style={{ paddingLeft: 32 }}
          placeholder={placeholder}
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
            setHighlight(0);
            const exact = nomes.find((n) => n.toLowerCase() === e.target.value.trim().toLowerCase());
            if (exact) onChange({ nome: exact, url: plataformas[exact] });
            else onChange(null);
          }}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); setHighlight((h) => Math.min(h + 1, filtered.length - 1)); }
            else if (e.key === 'ArrowUp') { e.preventDefault(); setHighlight((h) => Math.max(h - 1, 0)); }
            else if (e.key === 'Enter' && filtered[highlight]) { e.preventDefault(); pick(filtered[highlight]); }
            else if (e.key === 'Escape') setOpen(false);
          }}
        />
      </div>
      {open && filtered.length > 0 && (
        <div className="rel-scroll" style={{
          position: 'absolute', top: 'calc(100% + 4px)', left: 0, right: 0,
          background: 'var(--bg-elevated)',
          border: '1px solid var(--border)',
          borderRadius: 10,
          boxShadow: 'var(--shadow-lg)',
          maxHeight: 240, overflowY: 'auto', zIndex: 20, padding: 4,
        }}>
          {filtered.map((n, i) => (
            <button
              key={n}
              onMouseEnter={() => setHighlight(i)}
              onMouseDown={(e) => { e.preventDefault(); pick(n); }}
              style={{
                width: '100%', textAlign: 'left', padding: '7px 10px',
                borderRadius: 6,
                background: i === highlight ? 'var(--bg-input)' : 'transparent',
                display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10,
              }}
            >
              <span style={{ fontSize: 13, color: 'var(--text-primary)' }}>{n}</span>
              <span style={{ fontSize: 11, color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 220 }}>
                {cleanDomain(plataformas[n])}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
