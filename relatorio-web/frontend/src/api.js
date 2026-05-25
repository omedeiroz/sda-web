/* api.js — thin fetch wrapper around the FastAPI backend.
 *
 * In dev, Vite proxies /api/* to http://localhost:8000.
 * In prod, set window.API_BASE_URL or expect /api to be served by the same origin.
 */

const BASE = (typeof window !== 'undefined' && window.API_BASE_URL) || '';

async function request(path, opts = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      try { detail = await res.text(); } catch {}
    }
    const err = new Error(detail || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return res;
}

export async function getPlataformas() {
  const res = await request('/api/plataformas');
  return res.json();
}

export async function getCodigos(dominio) {
  const res = await request('/api/codigos', {
    method: 'POST',
    body: JSON.stringify({ dominio }),
  });
  return res.json();
}

export async function getPerfis(dominio, cod_usuario) {
  const res = await request('/api/perfis', {
    method: 'POST',
    body: JSON.stringify({ dominio, cod_usuario }),
  });
  const data = await res.json();
  return data.perfis || [];
}

export async function gerarRelatorio({ dominio, programa, cod_usuario, cod_hierarquia, perfis }) {
  const res = await request('/api/gerar', {
    method: 'POST',
    body: JSON.stringify({ dominio, programa, cod_usuario, cod_hierarquia, perfis }),
  });

  // Attempt to read filename from Content-Disposition
  const disp = res.headers.get('Content-Disposition') || '';
  const match = disp.match(/filename\*?=(?:UTF-8'')?\"?([^\";]+)\"?/i);
  const filename = match ? decodeURIComponent(match[1]) : 'relatorio.xlsx';

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);

  return { filename };
}
