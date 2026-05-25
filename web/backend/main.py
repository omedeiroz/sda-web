"""
Backend do SDA Lobby Web (FastAPI).

Endpoints:
  GET  /api/health                      -> ping
  GET  /api/caed/codigos?dominio=...     -> programas/subprogramas/profissional
  GET  /api/caed/perfis?dominio=&prog=   -> perfis de um programa

Stubs (a implementar conforme portamos cada ferramenta):
  POST /api/relatorio                    -> gera Excel de usuarios
  POST /api/valida-login                 -> testa logins em lote
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

import caed

app = FastAPI(title="SDA Lobby API", version="0.1.0")

# Em dev o Vite roda em :5173. Em producao, restrinja aos dominios reais.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"ok": True, "service": "sda-lobby-api"}


@app.get("/api/caed/codigos")
def caed_codigos(dominio: str = Query(..., description="dominio da plataforma CAED")):
    try:
        return caed.descobrir_codigos(dominio)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Falha ao consultar schemas: {exc}")


@app.get("/api/caed/perfis")
def caed_perfis(
    dominio: str = Query(...),
    programa: str = Query(..., description="codigo do programa (3 digitos)"),
):
    try:
        return {"perfis": caed.buscar_perfis(dominio, programa)}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Falha ao buscar perfis: {exc}")


# ─── Stubs (próximas ferramentas) ──────────────────────────────────────────────

@app.post("/api/relatorio")
def relatorio_stub():
    raise HTTPException(status_code=501, detail="Relatorio de Usuario: a implementar.")


@app.post("/api/valida-login")
def valida_login_stub():
    raise HTTPException(status_code=501, detail="Valida Login: a implementar.")
