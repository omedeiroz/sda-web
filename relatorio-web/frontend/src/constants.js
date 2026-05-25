export const TP_LABEL = {
  ESC: 'Escola',
  MUN: 'Município',
  EST: 'Estado',
  REG: 'Regional',
};

export const TP_ORDER = ['ESC', 'MUN', 'EST', 'REG'];

// Aceita tanto as abreviações (ESC/MUN/EST/REG) quanto o nome completo
// (ESCOLA/MUNICIPIO/ESTADO/REGIONAL) que vêm do backend e devolve sempre
// a chave curta — qualquer outro valor cai em 'OTHER'.
const _TP_NORMALIZE = {
  ESC: 'ESC', MUN: 'MUN', EST: 'EST', REG: 'REG',
  ESCOLA: 'ESC', MUNICIPIO: 'MUN', 'MUNICÍPIO': 'MUN',
  ESTADO: 'EST', REGIONAL: 'REG',
};

export function normalizeTp(tp) {
  const k = (tp || '').toString().trim().toUpperCase();
  return _TP_NORMALIZE[k] || 'OTHER';
}
