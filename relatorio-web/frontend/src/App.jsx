import React, { useEffect, useState } from 'react';
import { getPlataformas } from './api.js';
import { cleanDomain } from './utils.js';
import useToast from './hooks/useToast.js';
import useRelatorioForm from './hooks/useRelatorioForm.js';
import { ToastContainer } from './components/Toast.jsx';
import PlatformAutocomplete from './components/PlatformAutocomplete.jsx';
import TwoPane from './components/TwoPane.jsx';
import Select from './components/Select.jsx';
import { SectionCard, CounterBadge, FilenameChip } from './components/Atoms.jsx';

// URL do lobby (app separado). Em produção, defina VITE_LOBBY_URL no build.
const LOBBY_URL = import.meta.env.VITE_LOBBY_URL || 'http://localhost:5175';

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'dark');
  const [accent] = useState('blue');
  const [density] = useState('comfortable');
  const [plataformas, setPlataformas] = useState({});
  const [bootError, setBootError] = useState(null);

  const { toasts, push, dismiss } = useToast();
  const f = useRelatorioForm({ pushToast: push });

  // Carrega plataformas no boot
  useEffect(() => {
    getPlataformas()
      .then((p) => setPlataformas(p || {}))
      .catch((err) => {
        setBootError(err.message || String(err));
        push({ kind: 'error', title: 'Erro ao carregar plataformas', body: String(err.message || err), duration: 0 });
      });
  }, [push]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.setAttribute('data-accent', accent);
    document.documentElement.setAttribute('data-density', density);
    localStorage.setItem('theme', theme);
  }, [theme, accent, density]);

  function toggleTheme() {
    setTheme((t) => (t === 'dark' ? 'light' : 'dark'));
  }

  const canGen = f.platform && f.codUsuario && f.codHier && f.selectedSet.size > 0 && !f.generating;

  return (
    <div style={{
      width: '100vw', height: '100vh', display: 'flex', flexDirection: 'column',
      background: 'var(--bg-window)', color: 'var(--text-primary)',
    }}>
      {/* HEADER */}
      <header style={{
        flex: '0 0 auto',
        height: 52,
        background: 'var(--bg-titlebar)',
        borderBottom: '1px solid var(--border)',
        display: 'flex', alignItems: 'center', padding: '0 20px', gap: 12,
      }}>
        <AppMark />
        <div style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.15 }}>
          <span style={{ fontSize: 14, fontWeight: 600 }}>Gerador de Relatório</span>
          <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>por perfis</span>
        </div>
        <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 8 }}>
          <a
            href={LOBBY_URL}
            title="Voltar ao lobby"
            style={{
              display: 'inline-flex', alignItems: 'center', gap: 6,
              height: 28, padding: '0 12px', borderRadius: 7,
              fontSize: 12.5, fontWeight: 600, textDecoration: 'none',
              color: 'var(--text-secondary)',
              border: '1px solid var(--border)',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.background = 'var(--bg-input)'; e.currentTarget.style.color = 'var(--text-primary)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = 'var(--text-secondary)'; }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>
            Lobby
          </a>
          <button
            onClick={toggleTheme}
            title={theme === 'dark' ? 'Mudar para tema claro' : 'Mudar para tema escuro'}
            style={{
              width: 32, height: 28, borderRadius: 7,
              color: 'var(--text-secondary)',
              display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            }}
            onMouseEnter={(e) => e.currentTarget.style.background = 'var(--bg-input)'}
            onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
          >
            {theme === 'dark'
              ? <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>
              : <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>}
          </button>
        </div>
      </header>

      {/* BODY */}
      <div className="rel-scroll" style={{
        flex: 1, minHeight: 0, overflowY: 'auto',
        padding: '20px 22px 0',
        display: 'flex', flexDirection: 'column', gap: 14,
      }}>
        {/* Card 1 — Plataforma */}
        <SectionCard
          step="1"
          title="Plataforma"
          hint={f.platform ? cleanDomain(f.platform.url) : (bootError ? 'Backend indisponível' : 'Busque pela cidade ou estado')}
        >
          <PlatformAutocomplete
            value={f.platform}
            onChange={f.setPlatform}
            plataformas={plataformas}
            autoFocus
          />
        </SectionCard>

        {/* Card 2 — Códigos */}
        <SectionCard
          step="2"
          title="Códigos da plataforma"
          hint={f.loadingCodigos
            ? 'Carregando códigos...'
            : (f.codigos
                ? `${f.codigos.usuario?.length || 0} programa · ${f.codigos.hierarquia?.length || 0} subprograma`
                : 'Aguardando plataforma')}
          disabled={!f.platform}
        >
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: 12, alignItems: 'end' }}>
            <div>
              <label className="rel-label">Código programa</label>
              <Select
                value={f.codUsuario}
                onChange={f.setCodUsuario}
                options={f.codigos?.usuario || []}
                placeholder={f.loadingCodigos ? 'Carregando...' : '—'}
                disabled={!f.codigos || f.loadingCodigos}
              />
            </div>
            <div>
              <label className="rel-label">Código subprograma</label>
              <Select
                value={f.codHier}
                onChange={f.setCodHier}
                options={f.codigos?.hierarquia || []}
                placeholder={f.loadingCodigos ? 'Carregando...' : '—'}
                disabled={!f.codigos || f.loadingCodigos}
              />
            </div>
            <button
              className="rel-btn rel-btn-primary"
              disabled={!f.codigos || f.loadingPerfis || !f.codUsuario}
              onClick={f.loadPerfis}
              style={{
                opacity: (!f.codigos || !f.codUsuario || f.loadingPerfis) ? 0.55 : 1,
                cursor: (!f.codigos || !f.codUsuario || f.loadingPerfis) ? 'not-allowed' : 'pointer',
              }}
            >
              {f.loadingPerfis ? (
                <>
                  <Spinner /> Carregando…
                </>
              ) : (
                <>
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12a9 9 0 1 1-9-9"/><path d="M21 3v6h-6"/></svg>
                  Carregar perfis
                </>
              )}
            </button>
          </div>
        </SectionCard>

        {/* Card 3 — Perfis */}
        <SectionCard
          step="3"
          title="Perfis"
          hint={f.perfis.length === 0
            ? 'Carregue os perfis para selecionar'
            : `${f.selectedSet.size} de ${f.perfis.length} selecionados`}
          flex
        >
          <TwoPane
            available={f.availableList}
            selected={f.selectedList}
            allLoaded={f.perfis}
            loading={f.loadingPerfis}
            toggle={f.toggle}
            selectAll={f.selectAll}
            deselectAll={f.deselectAll}
            clearSelection={f.clearSelection}
          />
        </SectionCard>

        <div style={{ height: 12 }}/>
      </div>

      {/* FOOTER */}
      <footer style={{
        flex: '0 0 auto',
        borderTop: '1px solid var(--border)',
        background: 'var(--bg-titlebar)',
        padding: '12px 22px',
        display: 'flex', alignItems: 'center', gap: 14,
      }}>
        <CounterBadge selected={f.selectedSet.size} total={f.perfis.length} prominent />
        <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600 }}>
            arquivo de saída
          </div>
          <FilenameChip name={f.filenamePreview} dim={!f.platform || f.selectedSet.size === 0} />
        </div>
        <button
          className="rel-btn rel-btn-primary"
          onClick={f.gerar}
          disabled={!canGen}
          style={{
            height: 44, padding: '0 22px', fontSize: 14, fontWeight: 600,
            opacity: !canGen ? 0.55 : 1,
            cursor: !canGen ? 'not-allowed' : 'pointer',
            minWidth: 180,
          }}
        >
          {f.generating ? (
            <>
              <Spinner /> Gerando...
            </>
          ) : (
            <>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>
              Gerar relatório
            </>
          )}
        </button>
      </footer>

      <ToastContainer toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}

function AppMark() {
  return (
    <div style={{
      width: 26, height: 26, borderRadius: 7,
      background: 'var(--accent)',
      display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
      boxShadow: '0 1px 2px rgba(0,0,0,0.2)',
    }}>
      <svg width="14" height="14" viewBox="0 0 12 12" fill="none">
        <rect x="2" y="7" width="2" height="3" rx="0.5" fill="white" opacity="0.6"/>
        <rect x="5" y="4" width="2" height="6" rx="0.5" fill="white" opacity="0.85"/>
        <rect x="8" y="2" width="2" height="8" rx="0.5" fill="white"/>
      </svg>
    </div>
  );
}

function Spinner() {
  return (
    <svg className="rel-spin" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12a9 9 0 1 1-6.219-8.56"/>
    </svg>
  );
}
