// URLs de apps externos (cada um roda separado). Em produção, defina via
// variáveis de ambiente do Vite (ex: VITE_RELATORIO_URL=http://servidor:8001)
// num arquivo .env ou no build. Sem isso, cai no default de dev.

export const RELATORIO_URL =
  import.meta.env.VITE_RELATORIO_URL || "http://localhost:8001";
