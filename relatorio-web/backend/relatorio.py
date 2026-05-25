import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
import requests

HEADERS = {
    "X-Parse-Application-Id": "portal",
    "X-Parse-Client-Key": "js3.4.2",
    "X-Parse-Master-Key": "(daKjG_?x_xvba9",
    "X-Parse-Installation-Id": "d35b5929-fcc4-45f4-8bed-44f219c2d533",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}

JOIN_MODE = "inner"  # recomendado: elimina agregados inexistentes

TIPO_SUFFIX = {
    "ESCOLA": "ESCOLA",
    "MUNICIPIO": "MUNICIPIO",
    "ESTADO": "ESTADO",
    "REGIONAL": "REGIONAL",
}

TIPO_TEMPLATE = {
    "ESCOLA": "esqueleto_relatorio_usuarios_escola.xlsx",
    "MUNICIPIO": "esqueleto_relatorio_usuarios_municipio.xlsx",
    "ESTADO": "esqueleto_relatorio_usuarios_estado.xlsx",
    "REGIONAL": "esqueleto_relatorio_usuarios_regional.xlsx",
}

TIPO_MERGE_KEY = {
    "ESCOLA": "CD_ESCOLA",
    "MUNICIPIO": "CD_MUNICIPIO",
    "ESTADO": "CD_ESTADO",
    "REGIONAL": "CD_REGIONAL",
}

TIPO_COLUNAS_SAIDA = {
    "ESCOLA": [
        "NM_USUARIO", "NU_CPF", "DC_LOGIN", "ED_EMAIL",
        "NM_ESTADO", "NM_REGIONAL", "NM_MUNICIPIO",
        "CD_ESCOLA", "NM_ESCOLA",
        "PERFIL",
    ],
    "MUNICIPIO": [
        "NM_USUARIO", "NU_CPF", "DC_LOGIN", "ED_EMAIL",
        "NM_ESTADO", "NM_REGIONAL",
        "CD_MUNICIPIO", "NM_MUNICIPIO",
        "PERFIL",
    ],
    "REGIONAL": [
        "NM_USUARIO", "NU_CPF", "DC_LOGIN", "ED_EMAIL",
        "NM_ESTADO",
        "CD_REGIONAL", "NM_REGIONAL",
        "PERFIL",
    ],
    "ESTADO": [
        "NM_USUARIO", "NU_CPF", "DC_LOGIN", "ED_EMAIL",
        "CD_ESTADO", "NM_ESTADO",
        "PERFIL",
    ],
}

TIPO_NOME_AGREGADO = {
    "ESCOLA": "NM_ESCOLA",
    "MUNICIPIO": "NM_MUNICIPIO",
    "REGIONAL": "NM_REGIONAL",
    "ESTADO": "NM_ESTADO",
}

TP_AGREGADO_PARA_TIPO = {
    "ESC": "ESCOLA",
    "MUN": "MUNICIPIO",
    "EST": "ESTADO",
    "REG": "REGIONAL",
    "ESCOLA": "ESCOLA",
    "MUNICIPIO": "MUNICIPIO",
    "ESTADO": "ESTADO",
    "REGIONAL": "REGIONAL",
}

TIPO_DATE_CELL = {
    "ESCOLA": "H1",
    "MUNICIPIO": "G1",
    "ESTADO": "E1",
    "REGIONAL": "F1",
}

# Algumas instalacoes do CAED retornam os campos do usuario com nomes/casing
# diferentes. Aqui mapeamos o nome canonico -> lista de aliases (case-insensitive).
COLUNAS_USUARIO_ALIASES = {
    "NM_USUARIO": ["NM_USUARIO", "NM_NOME", "NOME_USUARIO", "NM_PESSOA", "NOME"],
    "NU_CPF":     ["NU_CPF", "CPF", "NUMERO_CPF", "NR_CPF"],
    "DC_LOGIN":   ["DC_LOGIN", "LOGIN", "DC_USUARIO"],
    "ED_EMAIL":   ["ED_EMAIL", "EMAIL", "ED_MAIL", "DS_EMAIL", "DC_EMAIL"],
    "AR_PERFIL":  ["AR_PERFIL"],
}


