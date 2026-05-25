import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import re
import threading
from pathlib import Path

# ─── Imports pesados adiados para background thread ───────────────────────────
# pandas é importado sob demanda em tratar_planilha() para não travar o startup
_pd = None
_sqla = None

def _get_pd():
    global _pd
    if _pd is None:
        import pandas as pd
        _pd = pd
    return _pd


def _get_sqla():
    """Carrega SQLAlchemy sob demanda (pyodbc é resolvido pelo driver mssql+pyodbc)."""
    global _sqla
    if _sqla is None:
        from sqlalchemy import create_engine, VARCHAR
        _sqla = (create_engine, VARCHAR)
    return _sqla


# ─── Importação para banco de dados ───────────────────────────────────────────

def importar_para_banco(arquivo, servidor, banco, trusted, usuario, senha,
                        tabela, callback_log, callback_progresso=None,
                        modo='append'):
    def _prog(pct, etapa=""):
        if callback_progresso:
            callback_progresso(pct, etapa)

    pd = _get_pd()
    create_engine, VARCHAR = _get_sqla()

    _prog(8, "Conectando ao banco…")
    callback_log(f"▸ Servidor: {servidor}  ·  Banco: {banco}")

    if trusted:
        cs = (f'mssql+pyodbc://{servidor}/{banco}'
              f'?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes')
    else:
        cs = (f'mssql+pyodbc://{usuario}:{senha}@{servidor}/{banco}'
              f'?driver=ODBC+Driver+17+for+SQL+Server')

    engine = create_engine(cs, fast_executemany=True)

    _prog(25, "Lendo arquivo…")
    callback_log(f"▸ Lendo: {os.path.basename(arquivo)}")
    ext = os.path.splitext(arquivo)[1].lower()
    if ext == '.csv':
        df = pd.read_csv(arquivo, header=0, dtype=str,
                         encoding='utf-8-sig', sep='|')
    else:
        df = pd.read_excel(arquivo, header=0, dtype=str)

    callback_log(f"✓ {len(df):,} linhas · {len(df.columns)} colunas")

    _prog(45, "Calculando tipos das colunas…")
    tamanhos = df.map(lambda x: len(str(x)) if x is not None else 0).max()
    tipos = {col: VARCHAR(max(int(t), 1)) for col, t in tamanhos.items()}

    modo_label = "replace (sobrescrever)" if modo == 'replace' else "append"
    _prog(60, f"Importando {len(df):,} linhas para [{tabela}]…")
    callback_log(f"▸ Inserindo em [{tabela}] ({modo_label})…")
    df.to_sql(tabela, engine, index=False, if_exists=modo, dtype=tipos)

    _prog(100, "Importado com sucesso!")
    callback_log(f"✓ {len(df):,} linhas importadas para [{tabela}]")
    return len(df)


# ─── Detecção de cabeçalho ────────────────────────────────────────────────────

# Compilados uma vez no nível de módulo (evita recompilar a cada chamada)
_RE_TECNICO  = re.compile(r'^[A-Za-z][A-Za-z0-9_]{1,}$')
_IGNORADOS   = frozenset(('', 'nan', 'none'))


def detectar_linha_cabecalho(df, max_linhas=10):
    """
    Olha as primeiras `max_linhas` do DataFrame e retorna o indice daquela que
    tem a MAIOR quantidade de valores distintos (nao-vazios).

    Heuristica: o cabecalho costuma ter todas as colunas com nomes diferentes,
    enquanto linhas de dados/preambulo tendem a repetir valores ou ter vazios.
    """
    n = min(max_linhas, len(df))
    if n == 0:
        return 0

    melhor_idx = 0
    melhor_distintos = -1
    for i in range(n):
        row = df.iloc[i]
        vals = [str(v).strip() for v in row if str(v).strip().lower() not in _IGNORADOS]
        distintos = len(set(vals))
        if distintos > melhor_distintos:
            melhor_distintos = distintos
            melhor_idx = i
    return melhor_idx


# ─── Lógica de limpeza ────────────────────────────────────────────────────────

# Pré-compila a regex de controle uma vez
_RE_CONTROLE  = re.compile(r'[\n\r\x00\x0b\x0c\x0d]')
_TABELA_SUBST = str.maketrans({'|': '', "'": '', '"': '', '-': ' '})
_RE_NAO_DIGITO = re.compile(r'\D')
_RE_ESPACOS   = re.compile(r' {2,}')


def limpar_valor(val):
    pd = _get_pd()
    if pd.isna(val):
        return ""
    s = str(val)
    s = _RE_CONTROLE.sub('', s)
    s = s.translate(_TABELA_SUBST)
    s = _RE_ESPACOS.sub(' ', s)
    return s.strip()


def limpar_cpf(val):
    """Remove formatação do CPF e normaliza para 11 dígitos com zero-padding."""
    if not val:
        return ""
    digits = _RE_NAO_DIGITO.sub('', str(val))
    if not digits:
        return ""
    return digits.zfill(11)


def _excel_column_letter(idx: int) -> str:
    letters = ""
    n = idx
    while True:
        letters = chr(ord('A') + n % 26) + letters
        n = n // 26 - 1
        if n < 0:
            break;
    return letters

def _avisar_ponto_e_virgula(df, callback_log, cabecalho, max_avisos=15):
    """
    Nao remove ';' do conteudo, apenas avisa quais CELULAS contem o caractere.
    Mostra referencia Excel-style (G10) usando posicao ORIGINAL no arquivo.

    Requer que df.index ainda corresponda ao indice em df_raw (sem reset_index),
    e que `cabecalho` seja a lista completa de colunas do cabecalho detectado.
    """
    contem = df.apply(
        lambda col: col.astype(str).str.contains(';', regex=False, na=False)
    )
    if not contem.any(axis=None):
        return

    ocorrencias = []
    for idx in contem.index[contem.any(axis=1)]:
        for col in df.columns:
            val = str(df.at[idx, col])
            if ';' in val:
                ocorrencias.append((idx, col, val))

    total_celulas = len(ocorrencias)
    total_linhas = int(contem.any(axis=1).sum())

    # Mapeia cada coluna para sua letra Excel a partir da posicao no cabecalho.
    col_to_letter = {}
    for col in df.columns:
        try:
            pos = cabecalho.index(col)
            col_to_letter[col] = _excel_column_letter(pos)
        except ValueError:
            col_to_letter[col] = "?"

    callback_log(
        f"⚠ {total_celulas} celula(s) com ';' em {total_linhas} linha(s) "
        f"— mantidas, mas verifique:"
    )
    for (idx, col, val) in ocorrencias[:max_avisos]:
        preview = val if len(val) <= 80 else val[:77] + "..."
        excel_row = int(idx) + 1  # idx eh o indice em df_raw; +1 pra 1-based
        excel_col = col_to_letter.get(col, "?")
        callback_log(f"  ⚠ {excel_col}{excel_row} ({col}) = \"{preview}\"")
    if total_celulas > max_avisos:
        callback_log(f"  ⚠ ... e mais {total_celulas - max_avisos} celula(s)")


def _aplicar_tratamento_cpf(df, callback_log):
    """Detecta colunas de CPF e normaliza para 11 dígitos sem formatação."""
    variantes_cpf = ["cpf", "nr_cpf", "nu_cpf", "num_cpf", "numero_cpf"]
    col = _resolver_coluna(df.columns.tolist(), variantes_cpf)
    if col is None:
        return
    df[col] = df[col].apply(limpar_cpf)
    callback_log(f"✓ CPF [{col}]: formatação removida, normalizado para 11 dígitos")


# ─── Tratamento da data de nascimento ────────────────────────────────────────

_NASCIMENTO_VARIANTES = [
    "dt_nascimento", "data_nascimento", "data_de_nascimento",
    "dt_nasc", "data_nasc", "dtnasc", "nascimento",
]


def _detectar_coluna_nascimento(df):
    return _resolver_coluna(df.columns.tolist(), _NASCIMENTO_VARIANTES)


