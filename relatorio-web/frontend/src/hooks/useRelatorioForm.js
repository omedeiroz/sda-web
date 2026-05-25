import { useEffect, useMemo, useState, useCallback } from 'react';
import { getCodigos, getPerfis, gerarRelatorio } from '../api.js';
import { cleanDomain, suggestFilename } from '../utils.js';

export default function useRelatorioForm({ pushToast }) {
  const [platform, setPlatform] = useState(null);              // {nome, url}
  const [codigos, setCodigos] = useState(null);                // {usuario:[], hierarquia:[]}
  const [loadingCodigos, setLoadingCodigos] = useState(false);
  const [codUsuario, setCodUsuario] = useState('');
  const [codHier, setCodHier] = useState('');
  const [perfis, setPerfis] = useState([]);
  const [loadingPerfis, setLoadingPerfis] = useState(false);
  const [selectedSet, setSelectedSet] = useState(new Set());
  const [generating, setGenerating] = useState(false);

  // load codes when platform changes
  useEffect(() => {
    if (!platform) {
      setCodigos(null); setCodUsuario(''); setCodHier('');
      setPerfis([]); setSelectedSet(new Set());
      return;
    }
    let cancelled = false;
    setLoadingCodigos(true);
    setCodigos(null);
    setCodUsuario(''); setCodHier('');
    setPerfis([]); setSelectedSet(new Set());

    getCodigos(cleanDomain(platform.url))
      .then((data) => {
        if (cancelled) return;
        setCodigos(data);
        setCodUsuario(data.usuario?.[0] || '');
        setCodHier(data.hierarquia?.[0] || '');
      })
      .catch((err) => {
        if (cancelled) return;
        pushToast?.({ kind: 'error', title: 'Erro ao buscar códigos', body: String(err.message || err) });
      })
      .finally(() => !cancelled && setLoadingCodigos(false));

    return () => { cancelled = true; };
  }, [platform?.nome, platform?.url, pushToast]);

  const loadPerfis = useCallback(async () => {
    if (!platform || !codUsuario) return;
    setLoadingPerfis(true);
    try {
      const list = await getPerfis(cleanDomain(platform.url), codUsuario);
      setPerfis(list);
      pushToast?.({
        kind: 'success',
        title: 'Perfis carregados',
        body: `${list.length} perfis disponíveis em ${platform.nome}.`,
      });
    } catch (err) {
      pushToast?.({ kind: 'error', title: 'Erro ao carregar perfis', body: String(err.message || err) });
    } finally {
      setLoadingPerfis(false);
    }
  }, [platform, codUsuario, pushToast]);

  const toggle = useCallback((cd) => {
    setSelectedSet((prev) => {
      const next = new Set(prev);
      if (next.has(cd)) next.delete(cd); else next.add(cd);
      return next;
    });
  }, []);

  const selectAll = useCallback((cds) => {
    setSelectedSet((prev) => {
      const next = new Set(prev);
      cds.forEach((c) => next.add(c));
      return next;
    });
  }, []);

  const deselectAll = useCallback((cds) => {
    setSelectedSet((prev) => {
      const next = new Set(prev);
      cds.forEach((c) => next.delete(c));
      return next;
    });
  }, []);

  const clearSelection = useCallback(() => setSelectedSet(new Set()), []);

  const dominio = platform ? cleanDomain(platform.url) : '';
  const selectedList = useMemo(
    () => perfis.filter((p) => selectedSet.has(p.cd_perfil)),
    [perfis, selectedSet],
  );
  const availableList = useMemo(
    () => perfis.filter((p) => !selectedSet.has(p.cd_perfil)),
    [perfis, selectedSet],
  );

  const filenamePreview = useMemo(
    () => suggestFilename({
      programa: platform?.nome,
      cod_usuario: codUsuario,
      cod_hier: codHier,
      perfisCount: selectedSet.size,
    }),
    [platform?.nome, codUsuario, codHier, selectedSet.size],
  );

  const gerar = useCallback(async () => {
    if (!platform) { pushToast?.({ kind: 'error', title: 'Plataforma obrigatória' }); return; }
    if (!codUsuario) { pushToast?.({ kind: 'error', title: 'Código programa inválido' }); return; }
    if (!codHier) { pushToast?.({ kind: 'error', title: 'Código subprograma inválido' }); return; }
    if (selectedSet.size === 0) { pushToast?.({ kind: 'error', title: 'Nenhum perfil selecionado' }); return; }

    setGenerating(true);
    pushToast?.({
      kind: 'info',
      title: 'Gerando relatório...',
      body: `${selectedSet.size} perfis · ${platform.nome}`,
      duration: 2400,
    });
    try {
      const sel = perfis.filter((p) => selectedSet.has(p.cd_perfil));
      const { filename } = await gerarRelatorio({
        dominio: cleanDomain(platform.url),
        programa: platform.nome,
        cod_usuario: codUsuario,
        cod_hierarquia: codHier,
        perfis: sel,
      });
      pushToast?.({
        kind: 'success',
        title: 'Relatório gerado!',
        body: filename,
        duration: 8000,
      });
    } catch (err) {
      pushToast?.({
        kind: 'error',
        title: 'Erro ao gerar relatório',
        body: String(err.message || err),
        duration: 8000,
      });
    } finally {
      setGenerating(false);
    }
  }, [platform, codUsuario, codHier, selectedSet, perfis, pushToast]);

  return {
    platform, setPlatform, dominio,
    loadingCodigos, codigos,
    codUsuario, setCodUsuario,
    codHier, setCodHier,
    loadingPerfis, perfis,
    selectedSet, toggle, selectAll, deselectAll, clearSelection,
    selectedList, availableList,
    loadPerfis, gerar, generating,
    filenamePreview,
  };
}