# -------------------------
# Utilitários
# -------------------------
def resource_path(filename: str | Path) -> Path:
    p = Path(filename)
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / p.name
    # Dev: resolve relativo a ESTE arquivo (nao ao cwd de onde foi executado).
    return Path(__file__).resolve().parent / p.name


def _normalize_user_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """
    Renomeia colunas do DF de usuario para nomes canonicos (NM_USUARIO, ED_EMAIL, etc.)
    aceitando variantes/aliases (case-insensitive).

    Retorna (df_renomeado, lista_de_canonicos_ausentes).
    """
    if df.empty:
        return df, list(COLUNAS_USUARIO_ALIASES.keys())

    cols_by_lower = {c.lower(): c for c in df.columns}
    rename_map: dict[str, str] = {}
    ausentes: list[str] = []

    for canonical, aliases in COLUNAS_USUARIO_ALIASES.items():
        if canonical in df.columns:
            continue
        match = None
        for alias in aliases:
            actual = cols_by_lower.get(alias.lower())
            if actual is not None:
                match = actual
                break
        if match is not None:
            rename_map[match] = canonical
        else:
            ausentes.append(canonical)

    if rename_map:
        df = df.rename(columns=rename_map)
    return df, ausentes


def _log_debug_linha(texto: str) -> None:
    """Anexa uma linha de diagnostico em ~/Documents/relatorio_debug.txt."""
    try:
        log_path = Path.home() / "Documents" / "relatorio_debug.txt"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat(timespec='seconds')}] {texto}\n")
    except Exception:
        pass


def _gravar_log_debug(label: str, df: pd.DataFrame, ausentes: list[str]) -> None:
    """Salva em ~/Documents/relatorio_debug.txt o que veio da API.

    Util pra diagnosticar quando NM_USUARIO/ED_EMAIL/etc nao aparecem no relatorio.
    """
    try:
        log_path = Path.home() / "Documents" / "relatorio_debug.txt"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n=== {label} {datetime.now().isoformat(timespec='seconds')} ===\n")
            f.write(f"Total linhas:    {len(df)}\n")
            f.write(f"Colunas vindas:  {list(df.columns)}\n")
            if ausentes:
                f.write(f"AUSENTES (saira vazio): {ausentes}\n")
            if not df.empty:
                amostra = df.iloc[0].to_dict()
                amostra = {k: (str(v)[:120] if v is not None else None) for k, v in amostra.items()}
                f.write(f"Primeira linha: {amostra}\n")
    except Exception:
        pass


def montar_url_classes(dominio: str, collection: str) -> str:
    return f"https://{dominio}/portal/classes/{collection}"


def _request_parse_get_all(url: str, where: dict, batch_size: int = 1000, timeout: int = 60) -> list[dict]:
    all_results: list[dict] = []
    skip = 0
    total = 0
    while True:
        params = {"where": json.dumps(where, ensure_ascii=False), "limit": batch_size, "skip": skip}
        resp = requests.get(url, headers=HEADERS, params=params, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])
        if not results:
            break
        all_results.extend(results)
        total += len(results)
        skip += batch_size
        print(f"GET {url} | baixados={total}")
    return all_results


def obter_todos_dados_api(dominio: str, collection: str, where: dict | None = None, batch_size: int = 1000) -> pd.DataFrame:
    url = montar_url_classes(dominio, collection)
    if where is None:
        where = {"excluido": False}
    results = _request_parse_get_all(url, where=where, batch_size=batch_size)
    return pd.json_normalize(results)


def _norm_cd(v: Any) -> str:
    """
    Normaliza CD_* para string comparável:
    - None/NaN -> ""
    - float "123.0" -> "123"
    - trims
    """
    if v is None:
        return ""
    s = str(v).strip()
    if not s or s.lower() == "nan":
        return ""
    # remove .0 típico de float vindo do pandas
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    return s


def _ensure_norm_col(df: pd.DataFrame, col: str) -> pd.DataFrame:
    if col in df.columns:
        df[col] = df[col].apply(_norm_cd)
    return df


