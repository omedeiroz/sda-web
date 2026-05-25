// Registro central das ferramentas. Adicionar uma ferramenta nova = uma entrada aqui
// + a rota/página correspondente em App.jsx.
//
// tipo:
//   "interna"  -> abre uma rota/página deste app (campo `slug`)
//   "externa"  -> abre outra aplicação web (campo `href`)

import { RELATORIO_URL } from "./config.js";

export const TOOLS = [
  {
    slug: "gera-nome-arquivo",
    nome: "Gera Nome de Arquivo",
    desc: "Monta o nome padrão do arquivo (ARQ_...).",
    sigla: "GA",
    status: "ok",
    tipo: "interna",
  },
  {
    slug: "relatorio-usuario",
    nome: "Relatório de Usuário",
    desc: "Relatório de usuários por perfil (app dedicado).",
    sigla: "RU",
    status: "ok",
    tipo: "externa",
    href: RELATORIO_URL,
  },
  {
    slug: "valida-login",
    nome: "Valida Login",
    desc: "Testa logins em massa.",
    sigla: "VL",
    status: "stub",
  },
  {
    slug: "validar-escrita",
    nome: "Validar Escrita",
    desc: "Valida a escrita de uma base.",
    sigla: "VE",
    status: "stub",
  },
  {
    slug: "tratar-base",
    nome: "Tratar Base",
    desc: "Limpa/normaliza planilhas (import SQL fica no desktop).",
    sigla: "TB",
    status: "stub",
  },
  {
    slug: "baixar-doc-bizagi",
    nome: "Baixar Documento Bizagi",
    desc: "Baixa documentos do Bizagi (requer backend c/ Playwright).",
    sigla: "BD",
    status: "stub",
  },
];
