export function cleanDomain(url) {
  return (url || '').replace(/^https?:\/\//, '').replace(/\/+$/, '').trim();
}

export function suggestFilename({ programa, cod_usuario, cod_hier, perfisCount }) {
  const slug = (programa || 'plataforma')
    .toLowerCase()
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  const date = new Date().toISOString().slice(0, 10);
  const cu = cod_usuario || '___';
  const ch = cod_hier || '____';
  return `relatorio_${slug}_${cu}_${ch}_${perfisCount}perfis_${date}.xlsx`;
}