def _valor_nm_valido(v) -> bool:
    """
    Retorna False se o valor for vazio, nulo, 'nan' ou puramente numérico
    (ex.: '41' que é código de estado, não nome).
    """
    if v is None:
        return False
    s = str(v).strip()
    return bool(s) and s.lower() != "nan" and not s.isdigit()


def _fill_missing_from_lookup(rel: pd.DataFrame, lookup: pd.DataFrame, key: str, cols: list[str]) -> pd.DataFrame:
    """
    Faz lookup e preenche onde rel[col] está vazio OU é puramente numérico
    (evita que códigos como '41' fiquem no lugar do nome do estado).
    Evita NM_x/NM_y.
    """
    if key not in rel.columns or key not in lookup.columns:
        return rel

    lkp = lookup[[c for c in ([key] + cols) if c in lookup.columns]].drop_duplicates(subset=[key]).copy()
    rel = rel.copy()
    lkp = lkp.copy()

    rel = _ensure_norm_col(rel, key)
    lkp = _ensure_norm_col(lkp, key)

    rel = rel.merge(lkp, on=key, how="left", suffixes=("", "__lkp"))

    for c in cols:
        c_lkp = f"{c}__lkp"
        if c not in rel.columns:
            rel[c] = None
        if c_lkp in rel.columns:
            mascara_valida = rel[c].apply(_valor_nm_valido)
            rel[c] = rel[c].where(mascara_valida, rel[c_lkp])
            rel.drop(columns=[c_lkp], inplace=True)

    return rel


def _col_precisa_enriquecimento(rel: pd.DataFrame, col: str) -> bool:
    """
    Retorna True se a coluna estiver ausente ou se ALGUMA linha tiver
    valor inválido (nulo, vazio ou puramente numérico como '41').
    """
    if col not in rel.columns:
        return True
    return not rel[col].apply(_valor_nm_valido).all()


def _enriquecer_nm_hierarquia(dominio: str, cod_hierarquia_4: str, rel: pd.DataFrame, tipo: str) -> pd.DataFrame:
    tipo = tipo.upper()
    needed = [c for c in TIPO_COLUNAS_SAIDA[tipo] if c.startswith("NM_")]
    missing = [c for c in needed if _col_precisa_enriquecimento(rel, c)]
    if not missing:
        return rel

    # município costuma carregar tudo
    if ("NM_MUNICIPIO" in missing or "NM_REGIONAL" in missing or "NM_ESTADO" in missing) and "CD_MUNICIPIO" in rel.columns:
        df_mun = obter_todos_dados_api(dominio, f"E_{cod_hierarquia_4}_MUNICIPIO", where={"excluido": False})
        rel = _fill_missing_from_lookup(rel, df_mun, "CD_MUNICIPIO", ["NM_MUNICIPIO", "NM_REGIONAL", "NM_ESTADO"])

    missing = [c for c in needed if _col_precisa_enriquecimento(rel, c)]

    # regional
    if ("NM_REGIONAL" in missing or "NM_ESTADO" in missing) and "CD_REGIONAL" in rel.columns:
        df_reg = obter_todos_dados_api(dominio, f"E_{cod_hierarquia_4}_REGIONAL", where={"excluido": False})
        rel = _fill_missing_from_lookup(rel, df_reg, "CD_REGIONAL", ["NM_REGIONAL", "NM_ESTADO"])

    missing = [c for c in needed if _col_precisa_enriquecimento(rel, c)]

    # estado
    if ("NM_ESTADO" in missing) and "CD_ESTADO" in rel.columns:
        df_est = obter_todos_dados_api(dominio, f"E_{cod_hierarquia_4}_ESTADO", where={"excluido": False})
        rel = _fill_missing_from_lookup(rel, df_est, "CD_ESTADO", ["NM_ESTADO"])

    return rel


def _email_is_caed(v) -> bool:
    if v is None:
        return False
    s = str(v).strip()
    if not s or "@" not in s:
        return False
    domain = s.split("@", 1)[1].strip().lower()
    return "caed" in domain


