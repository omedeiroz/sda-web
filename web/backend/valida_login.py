"""
Lógica do Valida Login (web). Reaproveita o cliente CAED de caed.py.

Funções principais:
  - testar_logins_lote: testa DC_LOGIN/DC_SENHA da collection (ou lista),
    classificando cada resultado.
  - cruzar_profissional_vs_usuario: profissionais sem login na L185 (por CPF).
  - buscar_duplicados_profissional: trios (login, perfil, agregado) repetidos
    entre registros distintos da PROFISSIONAL.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import requests

import caed

LOGIN_CLIENT_VERSION = "js2.19.0"
LOGIN_INSTALLATION_ID = "e81a5a38-86c1-4110-8caf-c13861318490"
TIMEOUT_LOGIN = 20

LOGIN_HEADERS = {
    "X-Parse-Application-Id": "portal",
    "X-Parse-Client-Key": "js3.4.2",
    "X-Parse-Installation-Id": LOGIN_INSTALLATION_ID,
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}

CPF_COLS = ("NU_CPF", "CPF", "NR_CPF", "NUM_CPF")
LOGIN_COLS = ("DC_LOGIN", "LOGIN", "DC_USUARIO")


def _norm_cpf(v) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    if not s or s.lower() == "nan":
        return ""
    return re.sub(r"\D", "", s)


def _achar_col(df: pd.DataFrame, candidatos) -> str | None:
    low = {c.lower(): c for c in df.columns}
    for c in candidatos:
        if c in df.columns:
            return c
        if c.lower() in low:
            return low[c.lower()]
    return None


def _where_perfis(cd_perfis, campo="AR_PERFIL.CD_PERFIL") -> dict:
    base = {"excluido": False}
    if not cd_perfis:
        return base
    variants: list = []
    for cd in cd_perfis:
        variants.append(str(cd))
        try:
            variants.append(int(cd))
        except (ValueError, TypeError):
            pass
    base[campo] = {"$in": variants}
    return base


def testar_login(session: requests.Session, dominio: str, username: str, password: str) -> tuple[int, str]:
    url = f"https://{caed.limpar_dominio(dominio)}/portal/functions/login"
    u = str(username) if username is not None else ""
    p = str(password) if password is not None else ""
    body = {
        "username": u,
        "password": p,
        "provider": {"type": "password", "credentials": {"username": u, "password": p}},
        "_ApplicationId": "portal",
        "_ClientVersion": LOGIN_CLIENT_VERSION,
        "_InstallationId": LOGIN_INSTALLATION_ID,
    }
    try:
        resp = session.post(url, headers=LOGIN_HEADERS, json=body, timeout=TIMEOUT_LOGIN)
        try:
            data = resp.json()
            msg = str(data.get("error") or data.get("message") or data.get("code") or "")
        except Exception:
            msg = (resp.text or "")[:200]
        return resp.status_code, msg[:240]
    except requests.RequestException as exc:
        return -1, str(exc)[:240]


def _classificar(status: int, existe_na_base: bool) -> str:
    if status == 200:
        return "sucesso"
    if status == 401:
        return "nao_autorizado"
    if status == 400:
        return "senha_incorreta" if existe_na_base else "nao_existe"
    if status == -1:
        return "erro_rede"
    return f"erro_{status}"


def buscar_usuarios(dominio: str, programa: str, cd_perfis: list[str] | None) -> pd.DataFrame:
    col = f"E_{programa}_usuario"
    where = _where_perfis(cd_perfis, campo="AR_PERFIL.CD_PERFIL")
    df = caed.obter_todos(dominio, col, where=where)
    if df.empty or "DC_LOGIN" not in df.columns:
        return pd.DataFrame()
    for c in ("DC_LOGIN", "DC_SENHA", "NM_USUARIO", "NU_CPF"):
        if c not in df.columns:
            df[c] = ""
    return df[["DC_LOGIN", "DC_SENHA", "NM_USUARIO", "NU_CPF"]].copy()


def testar_logins_lote(dominio: str, df_users: pd.DataFrame, workers: int = 12,
                       progress=None) -> tuple[list[dict], dict]:
    """
    Testa cada usuário. Senha vazia -> tenta NU_CPF (default CAED).
    Retorna (resultados, contadores).
    `progress(done, total)` opcional para callback de progresso.
    """
    df = df_users.copy()
    for c in ("DC_LOGIN", "DC_SENHA", "NU_CPF", "NM_USUARIO"):
        if c not in df.columns:
            df[c] = ""
        df[c] = df[c].fillna("").astype(str).str.strip()
    df.loc[df["DC_SENHA"].str.lower() == "nan", "DC_SENHA"] = ""
    df = df[df["DC_LOGIN"] != ""].reset_index(drop=True)

    logins_base = set(df["DC_LOGIN"])
    rows = df.to_dict(orient="records")
    total = len(rows)
    contadores = {"sucesso": 0, "senha_incorreta": 0, "nao_existe": 0,
                  "nao_autorizado": 0, "erro_rede": 0, "sem_credencial": 0, "outro": 0}
    resultados: list[dict] = []
    session = requests.Session()

    def task(r):
        login = str(r.get("DC_LOGIN", "")).strip()
        senha = str(r.get("DC_SENHA", "")).strip()
        cpf = str(r.get("NU_CPF", "")).strip()
        origem = "DC_SENHA"
        if not senha and cpf:
            senha, origem = cpf, "NU_CPF (fallback)"
        if not senha:
            return {"DC_LOGIN": login, "NM_USUARIO": r.get("NM_USUARIO", ""), "NU_CPF": cpf,
                    "SENHA_ORIGEM": "(nenhuma)", "STATUS": "sem_credencial",
                    "HTTP_CODE": -1, "MENSAGEM": "Sem DC_SENHA nem CPF."}
        status, msg = testar_login(session, dominio, login, senha)
        cat = _classificar(status, existe_na_base=(login in logins_base))
        return {"DC_LOGIN": login, "NM_USUARIO": r.get("NM_USUARIO", ""), "NU_CPF": cpf,
                "SENHA_ORIGEM": origem, "STATUS": cat, "HTTP_CODE": status, "MENSAGEM": msg}

    done = 0
    with ThreadPoolExecutor(max_workers=max(1, min(32, workers))) as exe:
        futs = [exe.submit(task, r) for r in rows]
        for fut in as_completed(futs):
            res = fut.result()
            resultados.append(res)
            contadores[res["STATUS"]] = contadores.get(res["STATUS"], 0) + 1
            done += 1
            if progress and (done % 10 == 0 or done == total):
                progress(done, total)
    return resultados, contadores


def cruzar_profissional_vs_usuario(dominio, cod_subprograma, cod_programa,
                                   cd_perfis: list[str] | None = None) -> pd.DataFrame:
    col_prof = f"E_{cod_subprograma}_PROFISSIONAL"
    col_usu = f"E_{cod_programa}_usuario"
    where_prof = _where_perfis(cd_perfis, campo="CD_AGRUPADOR_USUARIO.CD_PERFIL")
    where_usu = _where_perfis(cd_perfis, campo="AR_PERFIL.CD_PERFIL")

    df_prof = caed.obter_todos(dominio, col_prof, where=where_prof)
    if df_prof.empty and cd_perfis:
        df_prof = caed.obter_todos(dominio, col_prof, where={"excluido": False})
    df_usu = caed.obter_todos(dominio, col_usu, where=where_usu)
    if df_prof.empty:
        return pd.DataFrame()

    cpf_p = _achar_col(df_prof, CPF_COLS)
    cpf_u = _achar_col(df_usu, CPF_COLS)
    if not cpf_p:
        raise ValueError(f"{col_prof} sem coluna de CPF.")
    df_prof["_CPF"] = df_prof[cpf_p].apply(_norm_cpf)
    cpfs_u = set()
    if not df_usu.empty and cpf_u:
        cpfs_u = {c for c in df_usu[cpf_u].apply(_norm_cpf) if c}
    sem = df_prof[(~df_prof["_CPF"].isin(cpfs_u)) & (df_prof["_CPF"] != "")].copy()
    return sem.drop(columns=["_CPF"], errors="ignore")


def buscar_duplicados_profissional(dominio, cod_subprograma,
                                   cd_perfis: list[str] | None = None) -> pd.DataFrame:
    col = f"E_{cod_subprograma}_PROFISSIONAL"
    where = _where_perfis(cd_perfis, campo="CD_AGRUPADOR_USUARIO.CD_PERFIL")
    df = caed.obter_todos(dominio, col, where=where)
    if df.empty and cd_perfis:
        df = caed.obter_todos(dominio, col, where={"excluido": False})
    if df.empty:
        return pd.DataFrame()

    col_login = _achar_col(df, LOGIN_COLS)
    if not col_login:
        raise ValueError(f"{col} sem coluna de login.")
    if "CD_AGRUPADOR_USUARIO" not in df.columns:
        raise ValueError(f"{col} sem coluna CD_AGRUPADOR_USUARIO.")

    df = df.reset_index(drop=True)
    df["_REC_IDX"] = df.index
    exp = df.explode("CD_AGRUPADOR_USUARIO")
    exp = exp[exp["CD_AGRUPADOR_USUARIO"].apply(lambda x: isinstance(x, dict))].copy()
    exp["_CD_PERFIL"] = exp["CD_AGRUPADOR_USUARIO"].apply(lambda d: str(d.get("CD_PERFIL", "")).strip())
    exp["_DC_PERFIL"] = exp["CD_AGRUPADOR_USUARIO"].apply(lambda d: str(d.get("DC_PERFIL", "")).strip())
    exp["_CD_AGREGADO"] = exp["CD_AGRUPADOR_USUARIO"].apply(lambda d: str(d.get("CD_REFERENCIA_AGREGADO", "")).strip())
    if cd_perfis:
        alvos = {str(c) for c in cd_perfis}
        exp = exp[exp["_CD_PERFIL"].isin(alvos)].copy()
    exp["_DC_LOGIN"] = exp[col_login].apply(lambda v: str(v).strip() if v is not None else "")
    if exp.empty:
        return pd.DataFrame()

    keys = ["_DC_LOGIN", "_CD_PERFIL", "_CD_AGREGADO"]
    # Dedup dentro do mesmo registro (variantes normais nao contam)
    exp = exp.drop_duplicates(subset=["_REC_IDX"] + keys).copy()
    cnt = exp.groupby(keys).size().reset_index(name="_QTD_NO_GRUPO")
    dup_keys = cnt[cnt["_QTD_NO_GRUPO"] > 1].copy()
    if dup_keys.empty:
        return pd.DataFrame()
    dup_keys = dup_keys.sort_values(keys).reset_index(drop=True)
    dup_keys["_GRUPO_DUP"] = range(1, len(dup_keys) + 1)
    merged = exp.merge(dup_keys, on=keys, how="inner").sort_values(["_GRUPO_DUP"] + keys)
    return merged.drop(columns=["CD_AGRUPADOR_USUARIO", "_REC_IDX"], errors="ignore").reset_index(drop=True)
