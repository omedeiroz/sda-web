# Gerador de Relatório — Web (React + FastAPI)

Versão web do `relatorio_gui.py`. O **backend** Python (FastAPI) expõe a lógica
de `relatorio.py` como API JSON; o **frontend** React (Vite) consome essa API e
permite baixar o `.xlsx` direto no navegador.

```
.
├── backend/
│   ├── app.py              # FastAPI server (3 endpoints)
│   ├── relatorio.py        # Lógica original — NÃO foi modificada
│   ├── requirements.txt
│   ├── plataformas.json    # ← VOCÊ precisa colocar aqui
│   └── esqueleto_relatorio_usuarios_*.xlsx   # ← VOCÊ precisa colocar aqui
│
└── frontend/
    ├── package.json
    ├── vite.config.js      # proxy /api → :8000
    ├── index.html
    └── src/
        ├── App.jsx
        ├── api.js
        ├── components/
        └── hooks/
```

## Arquivos que VOCÊ precisa colocar em `backend/`

A lógica original depende de:

- `plataformas.json` — dicionário `{nome: url}` das plataformas CAED
- `esqueleto_relatorio_usuarios_escola.xlsx`
- `esqueleto_relatorio_usuarios_municipio.xlsx`
- `esqueleto_relatorio_usuarios_estado.xlsx`
- `esqueleto_relatorio_usuarios_regional.xlsx`

Eles ficam na mesma pasta do `relatorio_gui.py` original — basta copiar todos
para `backend/` antes de subir.

## Rodando em desenvolvimento

### 1. Backend (porta 8000)

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# Mac/Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

Endpoints expostos:

| Método | URL                    | Descrição                                    |
| ------ | ---------------------- | -------------------------------------------- |
| GET    | `/api/health`          | Status                                       |
| GET    | `/api/plataformas`     | Lista de plataformas do `plataformas.json`   |
| POST   | `/api/codigos`         | `{dominio}` → `{usuario, hierarquia}`        |
| POST   | `/api/perfis`          | `{dominio, cod_usuario}` → `{perfis}`        |
| POST   | `/api/gerar`           | Gera e baixa o `.xlsx`                       |

### 2. Frontend (porta 5173)

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Abra **http://localhost:5173**. Vite proxia `/api/*` para o backend em :8000
automaticamente (configurado em `vite.config.js`).

## Build de produção

```bash
cd frontend
npm run build       # gera frontend/dist/
```

Você pode servir `frontend/dist/` por trás do mesmo host do backend (Nginx,
Caddy, etc.) e apontar `/api` para o uvicorn — assim não precisa de CORS.

Para servir tudo com FastAPI (single-server), descomente isto em
`backend/app.py` (após `app = FastAPI(...)`):

```python
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory="../frontend/dist", html=True), name="static")
```

## Funcionalidades

- Autocomplete de plataforma com filtro
- Códigos de **programa** e **subprograma** carregados dinâmicamente
- Two-pane (Disponíveis ↔ Selecionados) com filtro por lado e seleção em massa
- Agrupamento dos perfis por tp_agregado (Escola/Município/Estado/Regional)
- Contador "X de Y perfis selecionados" com barra de progresso
- Preview do nome do arquivo de saída
- Toasts (sucesso, erro, info) em vez de message boxes
- Tema claro/escuro com persistência (localStorage)
- Download do `.xlsx` direto no navegador

## Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn, openpyxl, pandas, requests
- **Frontend:** React 18, Vite 6 (ESM puro, sem dependências de UI)