def _normalizar_nascimento(val):
    """
    Converte qualquer formato de data para DD/MM/AAAA, sem deixar o Excel/limpeza
    transformar em '1990-05-28'. Se nao conseguir entender, mantem o valor original.
    """
    pd = _get_pd()
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "nat"):
        return ""

    # Numero serial do Excel (ex: '32831') -> data
    if s.isdigit() and len(s) <= 6:
        try:
            d = pd.to_datetime(int(s), unit="D", origin="1899-12-30")
            return d.strftime("%d/%m/%Y")
        except Exception:
            pass

    # Remove parte de hora se vier "1990-05-28 00:00:00"
    s_data = s.split(" ")[0]
    # dayfirst=True trata "28/05/1990"; ISO "1990-05-28" eh detectado de qualquer jeito
    for dayfirst in (True, False):
        try:
            d = pd.to_datetime(s_data, dayfirst=dayfirst, errors="raise")
            return d.strftime("%d/%m/%Y")
        except Exception:
            continue

    return s  # nao entendeu: nao mexe


def _aplicar_tratamento_nascimento(df, callback_log):
    """Normaliza a coluna de nascimento para DD/MM/AAAA. Retorna o nome da coluna (ou None)."""
    col = _detectar_coluna_nascimento(df)
    if col is None:
        return None
    df[col] = df[col].apply(_normalizar_nascimento)
    callback_log(
        f"✓ Nascimento [{col}]: normalizado para DD/MM/AAAA "
        f"(protegido da limpeza de caracteres)"
    )
    return col


# ─── Mapeamento de colunas por intenção ──────────────────────────────────────

GRUPOS_COLUNAS = {
    "CPF":              ["cpf", "nr_cpf", "nu_cpf", "num_cpf", "numero_cpf"],
    "Estado":           ["nm_uf",   "uf",   "estado",  "sg_uf"],
    "Regional (cód.)":  ["cd_regional", "co_regional", "cod_regional"],
    "Regional (nome)":  ["nm_regional", "no_regional", "nome_regional"],
    "Município (cód.)": ["cd_municipio", "co_municipio", "cod_municipio", "codigo_municipio"],
    "Município (nome)": ["nm_municipio", "no_municipio", "nome_municipio"],
    "Escola (cód.)":    ["cd_escola", "co_escola", "cod_escola", "codigo_escola"],
    "Escola (nome)":    ["nm_escola", "no_escola", "nome_escola"],
    "Turma (cód.)":     ["cd_turma",  "co_turma",  "cod_turma",  "codigo_turma"],
    "Turma (nome)":     ["nm_turma",  "no_turma",  "nome_turma"],
    "Estudante (nome)": ["nm_estudante", "no_estudante", "nome_estudante", "nm_aluno",
                         "no_aluno", "nome_aluno", "nm_discente", "no_discente"],
    "Profissional (nome)": ["nm_profissional", "no_profissional", "nome_profissional"],
}


def _resolver_coluna(colunas_df, variantes):
    """Retorna o primeiro nome de coluna do df que contenha alguma variante (case-insensitive)."""
    colunas_lower = {c.lower(): c for c in colunas_df}
    for variante in variantes:
        for col_lower, col_orig in colunas_lower.items():
            if variante in col_lower:
                return col_orig
    return None


def validar_integridade(df, callback_log):
    """
    Para cada grupo de colunas esperado, verifica se a coluna existe no df
    e se há valores vazios. Retorna um dict com os problemas encontrados.
    """
    callback_log("\u25b8 Verificando integridade dos dados...")

    colunas_df = df.columns.tolist()
    problemas = {}

    for grupo, variantes in GRUPOS_COLUNAS.items():
        col = _resolver_coluna(colunas_df, variantes)

        if col is None:
            continue

        total = len(df)
        vazios = (df[col].str.strip() == "").sum()

        if vazios > 0:
            problemas[grupo] = {"coluna": col, "vazios": int(vazios), "total": total}

    if not problemas:
        callback_log("\u2713 Integridade OK \u2014 nenhum campo com valor vazio.")
    else:
        callback_log(f"\u26a0 Encontrados {len(problemas)} grupo(s) com valores vazios:")
        for grupo, info in problemas.items():
            pct = info["vazios"] / info["total"] * 100 if info["total"] else 0
            callback_log(
                f"  \u2717 {grupo} [{info['coluna']}]: "
                f"{info['vazios']} de {info['total']} vazios ({pct:.1f}%)"
            )

    return problemas



def _ler_excel_sem_converter_datas(caminho, pd):
    """Le Excel via openpyxl celula a celula, formatando datas como dd/mm/yyyy
    antes que o pandas as converta automaticamente."""
    from openpyxl import load_workbook
    wb = load_workbook(caminho, data_only=True)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(values_only=True):
        linha = []
        for cell in row:
            if hasattr(cell, 'strftime'):  # datetime ou date
                linha.append(cell.strftime('%d/%m/%Y'))
            elif cell is None:
                linha.append('')
            else:
                linha.append(str(cell))
        rows.append(linha)
    return pd.DataFrame(rows)

def tratar_planilha(caminho_entrada, caminho_saida, callback_log,
                    callback_progresso=None, renames=None):
    def _prog(pct, etapa=""):
        if callback_progresso:
            callback_progresso(pct, etapa)

    pd = _get_pd()
    ext = os.path.splitext(caminho_entrada)[1].lower()

    _prog(5, "Lendo arquivo…")
    callback_log(f"▸ Lendo arquivo: {os.path.basename(caminho_entrada)}")

    if ext in ('.xlsx', '.xls', '.xlsm'):
        df_raw = _ler_excel_sem_converter_datas(caminho_entrada, pd)
    elif ext == '.csv':
        df_raw = pd.read_csv(caminho_entrada, header=None, dtype=str, encoding='utf-8-sig')
    else:
        raise ValueError(f"Formato não suportado: {ext}")

    _prog(20, f"Arquivo lido — {len(df_raw):,} linhas brutas")
    callback_log(f"✓ Arquivo lido: {len(df_raw)} linhas brutas, {len(df_raw.columns)} colunas")

    # ── Detecta cabeçalho automaticamente ──
    _prog(30, "Detectando cabeçalho…")
    idx_cabecalho = detectar_linha_cabecalho(df_raw)
    linhas_descartadas = idx_cabecalho

    callback_log(f"▸ Cabeçalho detectado na linha {idx_cabecalho} "
                 f"({linhas_descartadas} linha(s) de preâmbulo descartadas)")

    cabecalho = [str(v).strip() for v in df_raw.iloc[idx_cabecalho]]

    # ── Aplica renomeações definidas pelo usuário (antes do filtro técnico) ──
    if renames:
        n_aplicadas = sum(1 for c in cabecalho if c in renames)
        if n_aplicadas > 0:
            callback_log(f"✓ {n_aplicadas} coluna(s) renomeada(s) pelo usuário")
            cabecalho = [renames.get(c, c) for c in cabecalho]

    df = df_raw.iloc[idx_cabecalho + 1:].copy()
    df.columns = cabecalho
    # NAO chamamos reset_index aqui: queremos preservar o indice original do
    # df_raw para que mensagens de aviso possam referenciar celulas no formato
    # Excel-style (ex: G10). O numero da linha no arquivo = df.index + 1.

    # ── Remove colunas sem nome técnico válido ──
    _prog(40, "Filtrando colunas…")
    colunas_validas = [c for c in cabecalho
                       if _RE_TECNICO.match(c) and c.lower() not in ('nan', 'none')]
    cols_removidas = len(cabecalho) - len(colunas_validas)
    if cols_removidas > 0:
        callback_log(f"✓ Colunas de preâmbulo/legenda removidas: {cols_removidas}")
    df = df[colunas_validas]

    nomes_colunas = colunas_validas
    callback_log(f"✓ Colunas: {nomes_colunas}")

    # Remove linhas completamente vazias (mantemos o indice original).
    linhas_antes = len(df)
    df = df.dropna(how='all')

    # ── Aplica limpeza de caracteres (vectorizado) ──
    # A coluna de nascimento NAO passa pela limpeza (o '-' viraria espaco e
    # estragaria a data). Ela tem tratamento proprio logo abaixo.
    _prog(55, f"Limpando caracteres — {len(df):,} linhas…")
    callback_log("▸ Aplicando limpeza de caracteres especiais...")
    col_nasc = _detectar_coluna_nascimento(df)
    cols_limpar = [c for c in df.columns if c != col_nasc]
    df[cols_limpar] = df[cols_limpar].map(limpar_valor)

    # ── Tratamento específico de nascimento (DD/MM/AAAA, sem virar ISO) ──
    _aplicar_tratamento_nascimento(df, callback_log)

    # ── Aviso: ponto-e-virgula (nao removemos, mas sinalizamos) ──
    _avisar_ponto_e_virgula(df, callback_log, cabecalho)

    # ── Tratamento específico de CPF ──
    _prog(72, "Normalizando CPF…")
    _aplicar_tratamento_cpf(df, callback_log)

    # Remove linhas que ficaram totalmente vazias após limpeza
    _prog(82, "Removendo linhas vazias…")
    df = df[~(df == '').all(axis=1)].reset_index(drop=True)

    linhas_removidas = linhas_antes - len(df)
    if linhas_removidas > 0:
        callback_log(f"✓ Linhas vazias removidas: {linhas_removidas}")

    callback_log(f"✓ Linhas de dados resultantes: {len(df)}")

    _prog(88, "Salvando XLSX…")
    callback_log(f"▸ Salvando: {os.path.basename(caminho_saida)}")
    df.to_excel(caminho_saida, index=False)
    callback_log("✓ XLSX salvo")

    # ── Também salva CSV com delimitador "|" (para import no banco) ──
    _prog(93, "Salvando CSV (delim |)…")
    caminho_csv = os.path.splitext(caminho_saida)[0] + ".csv"
    df.to_csv(caminho_csv, sep='|', index=False, encoding='utf-8-sig')
    callback_log(f"✓ CSV salvo (sep=|): {os.path.basename(caminho_csv)}")

    # ── Validação de integridade ──
    _prog(96, "Validando integridade dos dados…")
    callback_log("─" * 40)
    problemas = validar_integridade(df, callback_log)

    _prog(100, "Concluído!")
    return len(df), len(df.columns), problemas


