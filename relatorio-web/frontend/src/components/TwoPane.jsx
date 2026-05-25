import React, { useMemo, useState } from 'react';
import { TP_LABEL, TP_ORDER, normalizeTp } from '../constants.js';
import { CounterBadge } from './Atoms.jsx';

function filterPerfis(list, q) {
  const t = (q || '').trim().toLowerCase();
  if (!t) return list;
  return list.filter((p) => p.dc_perfil.toLowerCase().includes(t) || p.cd_perfil.includes(t));
}

export default function TwoPane({
  available, selected, allLoaded, loading,
  toggle, selectAll, deselectAll, clearSelection,
}) {
  const [filtroDisp, setFiltroDisp] = useState('');
  const [filtroSel, setFiltroSel] = useState('');

  const dispFiltered = useMemo(() => filterPerfis(available, filtroDisp), [available, filtroDisp]);
  const selFiltered  = useMemo(() => filterPerfis(selected, filtroSel),    [selected, filtroSel]);
  const dispCDs = dispFiltered.map((p) => p.cd_perfil);
  const selCDs  = selFiltered.map((p) => p.cd_perfil);

  return (
    <div style={{
      flex: 1, minHeight: 0,
      display: 'grid', gridTemplateColumns: '1fr 36px 1fr', gap: 0,
      border: '1px solid var(--border)', borderRadius: 10, overflow: 'hidden',
      background: 'var(--bg-subtle)',
    }}>
      <PaneColumn
        side="left"
        title="Disponíveis"
        count={available.length}
        totalLoaded={allLoaded.length}
        loading={loading}
        items={dispFiltered}
        filtro={filtroDisp} setFiltro={setFiltroDisp}
        onItemClick={(p) => toggle(p.cd_perfil)}
        onBulkAction={() => selectAll(dispCDs)}
        bulkLabel="Selecionar todos"
        emptyText={allLoaded.length === 0
          ? 'Clique em "Carregar perfis" para começar'
          : (available.length === 0 ? 'Todos os perfis já foram selecionados' : 'Nenhum resultado para a busca')}
      />

      <PaneDivider
        onMoveRight={() => selectAll(dispCDs)}
        onMoveLeft={() => deselectAll(selCDs)}
        rightDisabled={dispCDs.length === 0}
        leftDisabled={selCDs.length === 0}
      />

      <PaneColumn
        side="right"
        title="Selecionados"
        count={selected.length}
        totalLoaded={allLoaded.length}
        loading={false}
        items={selFiltered}
        filtro={filtroSel} setFiltro={setFiltroSel}
        onItemClick={(p) => toggle(p.cd_perfil)}
        onBulkAction={clearSelection}
        bulkLabel="Limpar"
        bulkDanger
        emptyText={selected.length === 0 ? 'Nenhum perfil selecionado ainda' : 'Nenhum resultado para a busca'}
      />
    </div>
  );
}

function PaneColumn({ side, title, count, totalLoaded, loading, items, filtro, setFiltro, onItemClick, onBulkAction, bulkLabel, bulkDanger, emptyText }) {
  const grouped = useMemo(() => {
    const m = {};
    items.forEach((p) => {
      const tp = normalizeTp(p.tp_agregado);
      (m[tp] ??= []).push(p);
    });
    const known = TP_ORDER.filter((t) => m[t]?.length).map((t) => [t, m[t]]);
    if (m.OTHER?.length) known.push(['OTHER', m.OTHER]);
    return known;
  }, [items]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: 0, background: 'var(--bg-elevated)' }}>
      <div style={{
        padding: '10px 12px', borderBottom: '1px solid var(--border)',
        display: 'flex', alignItems: 'center', gap: 8,
      }}>
        <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
          {title}
        </span>
        <CounterBadge selected={count} total={totalLoaded} />
        <button
          onClick={onBulkAction}
          disabled={totalLoaded === 0 || count === 0}
          style={{
            marginLeft: 'auto', fontSize: 11, color: bulkDanger ? 'var(--status-err)' : 'var(--accent)',
            padding: '3px 6px', borderRadius: 4, fontWeight: 500,
            opacity: (totalLoaded === 0 || count === 0) ? 0.4 : 1,
            cursor: (totalLoaded === 0 || count === 0) ? 'not-allowed' : 'pointer',
          }}
        >{bulkLabel}</button>
      </div>

      <div style={{ padding: '8px 10px 6px', borderBottom: '1px solid var(--border)' }}>
        <div style={{ position: 'relative' }}>
          <span style={{ position: 'absolute', left: 9, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }}>
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
          </span>
          <input
            className="rel-input"
            placeholder="Filtrar..."
            value={filtro}
            onChange={(e) => setFiltro(e.target.value)}
            style={{ height: 28, paddingLeft: 28, fontSize: 12 }}
            disabled={totalLoaded === 0}
          />
        </div>
      </div>

      <div className="rel-scroll" style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '4px 6px 8px' }}>
        {loading ? (
          <SkeletonList />
        ) : items.length === 0 ? (
          <EmptyState text={emptyText} side={side} loaded={totalLoaded > 0} />
        ) : grouped.map(([tp, list]) => (
          <div key={tp} style={{ marginTop: 6 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '6px 8px 4px' }}>
              <span
                className={tp === 'OTHER' ? 'rel-tp-dot' : `rel-tp-dot rel-tp-${tp}`}
                style={tp === 'OTHER' ? { background: 'var(--text-muted)' } : undefined}
              />
              <span style={{ fontSize: 10.5, fontWeight: 600, letterSpacing: '0.04em', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>
                {TP_LABEL[tp] || 'Outros'}
              </span>
              <span style={{ fontSize: 10.5, color: 'var(--text-muted)', marginLeft: 2 }}>{list.length}</span>
            </div>
            {list.map((p) => <PerfilRow key={p.cd_perfil} perfil={p} side={side} onClick={() => onItemClick(p)} />)}
          </div>
        ))}
      </div>
    </div>
  );
}

