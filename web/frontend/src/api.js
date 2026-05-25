// Helper de chamadas ao backend. Em dev o Vite faz proxy de /api -> :8002.

async function req(path, options = {}) {
  const resp = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return resp.json();
}

export const api = {
  health: () => req("/health"),
  codigos: (dominio) => req(`/caed/codigos?dominio=${encodeURIComponent(dominio)}`),
  perfis: (dominio, programa) =>
    req(`/caed/perfis?dominio=${encodeURIComponent(dominio)}&programa=${encodeURIComponent(programa)}`),
};
