"""
Cliente da API do CAED (Parse Server). Reaproveita a lógica dos scripts desktop.
Fica no backend porque usa a Master-Key (não pode ir pro frontend) e evita CORS.
"""

from __future__ import annotations

import json
import re

import pandas as pd
import requests

PARSE_HEADERS = {
    "X-Parse-Application-Id": "portal",
    "X-Parse-Client-Key": "js3.4.2",
    "X-Parse-Master-Key": "(daKjG_?x_xvba9",
    "X-Parse-Installation-Id": "d35b5929-fcc4-45f4-8bed-44f219c2d533",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}


def limpar_dominio(dominio: str) -> str:
    return dominio.replace("https://", "").replace("http://", "").strip().strip("/")


def request_get_all(url: str, where: dict, batch_size: int = 15000, timeout: int = 120) -> list[dict]:
    out: list[dict] = []
    skip = 0
    while True:
        params = {
            "where": json.dumps(where, ensure_ascii=False),
            "limit": batch_size,
            "skip": skip,
        }
        resp = requests.get(url, headers=PARSE_HEADERS, params=params, timeout=timeout)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            break
        out.extend(results)
        if len(results) < batch_size:
            break
        skip += batch_size
    return out


def obter_todos(dominio: str, collection: str, where: dict | None = None) -> pd.DataFrame:
    dominio = limpar_dominio(dominio)
    if where is None:
        where = {"excluido": False}
    url = f"https://{dominio}/portal/classes/{collection}"
    return pd.json_normalize(request_get_all(url, where=where))


def descobrir_codigos(dominio: str, timeout: int = 60) -> dict:
    dominio = limpar_dominio(dominio)
    url = f"https://{dominio}/portal/schemas"
    resp = requests.get(url, headers=PARSE_HEADERS, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    re_usu = re.compile(r"^E_(\d+)_usuario$", re.IGNORECASE)
    re_hier = re.compile(r"^E_(\d+)_(escola|municipio|estado|regional)$", re.IGNORECASE)
    re_prof = re.compile(r"^E_(\d+)_profissional$", re.IGNORECASE)

    usuario, profissional = set(), set()
    hierarquia: dict[str, set] = {}
    for item in data.get("results", []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("className", ""))
        if (m := re_usu.match(name)):
            usuario.add(m.group(1))
        elif (m := re_hier.match(name)):
            hierarquia.setdefault(m.group(1), set()).add(m.group(2).upper())
        elif (m := re_prof.match(name)):
            profissional.add(m.group(1))

    key = lambda x: (len(x), x)
    return {
        "usuario": sorted(usuario, key=key),
        "hierarquia": {k: sorted(v) for k, v in sorted(hierarquia.items(), key=lambda kv: key(kv[0]))},
        "profissional": sorted(profissional, key=key),
    }


def buscar_perfis(dominio: str, cod_programa: str) -> list[dict]:
    df = obter_todos(dominio, f"E_{cod_programa}_perfil", where={"excluido": False})
    if df.empty:
        return []
    out, seen = [], set()
    for _, r in df.iterrows():
        cd = str(r.get("CD_REGISTRO_CAED", "")).strip()
        dc = str(r.get("DC_PERFIL", "")).strip()
        tp = str(r.get("TP_AGREGADO", "")).strip().upper()
        if cd and cd not in seen:
            seen.add(cd)
            out.append({"cd_perfil": cd, "dc_perfil": dc, "tp_agregado": tp})
    return sorted(out, key=lambda p: p["dc_perfil"])