# ─── Interface Gráfica ────────────────────────────────────────────────────────

class App(tk.Tk):
    # ── Temas ──────────────────────────────────────────────────────────
    # Paletas estritamente monocromáticas (B&W) + cores semânticas.
    # Accent é inverso do BG (branco no dark, preto no light) — minimal style.
    THEMES = {
        "dark": {
            "BG":          "#0a0a0a",
            "SURFACE":     "#141414",
            "SURFACE_2":   "#1d1d1d",
            "INPUT":       "#181818",
            "BORDER":      "#2a2a2a",
            "BORDER_DIM":  "#1f1f1f",
            "TEXT":        "#fafafa",
            "TEXT_2":      "#b8b8b8",
            "MUTED":       "#707070",
            "DIM":         "#505050",
            "SUBTLE":      "#383838",
            "ACCENT":      "#fafafa",
            "ACCENT_2":    "#d4d4d4",
            "ACCENT_FG":   "#0a0a0a",
            "SUCCESS":     "#4ade80",
            "SUCCESS_DIM": "#14532d",
            "ERROR":       "#f87171",
            "ERROR_DIM":   "#7f1d1d",
            "WARNING":     "#fbbf24",
        },
        "light": {
            "BG":          "#fafafa",
            "SURFACE":     "#ffffff",
            "SURFACE_2":   "#f0f0f0",
            "INPUT":       "#f5f5f5",
            "BORDER":      "#e0e0e0",
            "BORDER_DIM":  "#ebebeb",
            "TEXT":        "#0a0a0a",
            "TEXT_2":      "#404040",
            "MUTED":       "#707070",
            "DIM":         "#909090",
            "SUBTLE":      "#c4c4c4",
            "ACCENT":      "#0a0a0a",
            "ACCENT_2":    "#2d2d2d",
            "ACCENT_FG":   "#fafafa",
            "SUCCESS":     "#16a34a",
            "SUCCESS_DIM": "#bbf7d0",
            "ERROR":       "#dc2626",
            "ERROR_DIM":   "#fecaca",
            "WARNING":     "#b45309",
        },
    }

    def __init__(self):
        super().__init__()
        self.title("Limpador de Planilhas")
        self.resizable(True, True)
        self.minsize(560, 520)

        self._theme = "dark"
        self._apply_theme_attrs()
        self.configure(bg=self.C_BG)

        w, h = 640, 620
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

        docs = str(Path.home() / "Documents")
        if not os.path.isdir(docs):
            docs = str(Path.home())

        self.arquivo_entrada  = tk.StringVar()
        self.pasta_saida      = tk.StringVar(value=docs)
        self.nome_saida       = tk.StringVar()
        self._ultimo_saida    = ""
        self._colunas_originais = []
        self._renames = {}

        self._build_ui()

        # Pré-aquece pandas em background logo após a janela abrir,
        # para que já esteja pronto quando o usuário clicar em Processar
        threading.Thread(target=_get_pd, daemon=True).start()

    def _apply_theme_attrs(self):
        """Popula self.C_* a partir do tema atual (lido pelas funções de UI)."""
        for k, v in self.THEMES[self._theme].items():
            setattr(self, f"C_{k}", v)

    def _toggle_theme(self):
        """Alterna entre dark/light, preservando log + estado da UI."""
        # Captura estado atual antes do rebuild
        log_atual = self.log_text.get("1.0", "end-1c") if hasattr(self, "log_text") else ""
        prog_val   = self.progress["value"] if hasattr(self, "progress") else 0
        prog_pct   = self.lbl_pct.cget("text") if hasattr(self, "lbl_pct") else ""
        prog_etapa = self.lbl_etapa.cget("text") if hasattr(self, "lbl_etapa") else ""
        prog_estilo = str(self.progress.cget("style")) if hasattr(self, "progress") else "Prog.Horizontal.TProgressbar"
        file_path  = self.arquivo_entrada.get()
        acoes_visiveis = (hasattr(self, "frame_acoes")
                          and self._ultimo_saida
                          and self.frame_acoes.winfo_ismapped())

        # Troca paleta
        self._theme = "light" if self._theme == "dark" else "dark"
        self._apply_theme_attrs()

        # Destrói e reconstrói tudo
        for child in self.winfo_children():
            child.destroy()
        self.configure(bg=self.C_BG)
        self._build_ui()

        # Restaura estado
        if log_atual.strip():
            self.log_text.config(state="normal")
            self.log_text.insert("1.0", log_atual + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")

        if prog_val:
            self.progress.config(value=prog_val, style=prog_estilo)
            if prog_pct:
                cor_pct = (self.C_SUCCESS if "100" in prog_pct
                           else self.C_ERROR if "Err" in prog_estilo
                           else self.C_TEXT)
                self.lbl_pct.config(text=prog_pct, fg=cor_pct)
            if prog_etapa:
                cor_etapa = (self.C_SUCCESS if prog_etapa.startswith("✓")
                             else self.C_ERROR if prog_etapa.startswith("✗")
                             else self.C_TEXT_2)
                self.lbl_etapa.config(text=prog_etapa, fg=cor_etapa)

        if file_path and os.path.isfile(file_path):
            nome = os.path.basename(file_path)
            self.lbl_nome_arquivo.config(text=f"✓  {nome}", fg=self.C_SUCCESS,
                                         font=("Segoe UI", 9, "bold"))
            self.lbl_path_arquivo.config(text=file_path, fg=self.C_DIM)
            self._atualizar_preview_saida()

            # Restaura status de colunas/renomes (instance attrs já preservados)
            if self._colunas_originais:
                self.frame_acoes_arquivo.pack(fill="x", pady=(8, 0))
                self._atualizar_status_colunas()

        if acoes_visiveis:
            self.frame_acoes.pack(fill="x", padx=22, pady=(0, 12), before=self.frame_log)

    def _build_ui(self):
        PAD = 22
        BG, SURF, INPUT, BORDER = self.C_BG, self.C_SURFACE, self.C_INPUT, self.C_BORDER
        TEXT, MUTED, DIM, SUBTLE = self.C_TEXT, self.C_MUTED, self.C_DIM, self.C_SUBTLE
        ACCENT, ACCENT_FG = self.C_ACCENT, self.C_ACCENT_FG

        # ── Cabeçalho ───────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=PAD, pady=(24, 18))

        title_row = tk.Frame(hdr, bg=BG)
        title_row.pack(fill="x")

        # Toggle de tema (canto direito) — ícone do MODO PRA QUAL VAI mudar
        toggle_icon = "☀" if self._theme == "dark" else "☾"
        tk.Button(title_row, text=toggle_icon, command=self._toggle_theme,
                  bg=BG, fg=MUTED,
                  activebackground=self.C_SURFACE, activeforeground=TEXT,
                  font=("Segoe UI Symbol", 13),
                  relief="flat", cursor="hand2", bd=0,
                  padx=8, pady=0).pack(side="right")

        # "Selo" decorativo ao lado do título
        tk.Label(title_row, text="◆", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 14)).pack(side="left", padx=(0, 8))
        tk.Label(title_row, text="Limpador de Planilhas",
                 bg=BG, fg=TEXT, font=("Segoe UI", 14, "bold")).pack(side="left")

        tk.Label(hdr, text="Cabeçalho automático  ·  Caracteres especiais  ·  CPF",
                 bg=BG, fg=DIM, font=("Segoe UI", 8), anchor="w").pack(anchor="w", pady=(4, 0))

        # ── Card Entrada ─────────────────────────────────────────────────
        c_in = tk.Frame(self, bg=SURF, highlightbackground=BORDER, highlightthickness=1)
        c_in.pack(fill="x", padx=PAD, pady=(0, 10))
        p_in = tk.Frame(c_in, bg=SURF)
        p_in.pack(fill="x", padx=18, pady=14)

        row_in_top = tk.Frame(p_in, bg=SURF)
        row_in_top.pack(fill="x")

        tk.Label(row_in_top, text="ENTRADA", bg=SURF, fg=MUTED,
                 font=("Segoe UI", 7, "bold")).pack(side="left", anchor="w")

        self.btn_selecionar = tk.Button(row_in_top, text="Selecionar arquivo",
                  command=self._selecionar_entrada,
                  bg=ACCENT, fg=ACCENT_FG, font=("Segoe UI", 8, "bold"),
                  activebackground=self.C_ACCENT_2, activeforeground=ACCENT_FG,
                  relief="flat", cursor="hand2", padx=14, pady=6, bd=0)
        self.btn_selecionar.pack(side="right")

        self.frame_arquivo = tk.Frame(p_in, bg=SURF)
        self.frame_arquivo.pack(fill="x", pady=(12, 0))

        self.lbl_nome_arquivo = tk.Label(self.frame_arquivo,
                                         text="Nenhum arquivo selecionado",
                                         bg=SURF, fg=DIM,
                                         font=("Segoe UI", 9), anchor="w")
        self.lbl_nome_arquivo.pack(anchor="w")

        self.lbl_path_arquivo = tk.Label(self.frame_arquivo, text="xlsx · xls · xlsm · csv",
                                         bg=SURF, fg=SUBTLE,
                                         font=("Segoe UI", 7), anchor="w",
                                         wraplength=560, justify="left")
        self.lbl_path_arquivo.pack(anchor="w", pady=(2, 0))

        # Linha de ações: status de colunas + botão "Verificar colunas"
        # Visível apenas quando um arquivo foi selecionado e as colunas já foram lidas.
        self.frame_acoes_arquivo = tk.Frame(self.frame_arquivo, bg=SURF)

        self.lbl_btn_status = tk.Label(self.frame_acoes_arquivo,
                                        text="", bg=SURF, fg=DIM,
                                        font=("Segoe UI", 8), anchor="w")
        self.lbl_btn_status.pack(side="left")

        self.btn_verificar = tk.Button(self.frame_acoes_arquivo,
                                        text="Verificar colunas",
                                        command=self._abrir_verificar_colunas,
                                        bg=self.C_SURFACE_2, fg=TEXT,
                                        activebackground=BORDER, activeforeground=TEXT,
                                        font=("Segoe UI", 8),
                                        relief="flat", cursor="hand2",
                                        padx=12, pady=4, bd=0,
                                        highlightbackground=BORDER, highlightthickness=1)

        # ── Card Saída ───────────────────────────────────────────────────
        c_out = tk.Frame(self, bg=SURF, highlightbackground=BORDER, highlightthickness=1)
        c_out.pack(fill="x", padx=PAD, pady=(0, 18))
        p_out = tk.Frame(c_out, bg=SURF)
        p_out.pack(fill="x", padx=18, pady=14)

        tk.Label(p_out, text="SAÍDA", bg=SURF, fg=MUTED,
                 font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(0, 10))

        row_out = tk.Frame(p_out, bg=SURF)
        row_out.pack(fill="x")

        self.entry_pasta = tk.Entry(row_out, textvariable=self.pasta_saida,
                                    bg=INPUT, fg=self.C_TEXT_2, insertbackground=TEXT,
                                    relief="flat", font=("Segoe UI", 9),
                                    state="readonly", disabledforeground=DIM,
                                    readonlybackground=INPUT,
                                    highlightthickness=1, highlightbackground=BORDER,
                                    highlightcolor=ACCENT)
        self.entry_pasta.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))

        tk.Button(row_out, text="Pasta",
                  command=self._selecionar_pasta_saida,
                  bg=self.C_SURFACE_2, fg=self.C_TEXT_2, font=("Segoe UI", 9),
                  activebackground=BORDER, activeforeground=TEXT,
                  relief="flat", cursor="hand2", padx=14, pady=6, bd=0).pack(side="right")

        self.lbl_saida_preview = tk.Label(p_out, text="",
                                           bg=SURF, fg=SUBTLE,
                                           font=("Segoe UI", 7), anchor="w")
        self.lbl_saida_preview.pack(anchor="w", pady=(8, 0))

        # ── Botão processar ──────────────────────────────────────────────
        self.btn_processar = tk.Button(self, text="Processar planilha",
                                       command=self._iniciar_processamento,
                                       bg=ACCENT, fg=ACCENT_FG,
                                       activebackground=self.C_ACCENT_2,
                                       activeforeground=ACCENT_FG,
                                       font=("Segoe UI", 10, "bold"),
                                       relief="flat", cursor="hand2", pady=12, bd=0)
        self.btn_processar.pack(fill="x", padx=PAD, pady=(0, 14))

        # ── Progresso ────────────────────────────────────────────────────
        frame_prog = tk.Frame(self, bg=BG)
        frame_prog.pack(fill="x", padx=PAD, pady=(0, 6))

        self.lbl_etapa = tk.Label(frame_prog, text="", bg=BG, fg=DIM,
                                   font=("Segoe UI", 8), anchor="w")
        self.lbl_etapa.pack(side="left", fill="x", expand=True)

        self.lbl_pct = tk.Label(frame_prog, text="", bg=BG, fg=ACCENT,
                                 font=("Segoe UI", 8, "bold"), width=5, anchor="e")
        self.lbl_pct.pack(side="right")

        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("Prog.Horizontal.TProgressbar",
                         troughcolor=BORDER, background=ACCENT,
                         bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT,
                         thickness=6)
        style.configure("Err.Horizontal.TProgressbar",
                         troughcolor=BORDER, background=self.C_ERROR,
                         bordercolor=BG, lightcolor=self.C_ERROR, darkcolor=self.C_ERROR,
                         thickness=6)

        # Combobox dark theme (usado no dialog de importação)
        style.configure("TCombobox",
                         fieldbackground=INPUT, background=self.C_SURFACE_2,
                         foreground=TEXT, arrowcolor=self.C_TEXT_2,
                         bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                         insertcolor=TEXT, selectbackground=ACCENT,
                         selectforeground=self.C_ACCENT_FG)
        style.map("TCombobox",
                  fieldbackground=[("readonly", INPUT), ("disabled", INPUT)],
                  foreground=[("readonly", TEXT), ("disabled", DIM)],
                  arrowcolor=[("active", ACCENT)])
        # Lista do dropdown (option_add não tem ttk equivalente direto)
        self.option_add("*TCombobox*Listbox.background", INPUT)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", self.C_ACCENT_FG)
        self.option_add("*TCombobox*Listbox.font", ("Segoe UI", 9))
        self.progress = ttk.Progressbar(self, mode="determinate", maximum=100, length=200,
                                        style="Prog.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=PAD, pady=(0, 12))

        # ── Ações pós-processamento (oculto até concluir) ────────────────
        self.frame_acoes = tk.Frame(self, bg=BG)

        self.btn_importar = tk.Button(self.frame_acoes,
            text="↥   Importar pro banco",
            command=self._abrir_importar,
            bg=ACCENT, fg=ACCENT_FG,
            activebackground=self.C_ACCENT_2, activeforeground=ACCENT_FG,
            font=("Segoe UI", 9, "bold"),
            relief="flat", cursor="hand2", padx=14, pady=9, bd=0)
        self.btn_importar.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_abrir_arquivo = tk.Button(self.frame_acoes, text="📄  Abrir arquivo",
            command=self._abrir_arquivo,
            bg=self.C_SURFACE, fg=TEXT,
            activebackground=self.C_SURFACE_2, activeforeground=TEXT,
            font=("Segoe UI", 9),
            relief="flat", cursor="hand2", padx=14, pady=9, bd=0,
            highlightbackground=BORDER, highlightthickness=1)
        self.btn_abrir_arquivo.pack(side="left", padx=(0, 8))

        self.btn_abrir_pasta = tk.Button(self.frame_acoes, text="📁  Abrir pasta",
            command=self._abrir_pasta,
            bg=self.C_SURFACE, fg=TEXT,
            activebackground=self.C_SURFACE_2, activeforeground=TEXT,
            font=("Segoe UI", 9),
            relief="flat", cursor="hand2", padx=14, pady=9, bd=0,
            highlightbackground=BORDER, highlightthickness=1)
        self.btn_abrir_pasta.pack(side="left")

        # ── Log ──────────────────────────────────────────────────────────
        self.frame_log = tk.Frame(self, bg=SURF, highlightbackground=BORDER, highlightthickness=1)
        self.frame_log.pack(fill="both", expand=True, padx=PAD, pady=(0, PAD))

        log_hdr = tk.Frame(self.frame_log, bg=SURF)
        log_hdr.pack(fill="x", padx=14, pady=(12, 8))

        tk.Label(log_hdr, text="LOG", bg=SURF, fg=MUTED,
                 font=("Segoe UI", 7, "bold")).pack(side="left")

        self.btn_copiar_log = tk.Button(log_hdr, text="Copiar log",
                                        command=self._copiar_log,
                                        bg=self.C_SURFACE_2, fg=TEXT,
                                        activebackground=BORDER, activeforeground=TEXT,
                                        font=("Segoe UI", 8),
                                        relief="flat", cursor="hand2",
                                        padx=10, pady=3, bd=0,
                                        highlightbackground=BORDER, highlightthickness=1)
        self.btn_copiar_log.pack(side="right")

        self.log_text = tk.Text(self.frame_log, bg=self.C_INPUT, fg=self.C_TEXT_2,
                                font=("Cascadia Code", 9) if self._has_font("Cascadia Code")
                                     else ("Consolas", 9),
                                relief="flat", state="disabled",
                                height=8, padx=14, pady=10, wrap="word",
                                insertbackground=TEXT,
                                highlightthickness=0, bd=0)
        self.log_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.log_text.tag_config("ok",    foreground=self.C_SUCCESS)
        self.log_text.tag_config("err",   foreground=self.C_ERROR)
        self.log_text.tag_config("warn",  foreground=self.C_WARNING)
        self.log_text.tag_config("info",  foreground=self.C_TEXT_2)
        self.log_text.tag_config("muted", foreground=DIM)

    def _has_font(self, name):
        try:
            from tkinter import font as tkfont
            return name in tkfont.families()
        except Exception:
            return False

    def _selecionar_entrada(self):
        path = filedialog.askopenfilename(
            title="Selecione a planilha",
            filetypes=[("Planilhas", "*.xlsx *.xls *.xlsm *.csv"),
                       ("Todos os arquivos", "*.*")]
        )
        if path:
            self.arquivo_entrada.set(path)
            nome = os.path.basename(path)
            base, _ = os.path.splitext(nome)
            nome_saida = base + "_tratado.xlsx"
            self.nome_saida.set(nome_saida)

            self.lbl_nome_arquivo.config(text=f"✓  {nome}", fg=self.C_SUCCESS,
                                             font=("Segoe UI", 9, "bold"))
            self.lbl_path_arquivo.config(text=path, fg=self.C_DIM)

            # Reset estado de colunas/renomes do arquivo anterior
            self._colunas_originais = []
            self._renames = {}
            self.btn_verificar.pack_forget()
            self.frame_acoes_arquivo.pack(fill="x", pady=(8, 0))
            self.lbl_btn_status.config(text="Lendo colunas…")

            # Lê colunas em background pra não travar a UI
            threading.Thread(target=self._carregar_colunas,
                             args=(path,), daemon=True).start()

            self._atualizar_preview_saida()

    def _selecionar_pasta_saida(self):
        pasta = filedialog.askdirectory(title="Escolha a pasta de saída",
                                        initialdir=self.pasta_saida.get())
        if pasta:
            self.pasta_saida.set(pasta)
            self._atualizar_preview_saida()

    def _atualizar_preview_saida(self):
        nome = self.nome_saida.get()
        pasta = self.pasta_saida.get()
        if nome and pasta:
            caminho_completo = os.path.join(pasta, nome)
            self.lbl_saida_preview.config(text=f"→  {caminho_completo}")

    def _log(self, msg, tag="muted"):
        def _insert():
            self.log_text.config(state="normal")
            self.log_text.insert("end", msg + "\n", tag)
            self.log_text.see("end")
            self.log_text.config(state="disabled")
        self.after(0, _insert)

    def _copiar_log(self):
        conteudo = self.log_text.get("1.0", "end-1c")
        if not conteudo.strip():
            return
        self.clipboard_clear()
        self.clipboard_append(conteudo)
        self.update()
        self.btn_copiar_log.config(text="Copiado!", fg=self.C_SUCCESS)
        self.after(1200, lambda: self.btn_copiar_log.config(
            text="Copiar log", fg=self.C_TEXT))

    def _set_progresso(self, pct, etapa=""):
        def _update():
            self.progress.config(value=pct)
            if etapa:
                self.lbl_etapa.config(text=etapa, fg=self.C_TEXT_2)
            self.lbl_pct.config(text=f"{pct}%", fg=self.C_ACCENT)
        self.after(0, _update)

    def _abrir_arquivo(self):
        if self._ultimo_saida and os.path.isfile(self._ultimo_saida):
            os.startfile(self._ultimo_saida)

    def _abrir_pasta(self):
        if self._ultimo_saida:
            os.startfile(os.path.dirname(self._ultimo_saida))

    def _carregar_colunas(self, path):
        """Lê só as primeiras linhas pra detectar cabeçalho e listar colunas."""
        try:
            pd = _get_pd()
            ext = os.path.splitext(path)[1].lower()
            if ext in ('.xlsx', '.xls', '.xlsm'):
                df_raw = pd.read_excel(path, header=None, dtype=str, nrows=50)
            elif ext == '.csv':
                df_raw = pd.read_csv(path, header=None, dtype=str,
                                     encoding='utf-8-sig', nrows=50,
                                     sep=None, engine='python')
            else:
                self.after(0, lambda: self.lbl_btn_status.config(
                    text="Formato não suportado"))
                return

            idx = detectar_linha_cabecalho(df_raw)
            cabecalho = [str(v).strip() for v in df_raw.iloc[idx]]
            cols = [c for c in cabecalho if c and c.lower() not in ('nan', 'none')]

            self._colunas_originais = cols
            self.after(0, self._atualizar_status_colunas)
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self.lbl_btn_status.config(
                text=f"Erro ao ler colunas: {msg[:60]}"))

    def _atualizar_status_colunas(self):
        n = len(self._colunas_originais)
        if n == 0:
            self.lbl_btn_status.config(text="Nenhuma coluna detectada")
            return
        n_renames = len(self._renames)
        if n_renames > 0:
            self.lbl_btn_status.config(text=f"{n} colunas · {n_renames} renomeada(s)")
        else:
            self.lbl_btn_status.config(text=f"{n} coluna(s) detectada(s)")
        self.btn_verificar.pack(side="right")

    def _abrir_verificar_colunas(self):
        if not self._colunas_originais:
            return
        ColunasDialog(self, self._colunas_originais, self._renames,
                      self._on_renames_aplicados)

    def _on_renames_aplicados(self, novos):
        self._renames = novos
        self._atualizar_status_colunas()

    def _abrir_importar(self):
        if not self._ultimo_saida or not os.path.isfile(self._ultimo_saida):
            messagebox.showwarning("Atenção", "Processe uma planilha primeiro.")
            return
        # Prefere o CSV (delim |) gerado em tratar_planilha — import mais rápido
        csv_path = os.path.splitext(self._ultimo_saida)[0] + ".csv"
        arquivo = csv_path if os.path.isfile(csv_path) else self._ultimo_saida
        ImportarDialog(self, arquivo)

    def _log_auto(self, msg):
        # Considera "  ⚠" tambem (linhas indentadas de aviso).
        stripped = msg.lstrip()
        if stripped.startswith("✓"):
            self._log(msg, "ok")
        elif stripped.startswith("⚠"):
            self._log(msg, "warn")
        elif stripped.startswith("✗") or stripped.startswith("✘"):
            self._log(msg, "err")
        elif stripped.startswith("▸"):
            self._log(msg, "info")
        else:
            self._log(msg, "muted")

    def _iniciar_processamento(self):
        entrada = self.arquivo_entrada.get().strip()
        pasta   = self.pasta_saida.get().strip()
        nome    = self.nome_saida.get().strip()

        if not entrada:
            messagebox.showwarning("Atenção", "Selecione um arquivo de entrada.")
            return
        if not os.path.isfile(entrada):
            messagebox.showerror("Erro", "Arquivo de entrada não encontrado.")
            return
        if not pasta or not os.path.isdir(pasta):
            messagebox.showerror("Erro", "Pasta de saída inválida.")
            return

        saida = os.path.join(pasta, nome)

        self.btn_processar.config(state="disabled")
        self.frame_acoes.pack_forget()
        self.progress.config(value=0, style="Prog.Horizontal.TProgressbar")
        self.lbl_etapa.config(text="Iniciando…", fg=self.C_TEXT_2)
        self.lbl_pct.config(text="")
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")
        self._log("─" * 52, "muted")

        def run():
            try:
                linhas, colunas, problemas = tratar_planilha(
                    entrada, saida, self._log_auto, self._set_progresso,
                    renames=self._renames
                )
                self.after(0, lambda: self._finalizar(True, linhas, colunas, saida, problemas))
            except Exception as e:
                self._log(f"✗ Erro: {e}", "err")
                self.after(0, lambda: self._finalizar(False))

        threading.Thread(target=run, daemon=True).start()

    def _finalizar(self, sucesso, linhas=0, colunas=0, saida="", problemas=None):
        self.btn_processar.config(state="normal")
        if sucesso:
            self._ultimo_saida = saida
            self.lbl_etapa.config(
                text=f"✓  Concluído — {linhas:,} linhas · {colunas} colunas",
                fg=self.C_SUCCESS
            )
            self.lbl_pct.config(text="100%", fg=self.C_SUCCESS)
            self.frame_acoes.pack(fill="x", padx=22, pady=(0, 12), before=self.frame_log)

            if problemas:
                linhas_prob = []
                for grupo, info in problemas.items():
                    pct = info["vazios"] / info["total"] * 100 if info["total"] else 0
                    linhas_prob.append(
                        f"  • {grupo} [{info['coluna']}]:\n"
                        f"    {info['vazios']} de {info['total']} linhas vazias ({pct:.1f}%)"
                    )
                msg_prob = (
                    f"⚠ Atenção: {len(problemas)} campo(s) com valores vazios:\n\n"
                    + "\n".join(linhas_prob)
                )
                messagebox.showwarning("Problemas de Integridade", msg_prob)
        else:
            self.progress.config(value=self.progress["value"] or 0,
                                  style="Err.Horizontal.TProgressbar")
            self.lbl_etapa.config(text="✗  Erro durante o processamento", fg=self.C_ERROR)
            self.lbl_pct.config(text="")
            messagebox.showerror("Erro", "Ocorreu um erro. Verifique o log.")


