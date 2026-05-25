import React from 'react';

export function ToastContainer({ toasts, onDismiss }) {
  return (
    <div style={{
      position: 'fixed', right: 18, bottom: 18, zIndex: 100,
      display: 'flex', flexDirection: 'column', alignItems: 'flex-end',
      gap: 8, pointerEvents: 'none',
    }}>
      {toasts.map((t) => (
        <ToastItem key={t.id} toast={t} onDismiss={() => onDismiss(t.id)} />
      ))}
    </div>
  );
}

function ToastItem({ toast, onDismiss }) {
  const colorVar = {
    info: 'var(--accent)',
    success: 'var(--status-ok)',
    warn: 'var(--status-warn)',
    error: 'var(--status-err)',
  }[toast.kind];

  return (
    <div style={{
      pointerEvents: 'auto',
      animation: 'rel-toast-in 0.24s cubic-bezier(.2,.7,.3,1)',
      background: 'var(--bg-elevated)',
      border: '1px solid var(--border)',
      borderLeft: `3px solid ${colorVar}`,
      borderRadius: 10,
      padding: '10px 12px',
      boxShadow: 'var(--shadow-lg)',
      minWidth: 280, maxWidth: 380,
      display: 'flex', gap: 10, alignItems: 'flex-start',
    }}>
      <ToastIcon kind={toast.kind} color={colorVar} />
      <div style={{ flex: 1, minWidth: 0 }}>
        {toast.title && (
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', marginBottom: toast.body ? 2 : 0 }}>
            {toast.title}
          </div>
        )}
        {toast.body && (
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5, wordBreak: 'break-word' }}>
            {toast.body}
          </div>
        )}
      </div>
      <button onClick={onDismiss} aria-label="Fechar" style={{
        color: 'var(--text-muted)', fontSize: 14, lineHeight: 1, padding: 2, borderRadius: 4,
      }}>×</button>
    </div>
  );
}

function ToastIcon({ kind, color }) {
  const common = {
    width: 18, height: 18, fill: 'none', stroke: 'currentColor',
    strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round',
    color, flex: '0 0 auto', marginTop: 1,
  };
  if (kind === 'success') return <svg viewBox="0 0 24 24" {...common}><path d="M20 6 9 17l-5-5"/></svg>;
  if (kind === 'warn')    return <svg viewBox="0 0 24 24" {...common}><path d="M12 9v4"/><path d="M12 17h.01"/><path d="M10.3 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/></svg>;
  if (kind === 'error')   return <svg viewBox="0 0 24 24" {...common}><circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/></svg>;
  return <svg viewBox="0 0 24 24" {...common}><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>;
}
