import React from 'react';

export function CounterBadge({ selected, total, prominent }) {
  const pct = total > 0 ? (selected / total) * 100 : 0;
  if (prominent) {
    return (
      <div style={{
        display: 'flex', flexDirection: 'column', gap: 6,
        padding: '10px 14px',
        background: selected > 0 ? 'var(--accent-soft)' : 'var(--bg-subtle)',
        border: `1px solid ${selected > 0 ? 'transparent' : 'var(--border)'}`,
        borderRadius: 10, minWidth: 200,
      }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 6 }}>
          <span style={{
            fontSize: 22, fontWeight: 600,
            color: selected > 0 ? 'var(--accent)' : 'var(--text-secondary)',
            lineHeight: 1, fontVariantNumeric: 'tabular-nums',
          }}>{selected}</span>
          <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>de {total} perfis</span>
        </div>
        <div style={{ height: 3, background: 'var(--bg-input)', borderRadius: 2, overflow: 'hidden' }}>
          <div style={{ height: '100%', width: `${pct}%`, background: 'var(--accent)', transition: 'width .25s' }}/>
        </div>
      </div>
    );
  }
  return (
    <span className={'rel-chip' + (selected > 0 ? ' rel-chip-accent' : '')} style={{ fontVariantNumeric: 'tabular-nums' }}>
      <span style={{ fontWeight: 600 }}>{selected}</span>
      <span style={{ opacity: 0.7 }}>de {total}</span>
    </span>
  );
}

export function FilenameChip({ name, dim }) {
  return (
    <div style={{
      display: 'inline-flex', alignItems: 'center', gap: 8,
      padding: '6px 10px',
      background: 'var(--bg-subtle)',
      border: '1px dashed var(--border)',
      borderRadius: 8,
      fontFamily: "ui-monospace, 'JetBrains Mono', 'SF Mono', Menlo, monospace",
      fontSize: 11.5,
      color: dim ? 'var(--text-muted)' : 'var(--text-secondary)',
      maxWidth: '100%', overflow: 'hidden',
    }}>
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flex: '0 0 auto', color: 'var(--text-muted)' }}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
      <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{name}</span>
    </div>
  );
}

export function SectionCard({ step, title, hint, children, disabled, flex }) {
  return (
    <div
      className="rel-card"
      style={{
        padding: '14px 16px 16px',
        opacity: disabled ? 0.55 : 1,
        pointerEvents: disabled ? 'none' : 'auto',
        display: 'flex', flexDirection: 'column', gap: 12,
        flex: flex ? '1 1 auto' : '0 0 auto',
        minHeight: flex ? 280 : 'auto',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span style={{
          width: 22, height: 22, borderRadius: 6,
          background: 'var(--accent-soft)', color: 'var(--accent)',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 11.5, fontWeight: 600, fontVariantNumeric: 'tabular-nums',
        }}>{step}</span>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flex: 1, minWidth: 0 }}>
          <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)' }}>{title}</span>
          <span style={{
            fontSize: 12, color: 'var(--text-muted)',
            overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            fontFamily: (hint && (hint.includes('.net') || hint.includes('://'))) ? "ui-monospace, monospace" : 'inherit',
          }}>{hint}</span>
        </div>
      </div>
      <div style={{ flex: flex ? '1 1 auto' : '0 0 auto', minHeight: 0, display: 'flex', flexDirection: 'column' }}>
        {children}
      </div>
    </div>
  );
}