# ─── Dialog de Verificar/Renomear Colunas ────────────────────────────────────

class ColunasDialog(tk.Toplevel):
    def __init__(self, parent, colunas, renames_atuais, on_save):
        super().__init__(parent)
        self.parent = parent
        self.colunas = colunas
        self.on_save = on_save

        self.title("Verificar colunas")
        self.resizable(False, True)
        self.configure(bg=parent.C_BG)
        self.transient(parent)
        self.grab_set()

        w = 560
        h = min(720, 240 + len(colunas) * 78)
        self.update_idletasks()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        x = px + (pw - w) // 2
        y = max(20, py + (ph - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")

        # Variáveis pré-preenchidas com renome atual ou nome original
        self.entries = {}
        for c in colunas:
            self.entries[c] = tk.StringVar(value=renames_atuais.get(c, c))

        self._build_ui()

        self.bind("<Return>",   lambda _: self._aplicar())
        self.bind("<KP_Enter>", lambda _: self._aplicar())
        self.bind("<Escape>",   lambda _: self.destroy())

    def _build_ui(self):
        P = self.parent
        PAD = 22

        # ── Cabeçalho ─────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=P.C_BG)
        hdr.pack(fill="x", padx=PAD, pady=(20, 14))

        title_row = tk.Frame(hdr, bg=P.C_BG)
        title_row.pack(fill="x")
        tk.Label(title_row, text="◆", bg=P.C_BG, fg=P.C_ACCENT,
                 font=("Segoe UI", 14)).pack(side="left", padx=(0, 8))
        tk.Label(title_row, text="Verificar colunas",
                 bg=P.C_BG, fg=P.C_TEXT,
                 font=("Segoe UI", 13, "bold")).pack(side="left")

        tk.Label(hdr,
                 text=f"{len(self.colunas)} coluna(s) · edite os nomes que quiser renomear",
                 bg=P.C_BG, fg=P.C_DIM, font=("Segoe UI", 8),
                 anchor="w").pack(anchor="w", pady=(4, 0))

        # ── Lista scrollável ──────────────────────────────────────────
        card = tk.Frame(self, bg=P.C_SURFACE,
                        highlightbackground=P.C_BORDER, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=PAD, pady=(0, 14))

        canvas = tk.Canvas(card, bg=P.C_SURFACE, highlightthickness=0)
        scroll = ttk.Scrollbar(card, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=12)
        scroll.pack(side="right", fill="y", padx=(0, 4), pady=12)

        inner = tk.Frame(canvas, bg=P.C_SURFACE)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        inner.bind("<Configure>",
                   lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfig(win_id, width=e.width))

        # Roda do mouse rola o canvas (limpo no fechamento)
        def _on_wheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_wheel)
        self.bind("<Destroy>", lambda _: canvas.unbind_all("<MouseWheel>"))

        # ── Linhas: original + entry ──────────────────────────────────
        for orig in self.colunas:
            row = tk.Frame(inner, bg=P.C_SURFACE)
            row.pack(fill="x", padx=4, pady=(0, 14))

            tk.Label(row, text="ORIGINAL", bg=P.C_SURFACE, fg=P.C_MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(row, text=orig, bg=P.C_SURFACE, fg=P.C_TEXT_2,
                     font=("Segoe UI", 9), anchor="w",
                     wraplength=470, justify="left").pack(anchor="w", pady=(1, 4))

            tk.Entry(row, textvariable=self.entries[orig],
                     bg=P.C_INPUT, fg=P.C_TEXT,
                     insertbackground=P.C_TEXT,
                     relief="flat", font=("Consolas", 9),
                     highlightthickness=1,
                     highlightbackground=P.C_BORDER,
                     highlightcolor=P.C_ACCENT, bd=0
                     ).pack(fill="x", ipady=5)

        # ── Botões ────────────────────────────────────────────────────
        actions = tk.Frame(self, bg=P.C_BG)
        actions.pack(fill="x", padx=PAD, pady=(0, 18))

        tk.Button(actions, text="Cancelar", command=self.destroy,
                  bg=P.C_SURFACE, fg=P.C_TEXT,
                  activebackground=P.C_SURFACE_2, activeforeground=P.C_TEXT,
                  font=("Segoe UI", 9),
                  relief="flat", cursor="hand2", padx=16, pady=9, bd=0,
                  highlightbackground=P.C_BORDER, highlightthickness=1
                  ).pack(side="right", padx=(8, 0))

        tk.Button(actions, text="Aplicar", command=self._aplicar,
                  bg=P.C_ACCENT, fg=P.C_ACCENT_FG,
                  activebackground=P.C_ACCENT_2, activeforeground=P.C_ACCENT_FG,
                  font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", padx=20, pady=9, bd=0
                  ).pack(side="right")

        tk.Button(actions, text="Limpar todos",
                  command=self._limpar_todos,
                  bg=P.C_BG, fg=P.C_DIM,
                  activebackground=P.C_BG, activeforeground=P.C_TEXT,
                  font=("Segoe UI", 8),
                  relief="flat", cursor="hand2", padx=4, pady=8, bd=0
                  ).pack(side="left")

    def _limpar_todos(self):
        """Reseta todas as entries para os valores originais."""
        for orig, var in self.entries.items():
            var.set(orig)

    def _aplicar(self):
        novos = {}
        for orig, var in self.entries.items():
            novo = var.get().strip()
            if novo and novo != orig:
                novos[orig] = novo
        self.on_save(novos)
        self.destroy()


# ─── Dialog de Importação para Banco ──────────────────────────────────────────

class ImportarDialog(tk.Toplevel):
    BANCOS_SUGERIDOS = [
        "SDV_TESTE_IMPORTACAO",
    ]
    SERVIDORES_SUGERIDOS = [
        "192.168.250.8,61433",
    ]

    def __init__(self, parent, arquivo_padrao):
        super().__init__(parent)
        self.parent = parent
        self.title("Importar para o banco")
        self.resizable(False, False)
        self.configure(bg=parent.C_BG)
        self.transient(parent)
        self.grab_set()

        w, h = 540, 660
        self.update_idletasks()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        nome_tabela = os.path.splitext(os.path.basename(arquivo_padrao))[0] if arquivo_padrao else ""

        self.var_arquivo  = tk.StringVar(value=arquivo_padrao)
        self.var_servidor = tk.StringVar(value=self.SERVIDORES_SUGERIDOS[0])
        self.var_banco    = tk.StringVar(value=self.BANCOS_SUGERIDOS[0])
        self.var_trusted  = tk.BooleanVar(value=True)
        self.var_usuario  = tk.StringVar()
        self.var_senha    = tk.StringVar()
        self.var_tabela   = tk.StringVar(value=nome_tabela)
        self.var_replace  = tk.BooleanVar(value=False)

        self._build_ui()

        # Atalhos de teclado
        self.bind("<Return>",   lambda _: self._executar_importacao())
        self.bind("<KP_Enter>", lambda _: self._executar_importacao())
        self.bind("<Escape>",   lambda _: self.destroy())

    def _label(self, parent, text):
        return tk.Label(parent, text=text, bg=self.parent.C_SURFACE,
                        fg=self.parent.C_MUTED, font=("Segoe UI", 7, "bold"),
                        anchor="w")

    def _entry(self, parent, var, show=None):
        return tk.Entry(parent, textvariable=var, show=show or "",
                        bg=self.parent.C_INPUT, fg=self.parent.C_TEXT,
                        insertbackground=self.parent.C_TEXT,
                        relief="flat", font=("Segoe UI", 9),
                        highlightthickness=1,
                        highlightbackground=self.parent.C_BORDER,
                        highlightcolor=self.parent.C_ACCENT, bd=0)

    def _combo(self, parent, var, values):
        cb = ttk.Combobox(parent, textvariable=var, values=values,
                          font=("Segoe UI", 9))
        return cb

    def _build_ui(self):
        P = self.parent
        PAD = 22

        # ── Cabeçalho ─────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=P.C_BG)
        hdr.pack(fill="x", padx=PAD, pady=(20, 14))

        title_row = tk.Frame(hdr, bg=P.C_BG)
        title_row.pack(fill="x")
        tk.Label(title_row, text="↥", bg=P.C_BG, fg=P.C_ACCENT,
                 font=("Segoe UI", 14)).pack(side="left", padx=(0, 8))
        tk.Label(title_row, text="Importar para o banco",
                 bg=P.C_BG, fg=P.C_TEXT, font=("Segoe UI", 13, "bold")).pack(side="left")

        tk.Label(hdr, text="SQL Server  ·  Driver ODBC 17  ·  insert via append",
                 bg=P.C_BG, fg=P.C_DIM, font=("Segoe UI", 8),
                 anchor="w").pack(anchor="w", pady=(4, 0))

        # ── Card Conexão ──────────────────────────────────────────────
        c_con = tk.Frame(self, bg=P.C_SURFACE,
                         highlightbackground=P.C_BORDER, highlightthickness=1)
        c_con.pack(fill="x", padx=PAD, pady=(0, 10))
        p_con = tk.Frame(c_con, bg=P.C_SURFACE)
        p_con.pack(fill="x", padx=18, pady=14)

        self._label(p_con, "CONEXÃO").pack(anchor="w", pady=(0, 10))

        # Servidor
        tk.Label(p_con, text="Servidor", bg=P.C_SURFACE, fg=P.C_TEXT_2,
                 font=("Segoe UI", 8)).pack(anchor="w")
        cb_serv = self._combo(p_con, self.var_servidor, self.SERVIDORES_SUGERIDOS)
        cb_serv.pack(fill="x", ipady=4, pady=(2, 10))

        # Banco
        tk.Label(p_con, text="Banco de dados", bg=P.C_SURFACE, fg=P.C_TEXT_2,
                 font=("Segoe UI", 8)).pack(anchor="w")
        cb_banco = self._combo(p_con, self.var_banco, self.BANCOS_SUGERIDOS)
        cb_banco.pack(fill="x", ipady=4, pady=(2, 10))

        # Autenticação
        chk = tk.Checkbutton(p_con, text="Autenticação do Windows (trusted)",
                             variable=self.var_trusted, command=self._toggle_auth,
                             bg=P.C_SURFACE, fg=P.C_TEXT_2,
                             activebackground=P.C_SURFACE, activeforeground=P.C_TEXT,
                             selectcolor=P.C_INPUT,
                             font=("Segoe UI", 9), anchor="w",
                             relief="flat", cursor="hand2", bd=0,
                             highlightthickness=0)
        chk.pack(anchor="w", pady=(4, 4))

        # Usuário/senha
        self.frame_user = tk.Frame(p_con, bg=P.C_SURFACE)

        tk.Label(self.frame_user, text="Usuário", bg=P.C_SURFACE, fg=P.C_TEXT_2,
                 font=("Segoe UI", 8)).pack(anchor="w")
        self._entry(self.frame_user, self.var_usuario).pack(fill="x", ipady=5, pady=(2, 8))

        tk.Label(self.frame_user, text="Senha", bg=P.C_SURFACE, fg=P.C_TEXT_2,
                 font=("Segoe UI", 8)).pack(anchor="w")
        self._entry(self.frame_user, self.var_senha, show="•").pack(fill="x", ipady=5, pady=(2, 0))

        # ── Card Destino ──────────────────────────────────────────────
        c_dst = tk.Frame(self, bg=P.C_SURFACE,
                         highlightbackground=P.C_BORDER, highlightthickness=1)
        c_dst.pack(fill="x", padx=PAD, pady=(0, 14))
        p_dst = tk.Frame(c_dst, bg=P.C_SURFACE)
        p_dst.pack(fill="x", padx=18, pady=14)

        self._label(p_dst, "DESTINO").pack(anchor="w", pady=(0, 10))

        # Arquivo (read-only display)
        nome_arq = os.path.basename(self.var_arquivo.get())
        tk.Label(p_dst, text="Arquivo", bg=P.C_SURFACE, fg=P.C_TEXT_2,
                 font=("Segoe UI", 8)).pack(anchor="w")
        tk.Label(p_dst, text=f"  {nome_arq}", bg=P.C_INPUT, fg=P.C_TEXT_2,
                 font=("Segoe UI", 9), anchor="w",
                 padx=10, pady=6).pack(fill="x", pady=(2, 10))

        # Tabela
        tk.Label(p_dst, text="Nome da tabela", bg=P.C_SURFACE, fg=P.C_TEXT_2,
                 font=("Segoe UI", 8)).pack(anchor="w")
        self._entry(p_dst, self.var_tabela).pack(fill="x", ipady=5, pady=(2, 10))

        # Modo de gravacao
        chk_replace = tk.Checkbutton(
            p_dst,
            text="Sobrescrever tabela existente (drop + create)",
            variable=self.var_replace,
            bg=P.C_SURFACE, fg=P.C_TEXT_2,
            activebackground=P.C_SURFACE, activeforeground=P.C_TEXT,
            selectcolor=P.C_INPUT,
            font=("Segoe UI", 9), anchor="w",
            relief="flat", cursor="hand2", bd=0,
            highlightthickness=0)
        chk_replace.pack(anchor="w", pady=(0, 0))

        tk.Label(p_dst,
                 text="  Marque se a tabela ja existe com schema diferente. Cuidado: apaga os dados atuais.",
                 bg=P.C_SURFACE, fg=P.C_DIM, font=("Segoe UI", 7),
                 anchor="w", wraplength=460, justify="left"
                 ).pack(anchor="w", pady=(2, 0))

        # ── Progresso ─────────────────────────────────────────────────
        frame_prog = tk.Frame(self, bg=P.C_BG)
        frame_prog.pack(fill="x", padx=PAD, pady=(0, 6))

        self.lbl_etapa = tk.Label(frame_prog, text="", bg=P.C_BG, fg=P.C_DIM,
                                   font=("Segoe UI", 8), anchor="w")
        self.lbl_etapa.pack(side="left", fill="x", expand=True)

        self.lbl_pct = tk.Label(frame_prog, text="", bg=P.C_BG, fg=P.C_ACCENT,
                                 font=("Segoe UI", 8, "bold"), width=5, anchor="e")
        self.lbl_pct.pack(side="right")

        self.progress = ttk.Progressbar(self, mode="determinate", maximum=100,
                                        style="Prog.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=PAD, pady=(0, 14))

        # ── Botões ────────────────────────────────────────────────────
        actions = tk.Frame(self, bg=P.C_BG)
        actions.pack(fill="x", padx=PAD, pady=(0, 18))

        tk.Button(actions, text="Cancelar", command=self.destroy,
                  bg=P.C_SURFACE, fg=P.C_TEXT,
                  activebackground=P.C_SURFACE_2, activeforeground=P.C_TEXT,
                  font=("Segoe UI", 9),
                  relief="flat", cursor="hand2", padx=16, pady=9, bd=0,
                  highlightbackground=P.C_BORDER, highlightthickness=1
                  ).pack(side="right", padx=(8, 0))

        self.btn_importar = tk.Button(actions, text="Importar",
                  command=self._executar_importacao,
                  bg=P.C_ACCENT, fg=P.C_ACCENT_FG,
                  activebackground=P.C_ACCENT_2, activeforeground=P.C_ACCENT_FG,
                  font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", padx=20, pady=9, bd=0)
        self.btn_importar.pack(side="right")

        self._toggle_auth()

    def _toggle_auth(self):
        if self.var_trusted.get():
            self.frame_user.pack_forget()
        else:
            self.frame_user.pack(fill="x", pady=(4, 0))

    def _set_progresso(self, pct, etapa=""):
        def _update():
            self.progress.config(value=pct)
            if etapa:
                self.lbl_etapa.config(text=etapa, fg=self.parent.C_TEXT_2)
            self.lbl_pct.config(text=f"{pct}%")
        self.after(0, _update)

    def _log_main(self, msg):
        # Reaproveita o log da janela principal
        self.parent._log_auto(msg)

    def _executar_importacao(self):
        servidor = self.var_servidor.get().strip()
        banco    = self.var_banco.get().strip()
        tabela   = self.var_tabela.get().strip()
        trusted  = self.var_trusted.get()
        usuario  = self.var_usuario.get().strip()
        senha    = self.var_senha.get()
        arquivo  = self.var_arquivo.get()

        if not servidor or not banco or not tabela:
            messagebox.showwarning("Atenção",
                "Preencha servidor, banco e nome da tabela.", parent=self)
            return
        if not trusted and not usuario:
            messagebox.showwarning("Atenção",
                "Informe o usuário (ou marque autenticação Windows).", parent=self)
            return

        self.btn_importar.config(state="disabled")
        self.lbl_etapa.config(text="Iniciando…")
        self.lbl_pct.config(text="")

        modo = 'replace' if self.var_replace.get() else 'append'

        def run():
            try:
                n = importar_para_banco(arquivo, servidor, banco, trusted,
                                        usuario, senha, tabela,
                                        self._log_main, self._set_progresso,
                                        modo=modo)
                self.after(0, lambda: self._finalizar_sucesso(n, tabela))
            except Exception as e:
                msg = self._traduzir_erro(str(e), tabela)
                self.after(0, lambda: self._finalizar_erro(msg))

        threading.Thread(target=run, daemon=True).start()

    def _traduzir_erro(self, msg, tabela):
        """Detecta erros comuns e devolve uma mensagem mais util."""
        # 207 = Invalid column name — quase sempre append em tabela com schema diferente.
        if "(207)" in msg and "Nome de coluna" in msg:
            return (
                f"A tabela [{tabela}] ja existe no banco com colunas diferentes "
                f"das da planilha. O modo padrao (append) tenta inserir nas colunas "
                f"que existem; como nao batem, o SQL Server recusa.\n\n"
                f"Solucoes:\n"
                f"  - Marque \"Sobrescrever tabela existente\" para recriar com o schema novo "
                f"(apaga os dados atuais).\n"
                f"  - Ou use outro nome de tabela."
            )
        # 208 = Invalid object name — tabela nao existe e modo provavelmente nao eh append/replace.
        if "(208)" in msg:
            return f"A tabela [{tabela}] nao foi encontrada no banco.\n\nDetalhe tecnico:\n{msg}"
        return msg

    def _finalizar_sucesso(self, n, tabela):
        self.lbl_etapa.config(text=f"✓  {n:,} linhas importadas", fg=self.parent.C_SUCCESS)
        self.lbl_pct.config(text="100%", fg=self.parent.C_SUCCESS)
        messagebox.showinfo("Sucesso",
                            f"{n:,} linhas importadas para [{tabela}].",
                            parent=self)
        self.destroy()

    def _finalizar_erro(self, msg):
        self.btn_importar.config(state="normal")
        self.lbl_etapa.config(text="✗  Erro na importação", fg=self.parent.C_ERROR)
        self.lbl_pct.config(text="")
        self._log_main(f"✗ Erro ao importar: {msg}")
        messagebox.showerror("Erro", f"Falha ao importar:\n\n{msg}", parent=self)


if __name__ == "__main__":
    app = App()
    app.mainloop()