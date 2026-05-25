"""
Valida Login — testa logins em massa em plataformas CAED.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from tkinter import Listbox, filedialog, messagebox

import customtkinter as ctk
import pandas as pd
import requests


# ─── Constantes ───────────────────────────────────────────────────────────────

PARSE_HEADERS = {
    "X-Parse-Application-Id": "portal",
    "X-Parse-Client-Key": "js3.4.2",
    "X-Parse-Master-Key": "(daKjG_?x_xvba9",
    "X-Parse-Installation-Id": "d35b5929-fcc4-45f4-8bed-44f219c2d533",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}

LOGIN_CLIENT_VERSION = "js2.19.0"
LOGIN_INSTALLATION_ID = "e81a5a38-86c1-4110-8caf-c13861318490"

DEFAULT_WORKERS = 12
MAX_WORKERS_LIMITE = 32
TIMEOUT_LOGIN = 20

COR_OK = "#4ade80"
COR_WARN = "#fbbf24"
COR_ERR = "#f87171"
COR_INFO = "#7ab3ef"
COR_MUTED = "#9aa0a6"

CPF_COLS = ("NU_CPF", "CPF", "NR_CPF", "NUM_CPF")


# ─── Plataformas (loader) ─────────────────────────────────────────────────────

def _plataformas_path() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "plataformas.json"
    return Path(__file__).resolve().parent / "plataformas.json"


def _load_plataformas() -> dict:
    try:
        with open(_plataformas_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ─── API (Parse Server) ───────────────────────────────────────────────────────

def _limpar_dominio(dominio: str) -> str:
    return dominio.replace("https://", "").replace("http://", "").strip().strip("/")


def _request_get_all(url: str, where: dict, batch_size: int = 15000, timeout: int = 120) -> list[dict]:
    all_results: list[dict] = []
    skip = 0
    while True:
        params = {
            "where": json.dumps(where, ensure_ascii=False),
            "limit": batch_size,
            "skip": skip,
        }
        resp = requests.get(url, headers=PARSE_HEADERS, params=params, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])
        if not results:
            break
        all_results.extend(results)
        # Se o lote veio menor que o pedido, e a ultima pagina.
        if len(results) < batch_size:
            break
        skip += batch_size
    return all_results


def obter_todos(dominio: str, collection: str, where: dict | None = None,
                batch_size: int = 15000) -> pd.DataFrame:
    dominio = _limpar_dominio(dominio)
    if where is None:
        where = {"excluido": False}
    url = f"https://{dominio}/portal/classes/{collection}"
    results = _request_get_all(url, where=where, batch_size=batch_size)
    return pd.json_normalize(results)


def descobrir_codigos(dominio: str, timeout: int = 60) -> dict:
    """Retorna codigos disponiveis para usuario, hierarquia E profissional."""
    dominio = _limpar_dominio(dominio)
    url = f"https://{dominio}/portal/schemas"
    resp = requests.get(url, headers=PARSE_HEADERS, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    re_usu = re.compile(r"^E_(\d+)_usuario$", re.IGNORECASE)
    re_hier = re.compile(r"^E_(\d+)_(escola|municipio|estado|regional)$", re.IGNORECASE)
    re_prof = re.compile(r"^E_(\d+)_profissional$", re.IGNORECASE)

    usuario: set[str] = set()
    hierarquia: dict[str, set] = {}
    profissional: set[str] = set()

    for item in data.get("results", []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("className", ""))
        m = re_usu.match(name)
        if m:
            usuario.add(m.group(1))
            continue
        m = re_hier.match(name)
        if m:
            hierarquia.setdefault(m.group(1), set()).add(m.group(2).upper())
            continue
        m = re_prof.match(name)
        if m:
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
    out: list[dict] = []
    seen: set[str] = set()
    for _, r in df.iterrows():
        cd = str(r.get("CD_REGISTRO_CAED", "")).strip()
        dc = str(r.get("DC_PERFIL", "")).strip()
        tp = str(r.get("TP_AGREGADO", "")).strip().upper()
        if cd and cd not in seen:
            seen.add(cd)
            out.append({"cd_perfil": cd, "dc_perfil": dc, "tp_agregado": tp})
    return sorted(out, key=lambda p: p["dc_perfil"])


LOGIN_HEADERS = {
    "X-Parse-Application-Id": "portal",
    "X-Parse-Client-Key": "js3.4.2",
    "X-Parse-Installation-Id": LOGIN_INSTALLATION_ID,
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}

_debug_lock = threading.Lock()
_debug_logged_once = False


def _dump_primeira_requisicao(url: str, body: dict, status: int, resp_text: str) -> None:
    """Salva a primeira request/response em ~/Documents/valida_login_debug.txt."""
    global _debug_logged_once
    with _debug_lock:
        if _debug_logged_once:
            return
        _debug_logged_once = True
        try:
            log_path = Path.home() / "Documents" / "valida_login_debug.txt"
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n=== {datetime.now().isoformat(timespec='seconds')} ===\n")
                f.write(f"URL: {url}\n")
                f.write(f"BODY: {json.dumps(body, ensure_ascii=False)}\n")
                f.write(f"STATUS: {status}\n")
                f.write(f"RESPONSE: {resp_text[:1000]}\n")
        except Exception:
            pass


def testar_login(session: requests.Session, dominio: str, username: str, password: str) -> tuple[int, str]:
    """Retorna (http_status, mensagem). status == -1 indica erro de rede."""
    url = f"https://{_limpar_dominio(dominio)}/portal/functions/login"
    u = str(username) if username is not None else ""
    p = str(password) if password is not None else ""
    body = {
        "provider": {
            "type": "password",
            "credentials": {"username": u, "password": p},
        },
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
        _dump_primeira_requisicao(url, body, resp.status_code, resp.text or "")
        return resp.status_code, msg[:240]
    except requests.RequestException as exc:
        return -1, str(exc)[:240]


# ─── Logica ───────────────────────────────────────────────────────────────────

def _norm_cpf(v) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    if not s or s.lower() == "nan":
        return ""
    return re.sub(r"\D", "", s)


def _achar_col(df: pd.DataFrame, candidatos) -> str | None:
    cols_lower = {c.lower(): c for c in df.columns}
    for c in candidatos:
        if c in df.columns:
            return c
        if c.lower() in cols_lower:
            return cols_lower[c.lower()]
    return None


LOGIN_COLS = ("DC_LOGIN", "LOGIN", "DC_USUARIO")
PERFIL_COLS = ("CD_PERFIL", "DC_PERFIL", "NM_PERFIL", "TP_PERFIL")
AGREGADO_COLS = ("CD_AGREGADO", "CD_AGREGADO_SUPERIOR", "CD_ESCOLA",
                 "CD_MUNICIPIO", "CD_REGIONAL", "CD_ESTADO", "CD_TURMA")


def _where_perfis(
    cd_perfis: list[str] | None,
    campo: str = "AR_PERFIL.CD_PERFIL",
) -> dict:
    """
    Monta where com filtro por CD_PERFIL (variantes string+int).
    `campo` muda conforme a collection:
      - _usuario:     AR_PERFIL.CD_PERFIL
      - PROFISSIONAL: CD_AGRUPADOR_USUARIO.CD_PERFIL
    """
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


def cruzar_profissional_vs_usuario(
    dominio, cod_subprograma, cod_programa, log_func,
    cd_perfis: list[str] | None = None,
) -> pd.DataFrame:
    """
    Devolve linhas do PROFISSIONAL cujo CPF NAO existe no _usuario.
    Quando `cd_perfis` for informado, filtra ambas as collections por
    AR_PERFIL.CD_PERFIL antes de baixar (corta MUITO o volume).
    """
    col_prof = f"E_{cod_subprograma}_PROFISSIONAL"
    col_usu = f"E_{cod_programa}_usuario"

    where_prof = _where_perfis(cd_perfis, campo="CD_AGRUPADOR_USUARIO.CD_PERFIL")
    where_usu = _where_perfis(cd_perfis, campo="AR_PERFIL.CD_PERFIL")
    if cd_perfis:
        log_func(f"▸ Filtrando por {len(cd_perfis)} perfil(is): {cd_perfis}")

    log_func(f"▸ Baixando {col_prof}…")
    df_prof = obter_todos(dominio, col_prof, where=where_prof)
    log_func(f"  {len(df_prof)} profissionais")
    if df_prof.empty and cd_perfis:
        log_func(
            f"⚠ PROFISSIONAL retornou 0 com filtro. Refazendo sem filtro…"
        )
        df_prof = obter_todos(dominio, col_prof, where={"excluido": False})
        log_func(f"  {len(df_prof)} profissionais (sem filtro)")

    log_func(f"▸ Baixando {col_usu}…")
    df_usu = obter_todos(dominio, col_usu, where=where_usu)
    log_func(f"  {len(df_usu)} usuarios")

    if df_prof.empty:
        log_func("✓ Nenhum profissional para cruzar.")
        return pd.DataFrame()

    cpf_col_prof = _achar_col(df_prof, CPF_COLS)
    cpf_col_usu = _achar_col(df_usu, CPF_COLS)
    if not cpf_col_prof:
        raise ValueError(f"{col_prof} nao tem coluna de CPF.")
    if not cpf_col_usu and not df_usu.empty:
        raise ValueError(f"{col_usu} nao tem coluna de CPF.")

    df_prof["_CPF_NORM"] = df_prof[cpf_col_prof].apply(_norm_cpf)
    cpfs_usu = set()
    if not df_usu.empty:
        df_usu["_CPF_NORM"] = df_usu[cpf_col_usu].apply(_norm_cpf)
        cpfs_usu = {c for c in df_usu["_CPF_NORM"] if c}

    sem_user = df_prof[
        (~df_prof["_CPF_NORM"].isin(cpfs_usu)) & (df_prof["_CPF_NORM"] != "")
    ].copy()
    log_func(f"✓ {len(sem_user)} profissional(is) sem registro na L185")
    return sem_user.drop(columns=["_CPF_NORM"], errors="ignore")


def buscar_duplicados_profissional(
    dominio: str,
    cod_subprograma: str,
    log_func,
    cd_perfis: list[str] | None = None,
) -> pd.DataFrame:
    """
    Detecta duplicados na collection PROFISSIONAL.

    A estrutura do PROFISSIONAL tem CD_AGRUPADOR_USUARIO como array de objetos
    com CD_PERFIL e CD_REFERENCIA_AGREGADO. Explodimos o array e consideramos
    duplicado quando o trio (DC_LOGIN, CD_PERFIL, CD_REFERENCIA_AGREGADO)
    aparece 2+ vezes.
    """
    col_prof = f"E_{cod_subprograma}_PROFISSIONAL"
    where = _where_perfis(cd_perfis, campo="CD_AGRUPADOR_USUARIO.CD_PERFIL")
    if cd_perfis:
        log_func(f"▸ Filtrando por {len(cd_perfis)} perfil(is): {cd_perfis}")

    log_func(f"▸ Baixando {col_prof}…")
    df = obter_todos(dominio, col_prof, where=where)
    log_func(f"  {len(df)} registros")
    if df.empty and cd_perfis:
        log_func("⚠ 0 com filtro de perfil — refazendo sem filtro…")
        df = obter_todos(dominio, col_prof, where={"excluido": False})
        log_func(f"  {len(df)} registros (sem filtro)")
    if df.empty:
        log_func("✓ Nada a verificar.")
        return pd.DataFrame()

    col_login = _achar_col(df, LOGIN_COLS)
    if not col_login:
        raise ValueError(
            f"{col_prof} nao tem coluna de login (procurei: {list(LOGIN_COLS)})."
        )
    if "CD_AGRUPADOR_USUARIO" not in df.columns:
        raise ValueError(f"{col_prof} nao tem coluna CD_AGRUPADOR_USUARIO.")

    log_func("▸ Explodindo CD_AGRUPADOR_USUARIO…")
    # Identificador estavel do registro original (pra dedupar dentro do array)
    df = df.reset_index(drop=True)
    df["_REC_IDX"] = df.index
    df_exp = df.explode("CD_AGRUPADOR_USUARIO")
    df_exp = df_exp[
        df_exp["CD_AGRUPADOR_USUARIO"].apply(lambda x: isinstance(x, dict))
    ].copy()

    df_exp["_CD_PERFIL"] = df_exp["CD_AGRUPADOR_USUARIO"].apply(
        lambda d: str(d.get("CD_PERFIL", "")).strip() if isinstance(d, dict) else ""
    )
    df_exp["_DC_PERFIL"] = df_exp["CD_AGRUPADOR_USUARIO"].apply(
        lambda d: str(d.get("DC_PERFIL", "")).strip() if isinstance(d, dict) else ""
    )
    df_exp["_CD_AGREGADO"] = df_exp["CD_AGRUPADOR_USUARIO"].apply(
        lambda d: str(d.get("CD_REFERENCIA_AGREGADO", "")).strip() if isinstance(d, dict) else ""
    )

    # Mesmo com filtro server-side, o array pode trazer outros perfis do
    # mesmo profissional. Restringe ao(s) perfil(is) escolhido(s).
    if cd_perfis:
        alvos = {str(c) for c in cd_perfis}
        df_exp = df_exp[df_exp["_CD_PERFIL"].isin(alvos)].copy()

    df_exp["_DC_LOGIN"] = df_exp[col_login].apply(
        lambda v: str(v).strip() if v is not None else ""
    )

    if df_exp.empty:
        log_func("✓ Apos filtro, nenhum registro com o perfil escolhido.")
        return pd.DataFrame()

    keys = ["_DC_LOGIN", "_CD_PERFIL", "_CD_AGREGADO"]

    # Dedup DENTRO do mesmo registro: 2+ items com mesmo trio no proprio array
    # nao contam como duplicado (sao variantes normais, ex: cargo ativo + inativo).
    antes_dedup = len(df_exp)
    df_exp = df_exp.drop_duplicates(subset=["_REC_IDX"] + keys).copy()
    log_func(
        f"  {antes_dedup - len(df_exp)} repeticao(oes) dentro do mesmo registro "
        f"ignorada(s); {len(df_exp)} trio(s) unico(s) por registro"
    )

    # Agora conta entre registros distintos
    grupo_cnt = df_exp.groupby(keys).size().reset_index(name="_QTD_NO_GRUPO")
    duplicados_keys = grupo_cnt[grupo_cnt["_QTD_NO_GRUPO"] > 1].copy()
    if duplicados_keys.empty:
        log_func("✓ Nenhum duplicado encontrado.")
        return pd.DataFrame()

    duplicados_keys = duplicados_keys.sort_values(keys).reset_index(drop=True)
    duplicados_keys["_GRUPO_DUP"] = range(1, len(duplicados_keys) + 1)

    merged = df_exp.merge(duplicados_keys, on=keys, how="inner")
    merged = merged.sort_values(["_GRUPO_DUP"] + keys).reset_index(drop=True)

    # Remove colunas auxiliares/nao-serializaveis
    merged = merged.drop(
        columns=["CD_AGRUPADOR_USUARIO", "_REC_IDX"], errors="ignore"
    )

    log_func(
        f"✓ {len(duplicados_keys)} grupo(s) duplicado(s) ENTRE registros, "
        f"{len(merged)} linha(s) afetada(s)."
    )
    return merged


def _classificar(status: int, login_existe_na_base: bool) -> str:
    if status == 200:
        return "sucesso"
    if status == 401:
        return "nao_autorizado"
    if status == 400:
        return "senha_incorreta" if login_existe_na_base else "nao_existe"
    if status == -1:
        return "erro_rede"
    return f"erro_{status}"


def _salvar_excel(df: pd.DataFrame, nome_base: str) -> str:
    pasta = Path.home() / "Documents"
    pasta.mkdir(parents=True, exist_ok=True)
    data_atual = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    caminho = pasta / f"Valida Login - {nome_base} - {data_atual}.xlsx"
    df.to_excel(caminho, index=False)
    return str(caminho)


# ─── GUI ──────────────────────────────────────────────────────────────────────

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Valida Login")
        self.geometry("920x800")
        self.minsize(820, 720)
        self.resizable(True, True)

        # Estado
        self.plataformas: dict = _load_plataformas()
        self._plat_nome: str = ""
        self._plat_url: str = ""
        self._codigos_carregados_para: str = ""
        self._perfis: list[dict] = []
        self._perfil_vars: dict[str, ctk.BooleanVar] = {}

        self._cancel_flag = threading.Event()
        self._executando = False
        self._session = requests.Session()
        self._resultados: list[dict] = []
        self._caminho_excel: str = ""
        self._caminho_excel_cruzar: str = ""

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_plataforma_section()
        self._build_tabs()
        self._build_footer()

    # ── Header ──────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 6))
        ctk.CTkLabel(
            hdr, text="Valida Login",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            hdr, text="Teste de logins em massa nas plataformas CAED",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COR_MUTED,
        ).pack(anchor="w")

    # ── Plataforma + codigos ────────────────────────────────────────────
    def _build_plataforma_section(self):
        card = ctk.CTkFrame(self, corner_radius=12)
        card.grid(row=1, column=0, sticky="ew", padx=24, pady=(8, 8))
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(card, text="Plataforma").grid(row=0, column=0, sticky="nw", padx=16, pady=(14, 8))

        plat = ctk.CTkFrame(card, fg_color="transparent")
        plat.grid(row=0, column=1, sticky="ew", padx=16, pady=(14, 8))
        plat.grid_columnconfigure(0, weight=1)

        self.entry_plat = ctk.CTkEntry(
            plat, placeholder_text="Digite a plataforma (ex: Maranhão)", height=34
        )
        self.entry_plat.grid(row=0, column=0, sticky="ew")
        self.entry_plat.bind("<KeyRelease>", self._on_plat_type)
        self.entry_plat.bind("<FocusIn>", self._on_plat_type)

        self.lbl_plat_url = ctk.CTkLabel(
            plat, text="Nenhuma plataforma selecionada",
            font=ctk.CTkFont(size=11), text_color=COR_MUTED, anchor="w",
        )
        self.lbl_plat_url.grid(row=1, column=0, sticky="ew", pady=(4, 0))

        self.list_plat = Listbox(
            plat, height=5,
            bg="#2b2b2b", fg="#eaeaea", selectbackground="#1f6aa5",
            borderwidth=0, highlightthickness=0,
        )
        self.list_plat.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        self.list_plat.bind("<<ListboxSelect>>", self._on_plat_pick)
        self.list_plat.grid_remove()

        ctk.CTkLabel(card, text="Programa").grid(row=1, column=0, sticky="w", padx=16, pady=(4, 14))
        self.combo_programa = ctk.CTkComboBox(
            card, values=["(selecione a plataforma)"], width=220, height=34, state="readonly"
        )
        self.combo_programa.set("(selecione a plataforma)")
        self.combo_programa.grid(row=1, column=1, sticky="w", padx=16, pady=(4, 14))

        ctk.CTkLabel(card, text="Subprograma").grid(row=2, column=0, sticky="w", padx=16, pady=(0, 14))
        self.combo_subprograma = ctk.CTkComboBox(
            card, values=["(selecione a plataforma)"], width=220, height=34, state="readonly"
        )
        self.combo_subprograma.set("(selecione a plataforma)")
        self.combo_subprograma.grid(row=2, column=1, sticky="w", padx=16, pady=(0, 14))

    # ── Tabs ────────────────────────────────────────────────────────────
    def _build_tabs(self):
        self.tabs = ctk.CTkTabview(self, corner_radius=12)
        self.tabs.grid(row=2, column=0, sticky="nsew", padx=24, pady=(4, 8))

        self.tabs.add("Testar logins")
        self.tabs.add("Cruzar profissional × L185")
        self.tabs.add("Profissional duplicado")

        self._build_tab_testar(self.tabs.tab("Testar logins"))
        self._build_tab_cruzar(self.tabs.tab("Cruzar profissional × L185"))
        self._build_tab_duplicados(self.tabs.tab("Profissional duplicado"))

    # ── Tab: Testar logins ──────────────────────────────────────────────
    def _build_tab_testar(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        origem = ctk.CTkFrame(parent, fg_color="transparent")
        origem.grid(row=0, column=0, sticky="ew", padx=4, pady=(12, 8))

        ctk.CTkLabel(origem, text="Origem", font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=COR_MUTED).grid(row=0, column=0, sticky="w", padx=(8, 16))

        self.origem_var = ctk.StringVar(value="plataforma")
        ctk.CTkRadioButton(
            origem, text="Da plataforma (filtrar por perfis)",
            variable=self.origem_var, value="plataforma",
            command=self._on_origem_change,
        ).grid(row=0, column=1, sticky="w", padx=(0, 16))
        ctk.CTkRadioButton(
            origem, text="Arquivo Excel externo (L185)",
            variable=self.origem_var, value="arquivo",
            command=self._on_origem_change,
        ).grid(row=0, column=2, sticky="w")

        # Frame perfis
        self.frame_perfis = ctk.CTkFrame(parent, corner_radius=10)
        self.frame_perfis.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 8))
        self.frame_perfis.grid_columnconfigure(0, weight=1)
        self.frame_perfis.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(self.frame_perfis, text="Perfis disponíveis",
                     font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=COR_MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=(10, 4))

        topo = ctk.CTkFrame(self.frame_perfis, fg_color="transparent")
        topo.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 6))
        topo.grid_columnconfigure(0, weight=1)

        self.entry_busca_perfil = ctk.CTkEntry(
            topo, placeholder_text="Filtrar perfis…", height=30
        )
        self.entry_busca_perfil.grid(row=0, column=0, sticky="ew", padx=(4, 6))
        self.entry_busca_perfil.bind("<KeyRelease>", lambda _e: self._filtrar_perfis())

        self.btn_carregar_perfis = ctk.CTkButton(
            topo, text="Carregar perfis", width=140, height=30,
            command=self._on_carregar_perfis,
        )
        self.btn_carregar_perfis.grid(row=0, column=1)

        self.scroll_perfis = ctk.CTkScrollableFrame(self.frame_perfis, height=220)
        self.scroll_perfis.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 6))
        self.scroll_perfis.grid_columnconfigure(0, weight=1)

        self.lbl_perfis_msg = ctk.CTkLabel(
            self.scroll_perfis,
            text="Selecione a plataforma e clique em Carregar perfis.",
            text_color=COR_MUTED,
        )
        self.lbl_perfis_msg.grid(row=0, column=0, padx=10, pady=20)

        bot_sel = ctk.CTkFrame(self.frame_perfis, fg_color="transparent")
        bot_sel.grid(row=3, column=0, sticky="w", padx=8, pady=(0, 10))
        ctk.CTkButton(bot_sel, text="Selecionar todos", width=130, height=26,
                      command=self._marcar_todos).pack(side="left", padx=(4, 6))
        ctk.CTkButton(bot_sel, text="Desmarcar todos", width=130, height=26,
                      command=self._desmarcar_todos).pack(side="left")

        # Frame arquivo (oculto por default)
        self.frame_arquivo = ctk.CTkFrame(parent, corner_radius=10)
        self.frame_arquivo.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.frame_arquivo, text="Arquivo Excel L185 (colunas DC_LOGIN e DC_SENHA)",
                     font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=COR_MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=(10, 6))

        sel = ctk.CTkFrame(self.frame_arquivo, fg_color="transparent")
        sel.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 10))
        sel.grid_columnconfigure(0, weight=1)

        self._arquivo_path = ctk.StringVar(value="")
        self.entry_arquivo = ctk.CTkEntry(sel, textvariable=self._arquivo_path,
                                          placeholder_text="Nenhum arquivo selecionado", height=34)
        self.entry_arquivo.grid(row=0, column=0, sticky="ew", padx=(4, 6))
        ctk.CTkButton(sel, text="Escolher…", width=110, height=34,
                      command=self._escolher_arquivo).grid(row=0, column=1)

        # Linha execucao
        exec_row = ctk.CTkFrame(parent, fg_color="transparent")
        exec_row.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 8))
        exec_row.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(exec_row, text="Threads:", text_color=COR_MUTED).grid(
            row=0, column=0, sticky="w", padx=(8, 6)
        )
        self.entry_workers = ctk.CTkEntry(exec_row, width=70, height=30)
        self.entry_workers.insert(0, str(DEFAULT_WORKERS))
        self.entry_workers.grid(row=0, column=1, sticky="w", padx=(0, 16))

        self.btn_iniciar = ctk.CTkButton(
            exec_row, text="▶  Iniciar teste", width=180, height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_iniciar_testes,
        )
        self.btn_iniciar.grid(row=0, column=2, padx=(0, 8))

        self.btn_cancelar = ctk.CTkButton(
            exec_row, text="Cancelar", width=100, height=36,
            fg_color="#7f1d1d", hover_color="#991b1b",
            command=self._on_cancelar,
            state="disabled",
        )
        self.btn_cancelar.grid(row=0, column=3, sticky="w")

        self.btn_abrir_excel = ctk.CTkButton(
            exec_row, text="Abrir Excel", width=110, height=36,
            command=self._abrir_excel,
            state="disabled",
        )
        self.btn_abrir_excel.grid(row=0, column=4, sticky="e", padx=(0, 4))

    # ── Tab: Cruzar ─────────────────────────────────────────────────────
    def _build_tab_cruzar(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        info = ctk.CTkFrame(parent, corner_radius=10)
        info.grid(row=0, column=0, sticky="ew", padx=4, pady=(12, 8))
        info.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            info,
            text=(
                "Cruza E_<subprograma>_PROFISSIONAL × E_<programa>_usuario por CPF "
                "e lista os profissionais que ainda não têm login na L185.\n"
                "Filtra ambas as collections pelos PERFIS selecionados na aba "
                "'Testar logins' (carregue e marque os perfis lá antes de cruzar)."
            ),
            text_color=COR_MUTED, justify="left", wraplength=820,
        ).grid(row=0, column=0, sticky="w", padx=12, pady=10)

        log_card = ctk.CTkFrame(parent, corner_radius=10)
        log_card.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 8))
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(log_card, text="Log",
                     font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=COR_MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=(8, 4))

        self.log_cruzar = ctk.CTkTextbox(log_card, height=300, corner_radius=8)
        self.log_cruzar.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.log_cruzar.configure(state="disabled")

        botoes = ctk.CTkFrame(parent, fg_color="transparent")
        botoes.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 8))
        botoes.grid_columnconfigure(2, weight=1)

        self.btn_cruzar = ctk.CTkButton(
            botoes, text="🔎  Buscar profissionais sem login", width=260, height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_cruzar,
        )
        self.btn_cruzar.grid(row=0, column=0, padx=(8, 8))

        self.btn_abrir_cruzar = ctk.CTkButton(
            botoes, text="Abrir Excel", width=110, height=36,
            command=self._abrir_excel_cruzar,
            state="disabled",
        )
        self.btn_abrir_cruzar.grid(row=0, column=1, sticky="w")

    # ── Tab: Profissional duplicado ────────────────────────────────────
    def _build_tab_duplicados(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        info = ctk.CTkFrame(parent, corner_radius=10)
        info.grid(row=0, column=0, sticky="ew", padx=4, pady=(12, 8))
        info.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            info,
            text=(
                "Busca duplicados na E_<subprograma>_PROFISSIONAL.\n"
                "Considera duplicado quando 2+ linhas têm o MESMO trio: "
                "DC_LOGIN + perfil + agregado (ex: mesmo professor "
                "registrado 2 vezes na mesma escola com o mesmo perfil)."
            ),
            text_color=COR_MUTED, justify="left", wraplength=820,
        ).grid(row=0, column=0, sticky="w", padx=12, pady=10)

        # Seletor de perfil dedicado pra esta aba
        sel = ctk.CTkFrame(parent, corner_radius=10)
        sel.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))
        sel.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(sel, text="Perfil",
                     font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=COR_MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=10)

        self.combo_perfil_dup = ctk.CTkComboBox(
            sel,
            values=["(carregue perfis na aba 'Testar logins')"],
            height=34, state="readonly",
        )
        self.combo_perfil_dup.set("(carregue perfis na aba 'Testar logins')")
        self.combo_perfil_dup.grid(row=0, column=1, sticky="ew", padx=12, pady=10)

        self.btn_recarregar_perfis_dup = ctk.CTkButton(
            sel, text="Atualizar lista", width=130, height=34,
            command=self._refresh_combo_perfil_dup,
        )
        self.btn_recarregar_perfis_dup.grid(row=0, column=2, padx=(0, 12), pady=10)

        log_card = ctk.CTkFrame(parent, corner_radius=10)
        log_card.grid(row=2, column=0, sticky="nsew", padx=4, pady=(0, 8))
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(log_card, text="Log",
                     font=ctk.CTkFont(size=10, weight="bold"),
                     text_color=COR_MUTED).grid(row=0, column=0, sticky="w", padx=12, pady=(8, 4))

        self.log_dup = ctk.CTkTextbox(log_card, height=300, corner_radius=8)
        self.log_dup.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.log_dup.configure(state="disabled")

        botoes = ctk.CTkFrame(parent, fg_color="transparent")
        botoes.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 8))
        botoes.grid_columnconfigure(2, weight=1)

        self.btn_dup = ctk.CTkButton(
            botoes, text="🔎  Buscar profissionais duplicados", width=280, height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_buscar_duplicados,
        )
        self.btn_dup.grid(row=0, column=0, padx=(8, 8))

        self.btn_abrir_dup = ctk.CTkButton(
            botoes, text="Abrir Excel", width=110, height=36,
            command=self._abrir_excel_dup,
            state="disabled",
        )
        self.btn_abrir_dup.grid(row=0, column=1, sticky="w")

        self._caminho_excel_dup: str = ""

    # ── Footer ──────────────────────────────────────────────────────────
    def _build_footer(self):
        ft = ctk.CTkFrame(self, fg_color="transparent")
        ft.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 16))
        ft.grid_columnconfigure(0, weight=1)

        self.progress = ctk.CTkProgressBar(ft, height=10)
        self.progress.grid(row=0, column=0, sticky="ew", padx=(4, 12))
        self.progress.set(0)

        self.lbl_progresso = ctk.CTkLabel(
            ft, text="Pronto.", text_color=COR_MUTED,
            font=ctk.CTkFont(size=11),
        )
        self.lbl_progresso.grid(row=0, column=1, sticky="e", padx=(0, 4))

        self.lbl_contadores = ctk.CTkLabel(
            ft, text="", text_color=COR_MUTED,
            font=ctk.CTkFont(family="Consolas", size=11),
        )
        self.lbl_contadores.grid(row=1, column=0, columnspan=2, sticky="w", padx=4, pady=(6, 0))

    # ──────────────────────────────────────────────────────────────────
    # Plataforma callbacks
    # ──────────────────────────────────────────────────────────────────
    def _on_plat_type(self, _event=None):
        termo = self.entry_plat.get().strip().lower()
        nomes = sorted(self.plataformas.keys())
        filtrados = [n for n in nomes if termo in n.lower()] if termo else nomes

        self.list_plat.delete(0, "end")
        for n in filtrados:
            self.list_plat.insert("end", n)
        if filtrados:
            self.list_plat.grid()
        else:
            self.list_plat.grid_remove()

        exato = next((n for n in nomes if n.lower() == termo), None)
        if exato:
            self._set_plataforma(exato)
        else:
            self._plat_nome = ""
            self._plat_url = ""
            self.lbl_plat_url.configure(text="Nenhuma plataforma selecionada", text_color=COR_MUTED)

    def _on_plat_pick(self, _event=None):
        sel = self.list_plat.curselection()
        if not sel:
            return
        nome = self.list_plat.get(sel[0])
        self.entry_plat.delete(0, "end")
        self.entry_plat.insert(0, nome)
        self._set_plataforma(nome)
        self.list_plat.grid_remove()

    def _set_plataforma(self, nome: str):
        url = self.plataformas.get(nome, "")
        self._plat_nome = nome
        self._plat_url = url
        self.lbl_plat_url.configure(text=f"→  {url}", text_color=COR_INFO)
        if nome and nome != self._codigos_carregados_para:
            self._codigos_carregados_para = nome
            self._carregar_codigos(url)

    def _resolver_plataforma(self) -> tuple[str, str]:
        nome = self._plat_nome
        url = self._plat_url
        if not url:
            digitado = self.entry_plat.get().strip()
            for k, v in self.plataformas.items():
                if k.lower() == digitado.lower():
                    nome, url = k, v
                    break
        return nome, _limpar_dominio(url)

    def _carregar_codigos(self, url: str):
        dominio = _limpar_dominio(url)
        if not dominio:
            return
        for combo in (self.combo_programa, self.combo_subprograma):
            combo.configure(values=["(carregando…)"])
            combo.set("(carregando…)")

        def work():
            try:
                codigos = descobrir_codigos(dominio)
                self.after(0, lambda: self._popular_codigos(codigos))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._popular_codigos(None, erro=msg))

        threading.Thread(target=work, daemon=True).start()

    def _popular_codigos(self, codigos: dict | None, erro: str = ""):
        if codigos is None:
            falha = [f"(erro: {erro[:40]})"] if erro else ["(erro ao buscar)"]
            for combo in (self.combo_programa, self.combo_subprograma):
                combo.configure(values=falha)
                combo.set(falha[0])
            self.lbl_progresso.configure(text="Erro ao buscar códigos.", text_color=COR_ERR)
            return

        prog = codigos.get("usuario", [])
        sub_set = set(codigos.get("hierarquia", {}).keys()) | set(codigos.get("profissional", []))
        sub = sorted(sub_set, key=lambda x: (len(x), x))

        if prog:
            self.combo_programa.configure(values=prog)
            self.combo_programa.set(prog[0])
        else:
            self.combo_programa.configure(values=["(nenhum)"])
            self.combo_programa.set("(nenhum)")

        if sub:
            self.combo_subprograma.configure(values=sub)
            self.combo_subprograma.set(sub[0])
        else:
            self.combo_subprograma.configure(values=["(nenhum)"])
            self.combo_subprograma.set("(nenhum)")

        self.lbl_progresso.configure(
            text=f"{len(prog)} programa(s) · {len(sub)} subprograma(s) detectados.",
            text_color=COR_INFO,
        )

    # ──────────────────────────────────────────────────────────────────
    # Origem
    # ──────────────────────────────────────────────────────────────────
    def _on_origem_change(self):
        if self.origem_var.get() == "plataforma":
            self.frame_arquivo.grid_remove()
            self.frame_perfis.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 8))
        else:
            self.frame_perfis.grid_remove()
            self.frame_arquivo.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 8))

    def _escolher_arquivo(self):
        path = filedialog.askopenfilename(
            title="Escolher arquivo L185",
            filetypes=[("Excel", "*.xlsx *.xls *.xlsm"), ("Todos", "*.*")],
        )
        if path:
            self._arquivo_path.set(path)

    # ──────────────────────────────────────────────────────────────────
    # Perfis
    # ──────────────────────────────────────────────────────────────────
    def _on_carregar_perfis(self):
        _, dominio = self._resolver_plataforma()
        cod_prog = self.combo_programa.get().strip()
        if not dominio:
            messagebox.showerror("Erro", "Selecione uma plataforma válida.")
            return
        if not cod_prog.isdigit():
            messagebox.showerror("Erro", "Selecione um Programa válido.")
            return

        self._set_busy(True, "Carregando perfis…")

        def work():
            try:
                perfis = buscar_perfis(dominio, cod_prog)
                self.after(0, lambda: self._renderizar_perfis(perfis))
                self.after(0, lambda: self._set_busy(False, f"{len(perfis)} perfis carregados."))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._set_busy(False, "Erro ao carregar perfis."))
                self.after(0, lambda: messagebox.showerror("Erro", f"Falha:\n{msg}"))

        threading.Thread(target=work, daemon=True).start()

    def _renderizar_perfis(self, perfis: list[dict]):
        self._perfis = perfis
        self._perfil_vars = {p["cd_perfil"]: ctk.BooleanVar(value=False) for p in perfis}
        # Atualiza o combo da aba Profissional duplicado com os mesmos perfis
        self._refresh_combo_perfil_dup()

        for w in self.scroll_perfis.winfo_children():
            w.destroy()

        if not perfis:
            ctk.CTkLabel(
                self.scroll_perfis,
                text="Nenhum perfil encontrado.", text_color=COR_MUTED,
            ).grid(row=0, column=0, padx=10, pady=20)
            return

        grupos: dict[str, list[dict]] = {}
        for p in perfis:
            grupos.setdefault(p["tp_agregado"], []).append(p)

        row = 0
        for tp, lista in grupos.items():
            ctk.CTkLabel(
                self.scroll_perfis,
                text=f"── {tp or '?'} ──",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=COR_INFO,
            ).grid(row=row, column=0, sticky="w", padx=8, pady=(8, 2))
            row += 1
            for p in lista:
                cb = ctk.CTkCheckBox(
                    self.scroll_perfis,
                    text=f"{p['dc_perfil']}  (CD: {p['cd_perfil']})",
                    variable=self._perfil_vars[p["cd_perfil"]],
                    font=ctk.CTkFont(size=12),
                )
                cb.grid(row=row, column=0, sticky="w", padx=16, pady=2)
                row += 1

    def _filtrar_perfis(self):
        termo = self.entry_busca_perfil.get().strip().lower()
        for w in self.scroll_perfis.winfo_children():
            w.destroy()
        filtrados = (
            self._perfis if not termo
            else [p for p in self._perfis
                  if termo in p["dc_perfil"].lower() or termo in p["cd_perfil"]]
        )
        if not filtrados:
            ctk.CTkLabel(self.scroll_perfis, text="Nenhum perfil corresponde.",
                         text_color=COR_MUTED).grid(row=0, column=0, padx=10, pady=20)
            return
        for i, p in enumerate(filtrados):
            cb = ctk.CTkCheckBox(
                self.scroll_perfis,
                text=f"{p['dc_perfil']}  (CD: {p['cd_perfil']})",
                variable=self._perfil_vars[p["cd_perfil"]],
                font=ctk.CTkFont(size=12),
            )
            cb.grid(row=i, column=0, sticky="w", padx=16, pady=2)

    def _marcar_todos(self):
        for v in self._perfil_vars.values():
            v.set(True)

    def _desmarcar_todos(self):
        for v in self._perfil_vars.values():
            v.set(False)

    def _perfis_selecionados(self) -> list[dict]:
        return [p for p in self._perfis
                if self._perfil_vars.get(p["cd_perfil"]) and self._perfil_vars[p["cd_perfil"]].get()]

    # ──────────────────────────────────────────────────────────────────
    # Testar logins
    # ──────────────────────────────────────────────────────────────────
    def _on_iniciar_testes(self):
        if self._executando:
            return
        _, dominio = self._resolver_plataforma()
        cod_prog = self.combo_programa.get().strip()
        if not dominio:
            messagebox.showerror("Erro", "Selecione uma plataforma.")
            return
        if not cod_prog.isdigit():
            messagebox.showerror("Erro", "Selecione um Programa.")
            return

        # Zera contadores e progresso assim que clicar (antes mesmo da busca).
        self._resetar_contadores()

        try:
            n_workers = max(1, min(MAX_WORKERS_LIMITE, int(self.entry_workers.get().strip())))
        except ValueError:
            n_workers = DEFAULT_WORKERS

        origem = self.origem_var.get()
        if origem == "plataforma":
            perfis_sel = self._perfis_selecionados()
            self._set_busy(True, "Buscando usuários da plataforma…")

            def work_plataforma():
                try:
                    df_users = self._buscar_usuarios_plataforma(dominio, cod_prog, perfis_sel)
                    if df_users.empty:
                        self.after(0, lambda: self._set_busy(False, "Nenhum usuário encontrado."))
                        self.after(0, lambda: messagebox.showinfo(
                            "Sem usuários",
                            "Nenhum usuário corresponde ao filtro selecionado.",
                        ))
                        return
                    self.after(0, lambda: self._executar_teste(df_users, dominio, n_workers, None))
                except Exception as e:
                    msg = str(e)
                    self.after(0, lambda: self._set_busy(False, "Erro."))
                    self.after(0, lambda: messagebox.showerror("Erro", msg))

            threading.Thread(target=work_plataforma, daemon=True).start()
        else:
            path = self._arquivo_path.get().strip()
            if not path or not os.path.isfile(path):
                messagebox.showerror("Erro", "Selecione um arquivo Excel válido.")
                return
            self._set_busy(True, "Lendo arquivo + cruzando com a base…")

            def work_arquivo():
                try:
                    df_users = self._carregar_arquivo_185(path)
                    self.after(0, lambda: self.lbl_progresso.configure(
                        text="Baixando DC_LOGINs da plataforma…", text_color=COR_INFO))
                    df_base = obter_todos(dominio, f"E_{cod_prog}_usuario")
                    logins_base = set(
                        str(x).strip() for x in df_base.get("DC_LOGIN", pd.Series(dtype=str)).dropna()
                    )
                    self.after(0, lambda: self._executar_teste(df_users, dominio, n_workers, logins_base))
                except Exception as e:
                    msg = str(e)
                    self.after(0, lambda: self._set_busy(False, "Erro."))
                    self.after(0, lambda: messagebox.showerror("Erro", msg))

            threading.Thread(target=work_arquivo, daemon=True).start()

    def _buscar_usuarios_plataforma(self, dominio, cod_prog, perfis_sel) -> pd.DataFrame:
        col_usu = f"E_{cod_prog}_usuario"
        if perfis_sel:
            cds: list = []
            for p in perfis_sel:
                cds.append(str(p["cd_perfil"]))
                try:
                    cds.append(int(p["cd_perfil"]))
                except (ValueError, TypeError):
                    pass
            where = {"excluido": False, "AR_PERFIL.CD_PERFIL": {"$in": cds}}
        else:
            where = {"excluido": False}
        df = obter_todos(dominio, col_usu, where=where)
        if df.empty or "DC_LOGIN" not in df.columns:
            return pd.DataFrame()
        for c in ("DC_LOGIN", "DC_SENHA", "NM_USUARIO", "NU_CPF"):
            if c not in df.columns:
                df[c] = ""
        return df[["DC_LOGIN", "DC_SENHA", "NM_USUARIO", "NU_CPF"]].copy()

    def _carregar_arquivo_185(self, path: str) -> pd.DataFrame:
        df = pd.read_excel(path, dtype=str)
        cmap = {c.lower(): c for c in df.columns}
        col_login = cmap.get("dc_login") or cmap.get("login") or cmap.get("dc_usuario")
        col_senha = cmap.get("dc_senha") or cmap.get("senha") or cmap.get("password")
        if not col_login or not col_senha:
            raise ValueError(
                "Arquivo precisa ter colunas DC_LOGIN e DC_SENHA (ou variantes 'login'/'senha')."
            )
        df = df.rename(columns={col_login: "DC_LOGIN", col_senha: "DC_SENHA"})
        for c in ("NM_USUARIO", "NU_CPF"):
            if c not in df.columns:
                df[c] = ""
        df = df[df["DC_LOGIN"].notna() & (df["DC_LOGIN"].astype(str).str.strip() != "")]
        return df[["DC_LOGIN", "DC_SENHA", "NM_USUARIO", "NU_CPF"]].reset_index(drop=True)

    def _executar_teste(self, df_users, dominio, n_workers, login_existe_externo):
        global _debug_logged_once
        _debug_logged_once = False  # reset por execucao

        df_users = df_users.copy()
        df_users["DC_LOGIN"] = df_users["DC_LOGIN"].fillna("").astype(str).str.strip()
        df_users["DC_SENHA"] = df_users["DC_SENHA"].fillna("").astype(str).str.strip()
        df_users["NU_CPF"] = df_users["NU_CPF"].fillna("").astype(str).str.strip()
        df_users.loc[df_users["DC_SENHA"].str.lower() == "nan", "DC_SENHA"] = ""

        # Dump da primeira linha (pra confirmar se DC_SENHA veio mesmo vazio da API)
        try:
            log_path = Path.home() / "Documents" / "valida_login_debug.txt"
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n--- df_users {datetime.now().isoformat(timespec='seconds')} ---\n")
                f.write(f"Total linhas: {len(df_users)}\n")
                if not df_users.empty:
                    amostra = df_users.head(3).to_dict(orient="records")
                    f.write(f"Primeiras 3 linhas: {amostra}\n")
                qtd_sem_senha = (df_users["DC_SENHA"] == "").sum()
                f.write(f"Sem DC_SENHA: {qtd_sem_senha}/{len(df_users)}\n")
        except Exception:
            pass

        # Descarta sem DC_LOGIN. Sem DC_SENHA usa NU_CPF como fallback (senha
        # default do CAED). Sem nenhum dos dois: marcado como sem_credencial.
        df_users = df_users[df_users["DC_LOGIN"] != ""].reset_index(drop=True)
        if df_users.empty:
            self._set_busy(False, "Nenhum usuário com DC_LOGIN para testar.")
            return

        self._executando = True
        self._cancel_flag.clear()
        self._resultados = []
        self.btn_iniciar.configure(state="disabled")
        self.btn_cancelar.configure(state="normal")
        self.btn_abrir_excel.configure(state="disabled")
        self.progress.set(0)
        self.lbl_progresso.configure(
            text=f"Testando {len(df_users):,} login(s) com {n_workers} threads…",
            text_color=COR_INFO,
        )

        total = len(df_users)
        contadores = {
            "sucesso": 0, "senha_incorreta": 0, "nao_existe": 0,
            "nao_autorizado": 0, "erro_rede": 0, "sem_credencial": 0, "outro": 0,
        }
        if login_existe_externo is not None:
            logins_base = login_existe_externo
        else:
            logins_base = set(df_users["DC_LOGIN"].astype(str).str.strip())

        def task(row_dict):
            if self._cancel_flag.is_set():
                return None
            login = str(row_dict.get("DC_LOGIN", "")).strip()
            senha = str(row_dict.get("DC_SENHA", "")).strip()
            cpf = str(row_dict.get("NU_CPF", "")).strip()
            if not login:
                return None
            # Se DC_SENHA estiver vazia, tenta o CPF (senha default do CAED)
            origem_senha = "DC_SENHA"
            if not senha and cpf:
                senha = cpf
                origem_senha = "NU_CPF (fallback)"
            if not senha:
                return {
                    "DC_LOGIN": login,
                    "NM_USUARIO": row_dict.get("NM_USUARIO", ""),
                    "NU_CPF": cpf,
                    "SENHA_ORIGEM": "(nenhuma)",
                    "STATUS": "sem_credencial",
                    "HTTP_CODE": -1,
                    "MENSAGEM": "Sem DC_SENHA nem CPF para fallback.",
                }
            status, msg = testar_login(self._session, dominio, login, senha)
            cat = _classificar(status, login_existe_na_base=(login in logins_base))
            return {
                "DC_LOGIN": login,
                "NM_USUARIO": row_dict.get("NM_USUARIO", ""),
                "NU_CPF": cpf,
                "SENHA_ORIGEM": origem_senha,
                "STATUS": cat,
                "HTTP_CODE": status,
                "MENSAGEM": msg,
            }

        rows = df_users.to_dict(orient="records")

        def runner():
            done = 0
            with ThreadPoolExecutor(max_workers=n_workers) as exe:
                futures = {exe.submit(task, r): r for r in rows}
                for fut in as_completed(futures):
                    if self._cancel_flag.is_set():
                        break
                    try:
                        res = fut.result()
                    except Exception as exc:
                        res = {"DC_LOGIN": "", "NM_USUARIO": "", "NU_CPF": "",
                               "STATUS": "erro_exec", "HTTP_CODE": -1, "MENSAGEM": str(exc)[:240]}
                    if res is None:
                        continue
                    self._resultados.append(res)
                    cat = res["STATUS"]
                    if cat in contadores:
                        contadores[cat] += 1
                    else:
                        contadores["outro"] += 1
                    done += 1
                    if done % 5 == 0 or done == total:
                        self.after(0, self._atualizar_progresso, done, total, dict(contadores))

            self.after(0, self._finalizar_testes, contadores, total)

        threading.Thread(target=runner, daemon=True).start()

    def _resetar_contadores(self):
        """Zera barra de progresso e contadores visuais (chamado antes de cada teste)."""
        self.progress.set(0)
        self.lbl_progresso.configure(text="0/0", text_color=COR_MUTED)
        zeros = {
            "sucesso": 0, "senha_incorreta": 0, "nao_existe": 0,
            "nao_autorizado": 0, "erro_rede": 0, "sem_credencial": 0, "outro": 0,
        }
        self._atualizar_contadores_label(zeros)
        self._resultados = []
        self._caminho_excel = ""
        self.btn_abrir_excel.configure(state="disabled")

    def _atualizar_contadores_label(self, contadores):
        partes = [
            f"OK: {contadores['sucesso']}",
            f"senha errada: {contadores['senha_incorreta']}",
            f"não existe: {contadores['nao_existe']}",
            f"não autorizado: {contadores['nao_autorizado']}",
            f"sem credencial: {contadores.get('sem_credencial', 0)}",
            f"erro rede: {contadores['erro_rede']}",
            f"outros: {contadores['outro']}",
        ]
        self.lbl_contadores.configure(text="   ·   ".join(partes))

    def _atualizar_progresso(self, done, total, contadores):
        self.progress.set(done / max(total, 1))
        self.lbl_progresso.configure(text=f"{done:,}/{total:,}", text_color=COR_INFO)
        self._atualizar_contadores_label(contadores)

    def _finalizar_testes(self, contadores, total):
        self._executando = False
        self.btn_iniciar.configure(state="normal")
        self.btn_cancelar.configure(state="disabled")

        if not self._resultados:
            self.lbl_progresso.configure(text="Sem resultados.", text_color=COR_WARN)
            return

        df_res = pd.DataFrame(self._resultados)
        df_falhas = df_res[df_res["STATUS"] != "sucesso"].copy()
        nome_base = self._plat_nome or "plataforma"
        caminho = ""
        try:
            caminho = _salvar_excel(df_falhas if not df_falhas.empty else df_res, nome_base)
            self._caminho_excel = caminho
            self.btn_abrir_excel.configure(state="normal")
        except Exception as e:
            messagebox.showerror("Erro ao salvar", f"Falha ao salvar Excel:\n{e}")

        ok = contadores["sucesso"]
        falhas = total - ok
        cor = COR_OK if falhas == 0 else COR_WARN
        msg_final = f"Concluído — {ok:,} OK, {falhas:,} falha(s) de {total:,}."
        if caminho:
            msg_final += f"\nFalhas salvas em:\n{caminho}"
        self.lbl_progresso.configure(
            text=f"Concluído. {falhas:,} falha(s) de {total:,}.", text_color=cor
        )
        messagebox.showinfo("Teste concluído", msg_final)

    def _on_cancelar(self):
        if not self._executando:
            return
        self._cancel_flag.set()
        self.lbl_progresso.configure(text="Cancelando…", text_color=COR_WARN)
        self.btn_cancelar.configure(state="disabled")

    def _abrir_excel(self):
        if self._caminho_excel and os.path.isfile(self._caminho_excel):
            os.startfile(self._caminho_excel)

    # ──────────────────────────────────────────────────────────────────
    # Cruzar profissional × usuario
    # ──────────────────────────────────────────────────────────────────
    def _on_cruzar(self):
        _, dominio = self._resolver_plataforma()
        cod_prog = self.combo_programa.get().strip()
        cod_sub = self.combo_subprograma.get().strip()
        if not dominio:
            messagebox.showerror("Erro", "Selecione uma plataforma.")
            return
        if not cod_prog.isdigit() or not cod_sub.isdigit():
            messagebox.showerror("Erro", "Selecione Programa e Subprograma válidos.")
            return

        perfis_sel = self._perfis_selecionados()
        cd_perfis = [p["cd_perfil"] for p in perfis_sel] if perfis_sel else None

        if not cd_perfis:
            ok = messagebox.askyesno(
                "Sem filtro de perfil",
                "Nenhum perfil selecionado na aba 'Testar logins'.\n\n"
                "Sem filtro o cruzamento pode baixar centenas de milhares de "
                "registros. Quer mesmo continuar SEM filtrar?",
            )
            if not ok:
                self._log_cruzar(
                    "▸ Cancelado. Vá em 'Testar logins', clique em 'Carregar perfis' "
                    "e marque os perfis que quer cruzar.\n"
                )
                return

        self.btn_cruzar.configure(state="disabled")
        self.btn_abrir_cruzar.configure(state="disabled")
        self._log_cruzar_clear()
        nomes = ", ".join(p["dc_perfil"] for p in perfis_sel) if perfis_sel else "TODOS"
        self._log_cruzar(
            f"▸ Cruzando E_{cod_sub}_PROFISSIONAL × E_{cod_prog}_usuario\n"
            f"  Perfis: {nomes}\n"
        )

        def log_func(msg):
            self.after(0, lambda: self._log_cruzar(msg + "\n"))

        def work():
            try:
                sem_user = cruzar_profissional_vs_usuario(
                    dominio, cod_sub, cod_prog, log_func, cd_perfis=cd_perfis,
                )
                if sem_user.empty:
                    self.after(0, lambda: self._log_cruzar("✓ Tudo certo: nenhum profissional sem login.\n"))
                    self.after(0, lambda: messagebox.showinfo(
                        "Cruzamento", "Nenhum profissional sem login na L185 — está tudo certo."
                    ))
                    return
                nome_base = f"{self._plat_nome or 'plataforma'} - profissional sem L185"
                caminho = _salvar_excel(sem_user, nome_base)
                self._caminho_excel_cruzar = caminho
                self.after(0, lambda: self._log_cruzar(f"✓ Excel salvo em:\n  {caminho}\n"))
                self.after(0, lambda: self.btn_abrir_cruzar.configure(state="normal"))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._log_cruzar(f"✗ Erro: {msg}\n"))
                self.after(0, lambda: messagebox.showerror("Erro", msg))
            finally:
                self.after(0, lambda: self.btn_cruzar.configure(state="normal"))

        threading.Thread(target=work, daemon=True).start()

    def _abrir_excel_cruzar(self):
        if self._caminho_excel_cruzar and os.path.isfile(self._caminho_excel_cruzar):
            os.startfile(self._caminho_excel_cruzar)

    # ──────────────────────────────────────────────────────────────────
    # Profissional duplicado
    # ──────────────────────────────────────────────────────────────────
    def _refresh_combo_perfil_dup(self):
        """Atualiza o combo de perfis da aba Duplicados a partir do que ja foi carregado."""
        if not self._perfis:
            self.combo_perfil_dup.configure(
                values=["(carregue perfis na aba 'Testar logins')"]
            )
            self.combo_perfil_dup.set("(carregue perfis na aba 'Testar logins')")
            return
        # Formato: "DC_PERFIL  (CD: 1141)"
        labels = [f"{p['dc_perfil']}  (CD: {p['cd_perfil']})" for p in self._perfis]
        self.combo_perfil_dup.configure(values=labels)
        # Preserva selecao atual se ainda valida
        atual = self.combo_perfil_dup.get()
        if atual not in labels:
            self.combo_perfil_dup.set(labels[0])

    def _perfil_dup_selecionado(self) -> dict | None:
        """Devolve o perfil escolhido no combo da aba Duplicados (ou None)."""
        atual = self.combo_perfil_dup.get().strip()
        if not atual or atual.startswith("("):
            return None
        # extrai CD do final: "...  (CD: 1141)"
        m = re.search(r"\(CD:\s*([^)]+)\)\s*$", atual)
        if not m:
            return None
        cd = m.group(1).strip()
        for p in self._perfis:
            if p["cd_perfil"] == cd:
                return p
        return None

    def _on_buscar_duplicados(self):
        _, dominio = self._resolver_plataforma()
        cod_sub = self.combo_subprograma.get().strip()
        if not dominio:
            messagebox.showerror("Erro", "Selecione uma plataforma.")
            return
        if not cod_sub.isdigit():
            messagebox.showerror("Erro", "Selecione um Subprograma válido.")
            return

        perfil = self._perfil_dup_selecionado()
        if perfil is None:
            messagebox.showerror(
                "Perfil obrigatório",
                "Escolha um perfil no seletor acima.\n\n"
                "Se a lista estiver vazia, vá em 'Testar logins', clique em "
                "'Carregar perfis' e volte aqui.",
            )
            return
        cd_perfis = [perfil["cd_perfil"]]

        self.btn_dup.configure(state="disabled")
        self.btn_abrir_dup.configure(state="disabled")
        self._log_dup_clear()
        self._log_dup(
            f"▸ Procurando duplicados em E_{cod_sub}_PROFISSIONAL\n"
            f"  Perfil: {perfil['dc_perfil']} (CD: {perfil['cd_perfil']})\n"
        )

        def log_func(msg):
            self.after(0, lambda: self._log_dup(msg + "\n"))

        def work():
            try:
                df_dup = buscar_duplicados_profissional(
                    dominio, cod_sub, log_func, cd_perfis=cd_perfis,
                )
                if df_dup.empty:
                    self.after(0, lambda: messagebox.showinfo(
                        "Duplicados", "Nenhum duplicado encontrado."
                    ))
                    return
                nome_base = f"{self._plat_nome or 'plataforma'} - profissional duplicados"
                caminho = _salvar_excel(df_dup, nome_base)
                self._caminho_excel_dup = caminho
                self.after(0, lambda: self._log_dup(f"✓ Excel salvo em:\n  {caminho}\n"))
                self.after(0, lambda: self.btn_abrir_dup.configure(state="normal"))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: self._log_dup(f"✗ Erro: {msg}\n"))
                self.after(0, lambda: messagebox.showerror("Erro", msg))
            finally:
                self.after(0, lambda: self.btn_dup.configure(state="normal"))

        threading.Thread(target=work, daemon=True).start()

    def _abrir_excel_dup(self):
        if self._caminho_excel_dup and os.path.isfile(self._caminho_excel_dup):
            os.startfile(self._caminho_excel_dup)

    def _log_dup(self, msg: str):
        self.log_dup.configure(state="normal")
        self.log_dup.insert("end", msg)
        self.log_dup.see("end")
        self.log_dup.configure(state="disabled")

    def _log_dup_clear(self):
        self.log_dup.configure(state="normal")
        self.log_dup.delete("1.0", "end")
        self.log_dup.configure(state="disabled")

    def _log_cruzar(self, msg: str):
        self.log_cruzar.configure(state="normal")
        self.log_cruzar.insert("end", msg)
        self.log_cruzar.see("end")
        self.log_cruzar.configure(state="disabled")

    def _log_cruzar_clear(self):
        self.log_cruzar.configure(state="normal")
        self.log_cruzar.delete("1.0", "end")
        self.log_cruzar.configure(state="disabled")

    # ──────────────────────────────────────────────────────────────────
    # Misc
    # ──────────────────────────────────────────────────────────────────
    def _set_busy(self, busy: bool, msg: str = ""):
        if msg:
            cor = COR_INFO if busy else COR_MUTED
            self.lbl_progresso.configure(text=msg, text_color=cor)
        if busy:
            self.progress.set(0)


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