def split_emails_caed(df: pd.DataFrame, email_col: str = "ED_EMAIL") -> tuple[pd.DataFrame, pd.DataFrame]:
    if email_col not in df.columns:
        return df.copy(), df.iloc[0:0].copy()
    mask = df[email_col].apply(_email_is_caed)
    return df[~mask].reset_index(drop=True), df[mask].reset_index(drop=True)


def _safe_sheet_name(name: str) -> str:
    """
    Excel: max 31 chars e não permite: : \ / ? * [ ]
    """
    name = (name or "").strip()
    name = re.sub(r"[:\\/?*\[\]]", "-", name)
    name = name[:31].strip() or "PERFIL"
    return name


def _escrever_aba_template(
    wb: openpyxl.Workbook,
    rel_df: pd.DataFrame,
    template_path: Path,
    sheet_name: str,
    tipo: str,
    start_row: int = 6,
):
    date_cell = TIPO_DATE_CELL.get(tipo.upper(), "F1")
    wb_tpl = openpyxl.load_workbook(template_path)
    sheet_main = "RELATÓRIO DE USUÁRIOS"
    if sheet_main not in wb_tpl.sheetnames:
        raise ValueError(f"Aba '{sheet_main}' não encontrada no template {template_path}.")
    ws_tpl = wb_tpl[sheet_main]

    ws = wb.create_sheet(title=sheet_name)

    from copy import copy as _copy
    for row in ws_tpl.iter_rows():
        for cell in row:
            new_cell = ws.cell(row=cell.row, column=cell.column, value=cell.value)
            if cell.has_style:
                new_cell.font = _copy(cell.font)
                new_cell.border = _copy(cell.border)
                new_cell.fill = _copy(cell.fill)
                new_cell.number_format = cell.number_format
                new_cell.protection = _copy(cell.protection)
                new_cell.alignment = _copy(cell.alignment)

    for col_letter, col_dim in ws_tpl.column_dimensions.items():
        ws.column_dimensions[col_letter].width = col_dim.width

    ws[date_cell] = datetime.now().date().strftime("%d/%m/%Y")

    for row in ws.iter_rows(min_row=start_row, max_row=ws.max_row, max_col=ws.max_column):
        for cell in row:
            cell.value = None

    for i, (_, row) in enumerate(rel_df.iterrows(), start=start_row):
        for j, value in enumerate(row, start=1):
            ws.cell(row=i, column=j, value=value)


# -------------------------
# Perfis disponíveis (para a GUI)
# -------------------------
def descobrir_codigos(dominio: str, timeout: int = 60) -> dict:
    """
    Consulta /portal/schemas e devolve os codigos disponiveis na plataforma:

      {
        "usuario": ["123", "249", ...],         # de className E_<cod>_usuario
        "hierarquia": {                          # de className E_<cod>_<nivel>
            "1212": ["ESCOLA", "MUNICIPIO", "ESTADO", "REGIONAL"],
            ...
        }
      }
    """
    dominio = dominio.replace("https://", "").replace("http://", "").strip().strip("/")
    url = f"https://{dominio}/portal/schemas"
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    re_usuario = re.compile(r"^E_(\d+)_usuario$", re.IGNORECASE)
    re_hier = re.compile(r"^E_(\d+)_(escola|municipio|estado|regional)$", re.IGNORECASE)

    usuarios: set[str] = set()
    hierarquia: dict[str, set] = {}

    for item in data.get("results", []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("className", ""))
        m = re_usuario.match(name)
        if m:
            usuarios.add(m.group(1))
            continue
        m = re_hier.match(name)
        if m:
            cod = m.group(1)
            hierarquia.setdefault(cod, set()).add(m.group(2).upper())

    return {
        "usuario": sorted(usuarios, key=lambda x: (len(x), x)),
        "hierarquia": {
            k: sorted(v)
            for k, v in sorted(hierarquia.items(), key=lambda kv: (len(kv[0]), kv[0]))
        },
    }


