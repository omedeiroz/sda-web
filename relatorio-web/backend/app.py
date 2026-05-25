"""
Backend FastAPI — expõe a lógica de relatorio.py como JSON API.

Endpoints:
  GET  /api/plataformas               → dict {nome: url}
  POST /api/codigos                   → {usuario: [...], hierarquia: {...}}
  POST /api/perfis                    → {perfis: [...]}
  POST /api/gerar                     → arquivo .xlsx para download
  GET  /api/health                    → status

Run:
  uvicorn app:app --reload --port 8000
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from relatorio import (
    buscar_perfis_disponiveis,
    descobrir_codigos,
    gerar_relatorio_multi_perfil,
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("relatorio-api")

BASE = Path(__file__).resolve().parent

app = FastAPI(title="Gerador de Relatório", version="1.0.0")

# CORS — libera localhost durante dev (Vite serve em :5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # produção single-origin — o frontend está no mesmo host
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── helpers ─────────────────────────────────────────────────────────────────
def _clean_dominio(url: str) -> str:
    return (url or "").replace("https://", "").replace("http://", "").strip().strip("/")


# ─── schemas (Pydantic) ──────────────────────────────────────────────────────
class CodigosReq(BaseModel):
    dominio: str = Field(..., description="URL ou domínio limpo da plataforma")


class PerfisReq(BaseModel):
    dominio: str
    cod_usuario: str = Field(..., description="Código de programa (ex: '123')")


class PerfilItem(BaseModel):
    cd_perfil: str
    dc_perfil: str
    tp_agregado: str


class GerarReq(BaseModel):
    dominio: str
    programa: str = Field(..., description="Nome legível da plataforma (ex: 'Fortaleza')")
    cod_usuario: str = Field(..., description="Código de programa")
    cod_hierarquia: str = Field(..., description="Código de subprograma")
    perfis: list[PerfilItem]


# ─── endpoints ───────────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/plataformas")
def get_plataformas():
    """Retorna o mapa {nome: url} de plataformas.json (mesmo arquivo do GUI)."""
    p = BASE / "plataformas.json"
    if not p.exists():
        log.warning("plataformas.json não encontrado em %s", p)
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        raise HTTPException(500, f"Erro ao ler plataformas.json: {e}")


@app.post("/api/codigos")
def codigos(req: CodigosReq):
    """Descobre códigos de USUÁRIO e HIERARQUIA disponíveis na plataforma."""
    dominio = _clean_dominio(req.dominio)
    if not dominio:
        raise HTTPException(400, "dominio é obrigatório")

    try:
        result = descobrir_codigos(dominio)
        # result["hierarquia"] vem como dict {cod: [niveis]} —
        # o frontend só precisa das chaves ordenadas
        return {
            "usuario": result.get("usuario", []),
            "hierarquia": sorted(
                (result.get("hierarquia") or {}).keys(),
                key=lambda x: (len(x), x),
            ),
        }
    except Exception as e:
        log.exception("Erro em /api/codigos")
        raise HTTPException(500, f"Erro ao descobrir códigos: {e}")


@app.post("/api/perfis")
def perfis(req: PerfisReq):
    """Lista perfis disponíveis para um (dominio, cod_usuario)."""
    dominio = _clean_dominio(req.dominio)
    if not dominio:
        raise HTTPException(400, "dominio é obrigatório")
    if not req.cod_usuario.isdigit():
        raise HTTPException(400, "cod_usuario inválido (esperado dígitos)")

    try:
        lista = buscar_perfis_disponiveis(dominio, req.cod_usuario)
        return {"perfis": lista}
    except Exception as e:
        log.exception("Erro em /api/perfis")
        raise HTTPException(500, f"Erro ao buscar perfis: {e}")


@app.post("/api/gerar")
def gerar(req: GerarReq):
    """Gera o relatório .xlsx multi-perfil e devolve como download."""
    dominio = _clean_dominio(req.dominio)
    if not dominio:
        raise HTTPException(400, "dominio é obrigatório")
    if not req.programa.strip():
        raise HTTPException(400, "programa é obrigatório")
    if not req.cod_usuario.isdigit():
        raise HTTPException(400, "cod_usuario inválido")
    if not req.cod_hierarquia.isdigit():
        raise HTTPException(400, "cod_hierarquia inválido")
    if not req.perfis:
        raise HTTPException(400, "selecione ao menos 1 perfil")

    perfis_dicts = [p.model_dump() for p in req.perfis]

    try:
        path = gerar_relatorio_multi_perfil(
            dominio=dominio,
            programa=req.programa,
            cod_usuario_3=req.cod_usuario,
            cod_hierarquia_4=req.cod_hierarquia,
            perfis_selecionados=perfis_dicts,
        )
        path = Path(path)
        if not path.exists():
            raise HTTPException(500, f"Arquivo gerado não encontrado: {path}")

        return FileResponse(
            str(path),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=path.name,
        )
    except HTTPException:
        raise
    except Exception as e:
        log.exception("Erro em /api/gerar")
        raise HTTPException(500, f"Erro ao gerar relatório: {e}")


# ─── static frontend (produção) ──────────────────────────────────────────────
# Monta o build do Vite (frontend/dist) na raiz. Tem que ser o ÚLTIMO mount
# pra não interceptar as rotas /api/*.
_DIST = BASE.parent / "frontend" / "dist"
if _DIST.exists() and (_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="frontend")
    log.info("Servindo frontend de %s", _DIST)
else:
    log.warning(
        "Frontend build não encontrado em %s. "
        "Rode `npm run build` em frontend/ ou use o servidor de dev do Vite.",
        _DIST,
    )