function PerfilRow({ perfil, onClick, side }) {
  const [hover, setHover] = useState(false);
  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        width: '100%', textAlign: 'left',
        display: 'flex', alignItems: 'center', gap: 8,
        padding: '7px 10px', borderRadius: 6,
        background: hover ? 'var(--bg-input)' : 'transparent',
        transition: 'background .1s',
      }}
    >
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 1 }}>
        <span style={{ fontSize: 12.5, color: 'var(--text-primary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {perfil.dc_perfil}
        </span>
        <span style={{ fontSize: 10.5, color: 'var(--text-muted)', fontFamily: 'ui-monospace, monospace' }}>
          CD {perfil.cd_perfil}
        </span>
      </div>
      <span style={{ fontSize: 11, color: 'var(--text-muted)', opacity: hover ? 1 : 0, transition: 'opacity .1s' }}>
        {side === 'left' ? '→' : '←'}
      </span>
    </button>
  );
}

function PaneDivider({ onMoveRight, onMoveLeft, rightDisabled, leftDisabled }) {
  return (
    <div style={{
      borderLeft: '1px solid var(--border)', borderRight: '1px solid var(--border)',
      background: 'var(--bg-subtle)',
      display: 'flex', flexDirection: 'column', alignItems: 'center',
      justifyContent: 'center', gap: 8, padding: '8px 0',
    }}>
      <ArrowBtn dir="right" onClick={onMoveRight} disabled={rightDisabled} />
      <ArrowBtn dir="left"  onClick={onMoveLeft}  disabled={leftDisabled} />
    </div>
  );
}

function ArrowBtn({ dir, onClick, disabled }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      title={dir === 'right' ? 'Mover filtrados para Selecionados' : 'Remover filtrados dos Selecionados'}
      style={{
        width: 28, height: 28, borderRadius: 7,
        background: disabled ? 'transparent' : 'var(--bg-elevated)',
        border: `1px solid ${disabled ? 'transparent' : 'var(--border)'}`,
        color: disabled ? 'var(--text-muted)' : 'var(--text-primary)',
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        opacity: disabled ? 0.4 : 1,
        cursor: disabled ? 'not-allowed' : 'pointer',
        transition: 'background .12s',
      }}
      onMouseEnter={(e) => { if (!disabled) { e.currentTarget.style.background = 'var(--accent-soft)'; e.currentTarget.style.color = 'var(--accent)'; } }}
      onMouseLeave={(e) => { if (!disabled) { e.currentTarget.style.background = 'var(--bg-elevated)'; e.currentTarget.style.color = 'var(--text-primary)'; } }}
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ transform: dir === 'left' ? 'rotate(180deg)' : 'none' }}>
        <path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>
      </svg>
    </button>
  );
}

function SkeletonList() {
  return (
    <div style={{ padding: '8px 8px' }}>
      {[0, 1, 2, 3, 4].map((i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 6px', opacity: 1 - i * 0.15 }}>
          <div className="rel-pulse" style={{ flex: 1, height: 12, borderRadius: 3, background: 'var(--bg-input)' }}/>
          <div className="rel-pulse" style={{ width: 36, height: 8, borderRadius: 3, background: 'var(--bg-input)' }}/>
        </div>
      ))}
    </div>
  );
}

function EmptyState({ text, side, loaded }) {
  return (
    <div style={{
      flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
      padding: '20px 16px', textAlign: 'center',
      color: 'var(--text-muted)', fontSize: 12, lineHeight: 1.5,
      minHeight: 140,
    }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'center' }}>
        <div style={{
          width: 36, height: 36, borderRadius: 10,
          background: 'var(--bg-subtle)',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          color: 'var(--text-muted)',
        }}>
          {!loaded ? (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
          ) : side === 'left' ? (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
          ) : (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
          )}
        </div>
        <span>{text}</span>
      </div>
    </div>
  );
}