def buscar_perfis_disponiveis(dominio: str, cod_usuario_3: str) -> list[dict]:
    dominio = dominio.replace("https://", "").replace("http://", "").strip().strip("/")
    collection = f"E_{cod_usuario_3}_perfil"
    url = montar_url_classes(dominio, collection)
    results = _request_parse_get_all(url, where={"excluido": False})

    perfis = []
    seen = set()
    for r in results:
        cd = str(r.get("CD_REGISTRO_CAED", "")).strip()
        dc = str(r.get("DC_PERFIL", "")).strip()
        tp = str(r.get("TP_AGREGADO", "")).strip().upper()
        if cd and cd not in seen:
            seen.add(cd)
            perfis.append({"cd_perfil": cd, "dc_perfil": dc, "tp_agregado": tp})

    return sorted(perfis, key=lambda x: x["dc_perfil"])


# -------------------------
# Extração de agregados com DC_PERFIL
# -------------------------
def extrair_agregados_com_perfil(ar_perfil, cd_perfils: list[str]) -> list[dict] | None:
    if not isinstance(ar_perfil, list):
        return None

    cd_set = {str(p) for p in cd_perfils}
    encontrados: list[dict] = []

    for perfil in ar_perfil:
        if not isinstance(perfil, dict):
            continue
        if str(perfil.get("CD_PERFIL")) in cd_set:
            dc_perfil = str(perfil.get("DC_PERFIL") or "").strip()
            cds = perfil.get("CD_AGREGADOS")
            if isinstance(cds, list):
                for x in cds:
                    if x is not None and str(x).strip():
                        encontrados.append({"AGREGADO": _norm_cd(x), "DC_PERFIL": dc_perfil})
            elif cds is not None and str(cds).strip():
                encontrados.append({"AGREGADO": _norm_cd(cds), "DC_PERFIL": dc_perfil})

    return encontrados or None


def usuario_tem_algum_cd_perfil(ar_perfil, cd_perfils: list[str]) -> bool:
    if not isinstance(ar_perfil, list):
        return False
    cd_set = {str(p) for p in cd_perfils}
    for perfil in ar_perfil:
        if isinstance(perfil, dict) and str(perfil.get("CD_PERFIL")) in cd_set:
            return True
    return False


# -------------------------
# Aba por PERFIL
# -------------------------
def _processar_um_perfil(
    dominio: str,
    cod_usuario_3: str,
    cod_hierarquia_4: str,
    tipo: str,
    cd_perfil: str,
    dc_perfil: str,
    usuario_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Retorna (ok, removidos_caed) para UM perfil.
    PERFIL é preenchido com dc_perfil (o mesmo nome exibido na GUI).
    """
    tipo = tipo.upper()
    col_hier = f"E_{cod_hierarquia_4}_{TIPO_SUFFIX[tipo]}"
    hier = obter_todos_dados_api(dominio, col_hier, where={"excluido": False})

    base = usuario_df.copy()
    cols_usuario = ["NM_USUARIO", "NU_CPF", "DC_LOGIN", "ED_EMAIL", "AR_PERFIL"]
    cols_usuario = [c for c in cols_usuario if c in base.columns]
    base = base[cols_usuario].copy()

    base["_PERFIL_DATA"] = base["AR_PERFIL"].apply(lambda x: extrair_agregados_com_perfil(x, [cd_perfil]))
    base = base.explode("_PERFIL_DATA")
    base = base[base["_PERFIL_DATA"].notna()].copy()

    base["AGREGADO"] = base["_PERFIL_DATA"].apply(lambda x: x.get("AGREGADO") if isinstance(x, dict) else None)
    # PERFIL = nome do perfil selecionado (GUI)
    base["PERFIL"] = dc_perfil
    base.drop(columns=["_PERFIL_DATA"], inplace=True)

    cd_key = TIPO_MERGE_KEY[tipo]
    if cd_key not in hier.columns:
        raise ValueError(f"A collection '{col_hier}' não possui '{cd_key}' para merge.")

    base = _ensure_norm_col(base, "AGREGADO")
    hier = _ensure_norm_col(hier, cd_key)

    rel = pd.merge(
        base,
        hier,
        left_on="AGREGADO",
        right_on=cd_key,
        how=("inner" if JOIN_MODE == "inner" else "left"),
        suffixes=("", "_hier"),
    )

    rel = _enriquecer_nm_hierarquia(dominio, cod_hierarquia_4, rel, tipo)

    # garante que todas as colunas existem (se não vier, cria vazio)
    for col in TIPO_COLUNAS_SAIDA[tipo]:
        if col not in rel.columns:
            rel[col] = None

    rel_out = rel[TIPO_COLUNAS_SAIDA[tipo]].copy()

    # remove linha sem nome do agregado
    nome_agregado = TIPO_NOME_AGREGADO[tipo]
    if nome_agregado in rel_out.columns:
        rel_out = rel_out[
            rel_out[nome_agregado].notna()
            & (rel_out[nome_agregado].astype(str).str.strip() != "")
        ].reset_index(drop=True)

    return split_emails_caed(rel_out, email_col="ED_EMAIL")


def gerar_relatorio_por_perfil(
    dominio: str,
    programa: str,
    cod_usuario_3: str,
    cod_hierarquia_4: str,
    perfis_selecionados: list[dict],
) -> str:
    """
    Gera 1 arquivo Excel com:
      - 1 aba por perfil selecionado (nome da aba = DC_PERFIL)
      - cada aba usa o template do tipo correspondente ao TP_AGREGADO do perfil
      - coluna PERFIL preenchida com DC_PERFIL
      - aba final "REMOVIDOS (CAED)" consolidada
    """
    dominio = dominio.replace("https://", "").replace("http://", "").strip().strip("/")
    programa = (programa or "").strip()

    if not programa:
        raise ValueError("Programa é obrigatório.")
    if not dominio:
        raise ValueError("Domínio é obrigatório.")
    if not str(cod_usuario_3).isdigit():
        raise ValueError("Código USUÁRIO inválido (selecione um da lista).")
    if not str(cod_hierarquia_4).isdigit():
        raise ValueError("Código HIERARQUIA inválido (selecione um da lista).")
    if not perfis_selecionados:
        raise ValueError("Selecione pelo menos 1 perfil.")

    # busca todos usuários com qualquer perfil selecionado
    all_cd = [p["cd_perfil"] for p in perfis_selecionados]
    col_usuario = f"E_{cod_usuario_3}_usuario"

    # Algumas plataformas gravam AR_PERFIL.CD_PERFIL como numero, outras como
    # string. Mandamos as duas variantes no $in pra o filtro server-side casar
    # nos dois casos — sem precisar baixar a base inteira.
    cd_variants: list = []
    for cd in all_cd:
        cd_variants.append(str(cd))
        try:
            cd_variants.append(int(cd))
        except (ValueError, TypeError):
            pass
    where_filtrado = {"excluido": False, "AR_PERFIL.CD_PERFIL": {"$in": cd_variants}}

    usuario_df = obter_todos_dados_api(dominio, col_usuario, where=where_filtrado)
    usuario_df, ausentes = _normalize_user_columns(usuario_df)
    _gravar_log_debug(f"USUARIO ({col_usuario})", usuario_df, ausentes)

    if usuario_df.empty:
        raise ValueError(
            f"Nenhum usuário encontrado em '{col_usuario}'.\n"
            f"Verifique se o Código USUÁRIO e a plataforma estão corretos."
        )
    if "AR_PERFIL" not in usuario_df.columns:
        raise ValueError(
            f"Os usuários de '{col_usuario}' não têm a coluna AR_PERFIL "
            f"(nenhum perfil associado nessa base)."
        )

    usuario_df = usuario_df[
        usuario_df["AR_PERFIL"].apply(lambda x: usuario_tem_algum_cd_perfil(x, all_cd))
    ].reset_index(drop=True)

    if usuario_df.empty:
        nomes_perfis = ", ".join(
            p.get("dc_perfil") or p["cd_perfil"] for p in perfis_selecionados
        )
        raise ValueError(
            f"Nenhum usuário possui o(s) perfil(is) selecionado(s) em "
            f"'{col_usuario}':\n{nomes_perfis}"
        )

    data_atual = datetime.now().date().strftime("%Y-%m-%d")
    pasta_documents = Path.home() / "Documents"
    pasta_documents.mkdir(parents=True, exist_ok=True)
    output_name = str(pasta_documents / f"Relatorio de usuarios - {programa} - {data_atual}.xlsx")

    wb_out = openpyxl.Workbook()
    wb_out.remove(wb_out.active)

    todos_removidos: list[pd.DataFrame] = []
    used_sheetnames: set[str] = set()

    _log_debug_linha(
        f"PERFIS selecionados ({len(perfis_selecionados)}): "
        + ", ".join(f"{p.get('dc_perfil')}|cd={p.get('cd_perfil')}|tp={p.get('tp_agregado')}"
                    for p in perfis_selecionados)
    )

    for p in perfis_selecionados:
        cd = p["cd_perfil"]
        dc = p["dc_perfil"]
        tp = (p.get("tp_agregado") or "").strip().upper()
        tipo = TP_AGREGADO_PARA_TIPO.get(tp)

        if not tipo:
            _log_debug_linha(
                f"PULADO perfil '{dc}' (cd={cd}): TP_AGREGADO '{tp}' nao reconhecido. "
                f"Aceitos: {sorted(TP_AGREGADO_PARA_TIPO.keys())}"
            )
            continue

        print(f"\n--- Perfil: {dc} (CD {cd}) | Tipo: {tipo} ---")

        ok, rem = _processar_um_perfil(
            dominio=dominio,
            cod_usuario_3=cod_usuario_3,
            cod_hierarquia_4=cod_hierarquia_4,
            tipo=tipo,
            cd_perfil=cd,
            dc_perfil=dc,  # PERFIL preenchido com o nome da GUI
            usuario_df=usuario_df,
        )
        _log_debug_linha(
            f"perfil '{dc}' (cd={cd}, tipo={tipo}): "
            f"{len(ok)} linha(s) no relatorio, {len(rem)} removida(s) por email CAED"
        )

        tpl = resource_path(TIPO_TEMPLATE[tipo])
        if not tpl.exists():
            _log_debug_linha(f"PULADO perfil '{dc}': template nao encontrado em {tpl}")
            continue

        sheet = _safe_sheet_name(dc)
        # evita duplicado (excel não permite)
        if sheet in used_sheetnames:
            # adiciona sufixo incremental
            i = 2
            base = sheet[:28]
            while f"{base}-{i}" in used_sheetnames:
                i += 1
            sheet = f"{base}-{i}"
        used_sheetnames.add(sheet)

        _escrever_aba_template(wb_out, ok, tpl, sheet_name=sheet, tipo=tipo)

        if not rem.empty:
            # opcional: guardar também o nome do perfil no removidos (pra auditar)
            rem = rem.copy()
            rem["PERFIL"] = dc
            todos_removidos.append(rem)

    if not wb_out.sheetnames:
        raise ValueError("Nenhuma aba gerada. Verifique os perfis selecionados e TP_AGREGADO.")

    if todos_removidos:
        ws = wb_out.create_sheet("REMOVIDOS (CAED)")
        df_rem = pd.concat(todos_removidos, ignore_index=True)
        headers = list(df_rem.columns)
        for col_idx, h in enumerate(headers, start=1):
            ws.cell(row=1, column=col_idx, value=h)
        for row_idx, (_, r) in enumerate(df_rem.iterrows(), start=2):
            for col_idx, h in enumerate(headers, start=1):
                ws.cell(row=row_idx, column=col_idx, value=r.get(h))

    wb_out.save(output_name)
    return output_name


# Mantém compatibilidade com GUI manual antiga
def gerar_relatorio_multi_perfil(*args, **kwargs):
    return gerar_relatorio_por_perfil(*args, **kwargs)


def gerar_relatorio_por_codigos(*args, **kwargs):
    raise NotImplementedError("Use o fluxo por perfis (aba por perfil) ou mantenha sua função antiga separada.")