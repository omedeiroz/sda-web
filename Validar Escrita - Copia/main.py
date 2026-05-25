"""
Análise de Aspectos - Resposta Construída
-----------------------------------------
Lê uma planilha Excel do tipo SAEPE/IRC e IRS, localiza as abas de
"Resultados dos Aspectos nos Itens de Resposta Construída" (identificadas
pelo "Tipo de Resultado" na aba 'Indice') e oferece filtros em cascata
Regional -> Município -> Escola -> Turma + filtro por Habilidade (Categoria),
exibindo os resultados em tabela na própria janela.

A ordem do "Código do aspecto" (1..7) é preservada quando a habilidade
filtrada é "Produção textual".

Dependências:
    pip install pandas openpyxl
"""

import os
import unicodedata
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd


# ---------- utilitários ----------

def normalize(s):
    """minúsculo + sem acento + strip, para comparações tolerantes."""
    if s is None:
        return ""
    s = str(s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().strip()


def find_column(columns, *patterns):
    """Procura uma coluna que case com qualquer um dos padrões.

    Cada padrão pode ser uma string (basta ela aparecer no nome da coluna)
    ou uma tupla/lista (todos os termos precisam aparecer).
    """
    for pattern in patterns:
        terms = (pattern,) if isinstance(pattern, str) else tuple(pattern)
        terms = tuple(normalize(t) for t in terms)
        for col in columns:
            cn = normalize(col)
            if all(t in cn for t in terms):
                return col
    return None


def parse_indice(xlsx_path):
    """Lê a aba 'Indice' procurando, na coluna 'Tipo de Resultado',
    o valor 'Resultados dos Aspectos nos Itens de Resposta Construída'
    e devolve os códigos das planilhas correspondentes (última coluna)."""
    try:
        idx = pd.read_excel(xlsx_path, sheet_name="Indice", header=None)
    except Exception:
        return []

    alvo = "resultados dos aspectos"
    sheets = []
    tipo_atual = ""
    for _, row in idx.iterrows():
        tipo = "" if pd.isna(row.iloc[0]) else str(row.iloc[0])
        if tipo.strip():
            tipo_atual = tipo

        # última coluna não-vazia da linha contém o "Cód Planilha"
        codigo = None
        for v in reversed(list(row)):
            if not pd.isna(v) and str(v).strip():
                codigo = str(v).strip()
                break
        if codigo is None:
            continue

        if alvo not in normalize(tipo_atual):
            continue

        # ignora linhas de "Dicionário de Variáveis"
        descricao = ""
        if len(row) >= 3 and not pd.isna(row.iloc[2]):
            descricao = normalize(row.iloc[2])
        if "dicionario" in descricao:
            continue

        # heurística: pular cabeçalho (string longa sem cara de código)
        if len(codigo) > 12 and " " in codigo:
            continue

        sheets.append(codigo)
    return sheets


def find_sheets(xlsx_path):
    """Determina quais abas carregar. Tenta o Índice primeiro;
    se nada for encontrado, faz fallback buscando 'Código do aspecto' nos cabeçalhos."""
    sheets = parse_indice(xlsx_path)
    if sheets:
        existentes = set(pd.ExcelFile(xlsx_path).sheet_names)
        sheets = [s for s in sheets if s in existentes]
        if sheets:
            return sheets

    fallback = []
    xl = pd.ExcelFile(xlsx_path)
    for s in xl.sheet_names:
        try:
            head = pd.read_excel(xlsx_path, sheet_name=s, nrows=0)
            if any("codigo do aspecto" in normalize(c) for c in head.columns):
                fallback.append(s)
        except Exception:
            continue
    return fallback


# ---------- aplicação ----------

HABILIDADES = [
    "Produção textual",
    "Palavra com sílaba não canônica",
    "Palavra com sílaba canônica",
]

NIVEIS = ["regional", "municipio", "escola", "turma"]
NIVEL_LABEL = {
    "regional": "Regional",
    "municipio": "Município",
    "escola": "Escola",
    "turma": "Turma",
}
# valor esperado na coluna 'Tipo' para cada nível
NIVEL_TIPO = {
    "regional": "REGIONAL",
    "municipio": "MUNICIPIO",
    "escola": "ESCOLA",
    "turma": "TURMA",
}

# nomes (normalizados) que não devem aparecer no resultado
COLUNAS_OCULTAS = {"retornar ao indice"}

# ---------- estilo / paleta ----------
PALETTE = {
    "bg": "#F1F5F9",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#64748B",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "primary_active": "#1E40AF",
    "secondary_bg": "#F1F5F9",
    "stripe": "#F8FAFC",
    "header_bg": "#1E3A8A",
    "header_text": "#FFFFFF",
    "header_sub": "#BFDBFE",
    "heading_bg": "#334155",
    "heading_fg": "#FFFFFF",
    "selected": "#2563EB",
}
FONT_BASE = "Segoe UI"


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Análise de Aspectos · Resposta Construída")
        self.root.geometry("1320x920")
        self.root.minsize(1080, 620)

        self.df = None
        self.cols = {}
        self.sheets_origem = []
        self._full_values = {k: [] for k in NIVEIS}

        self._setup_style()
        self._build_ui()

    # ----- estilo -----
    def _setup_style(self):
        self.root.configure(bg=PALETTE["bg"])
        s = ttk.Style()
        try:
            s.theme_use("clam")
        except Exception:
            pass

        s.configure(".", background=PALETTE["bg"], foreground=PALETTE["text"],
                    font=(FONT_BASE, 10))
        s.configure("TFrame", background=PALETTE["bg"])
        s.configure("Card.TFrame", background=PALETTE["card"])
        s.configure("CardOuter.TFrame", background=PALETTE["border"])

        s.configure("TLabel", background=PALETTE["bg"], foreground=PALETTE["text"])
        s.configure("Card.TLabel", background=PALETTE["card"], foreground=PALETTE["text"])
        s.configure("CardTitle.TLabel", background=PALETTE["card"],
                    foreground=PALETTE["text"], font=(FONT_BASE, 11, "bold"))
        s.configure("Muted.TLabel", background=PALETTE["card"],
                    foreground=PALETTE["muted"], font=(FONT_BASE, 9))
        s.configure("Status.TLabel", background=PALETTE["bg"],
                    foreground=PALETTE["muted"], font=(FONT_BASE, 9))
        s.configure("FilterLabel.TLabel", background=PALETTE["card"],
                    foreground=PALETTE["primary"],
                    font=(FONT_BASE, 11, "bold"))

        s.configure("TLabelframe", background=PALETTE["card"],
                    bordercolor=PALETTE["border"], lightcolor=PALETTE["border"],
                    darkcolor=PALETTE["border"], borderwidth=1, relief="solid")
        s.configure("TLabelframe.Label", background=PALETTE["card"],
                    foreground=PALETTE["text"], font=(FONT_BASE, 10, "bold"),
                    padding=(4, 0))

        s.configure("TButton", padding=(14, 7), font=(FONT_BASE, 10),
                    background=PALETTE["secondary_bg"], foreground=PALETTE["text"],
                    borderwidth=1, relief="flat")
        s.map("TButton",
              background=[("active", PALETTE["border"])],
              bordercolor=[("focus", PALETTE["primary"])])

        s.configure("Primary.TButton", padding=(18, 9),
                    font=(FONT_BASE, 10, "bold"),
                    background=PALETTE["primary"], foreground="#FFFFFF",
                    borderwidth=0, relief="flat", focusthickness=0)
        s.map("Primary.TButton",
              background=[("active", PALETTE["primary_hover"]),
                          ("pressed", PALETTE["primary_active"])],
              foreground=[("active", "#FFFFFF")])

        s.configure("TRadiobutton", background=PALETTE["card"],
                    foreground=PALETTE["text"], font=(FONT_BASE, 10),
                    focuscolor=PALETTE["card"])
        s.map("TRadiobutton", background=[("active", PALETTE["card"])])

        s.configure("TCombobox", padding=5, fieldbackground="#FFFFFF",
                    background="#FFFFFF", bordercolor=PALETTE["border"],
                    lightcolor=PALETTE["border"], darkcolor=PALETTE["border"],
                    arrowcolor=PALETTE["muted"])
        s.map("TCombobox",
              fieldbackground=[("readonly", "#FFFFFF")],
              bordercolor=[("focus", PALETTE["primary"])])

        s.configure("Treeview",
                    background=PALETTE["card"],
                    fieldbackground=PALETTE["card"],
                    foreground=PALETTE["text"],
                    rowheight=30,
                    borderwidth=0, relief="flat",
                    font=(FONT_BASE, 10))
        s.configure("Treeview.Heading",
                    background=PALETTE["heading_bg"],
                    foreground=PALETTE["heading_fg"],
                    relief="flat", borderwidth=0,
                    font=(FONT_BASE, 10, "bold"), padding=(10, 8))
        s.map("Treeview.Heading", background=[("active", PALETTE["primary_hover"])])
        s.map("Treeview",
              background=[("selected", PALETTE["selected"])],
              foreground=[("selected", "#FFFFFF")])

        s.configure("TScrollbar", background=PALETTE["bg"],
                    troughcolor=PALETTE["bg"], bordercolor=PALETTE["bg"],
                    lightcolor=PALETTE["bg"], darkcolor=PALETTE["bg"],
                    arrowcolor=PALETTE["muted"])

    def _card(self, parent, title=None):
        """Cria um cartão branco com borda fina. Retorna (outer, conteudo)."""
        outer = ttk.Frame(parent, style="CardOuter.TFrame", padding=1)
        wrapper = ttk.Frame(outer, style="Card.TFrame", padding=14)
        wrapper.pack(fill="both", expand=True)
        if title:
            ttk.Label(wrapper, text=title, style="CardTitle.TLabel").pack(
                anchor="w", pady=(0, 10)
            )
        content = ttk.Frame(wrapper, style="Card.TFrame")
        content.pack(fill="both", expand=True)
        return outer, content

    # ----- UI -----
    def _build_ui(self):
        # cabeçalho
        header = tk.Frame(self.root, bg=PALETTE["header_bg"], height=84)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        hwrap = tk.Frame(header, bg=PALETTE["header_bg"])
        hwrap.pack(side="left", padx=28, pady=16, anchor="w")
        tk.Label(
            hwrap, text="Análise de Aspectos · Resposta Construída",
            bg=PALETTE["header_bg"], fg=PALETTE["header_text"],
            font=(FONT_BASE, 17, "bold"),
        ).pack(anchor="w")
        tk.Label(
            hwrap, text="SAEPE — IRC e IRS",
            bg=PALETTE["header_bg"], fg=PALETTE["header_sub"],
            font=(FONT_BASE, 10),
        ).pack(anchor="w", pady=(2, 0))

        # container principal com rolagem vertical (para telas pequenas)
        scroll_wrap = ttk.Frame(self.root)
        scroll_wrap.pack(fill="both", expand=True)
        self._outer_canvas = tk.Canvas(
            scroll_wrap, bg=PALETTE["bg"], highlightthickness=0,
        )
        outer_vsb = ttk.Scrollbar(
            scroll_wrap, orient="vertical", command=self._outer_canvas.yview,
        )
        self._outer_canvas.configure(yscrollcommand=outer_vsb.set)
        outer_vsb.pack(side="right", fill="y")
        self._outer_canvas.pack(side="left", fill="both", expand=True)

        body = ttk.Frame(self._outer_canvas, padding=(18, 14, 18, 14))
        self._body_id = self._outer_canvas.create_window(
            (0, 0), window=body, anchor="nw",
        )

        def _on_canvas_config(e):
            # acompanha a largura do canvas; estica a altura se houver espaço
            body.update_idletasks()
            natural_h = max(body.winfo_reqheight(), 1)
            self._outer_canvas.itemconfig(
                self._body_id, width=e.width,
                height=max(natural_h, e.height),
            )

        def _on_body_config(_e):
            self._outer_canvas.configure(
                scrollregion=self._outer_canvas.bbox("all"),
            )

        self._outer_canvas.bind("<Configure>", _on_canvas_config)
        body.bind("<Configure>", _on_body_config)

        def _on_wheel(e):
            self._outer_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        self._outer_canvas.bind(
            "<Enter>",
            lambda _e: self._outer_canvas.bind_all("<MouseWheel>", _on_wheel),
        )
        self._outer_canvas.bind(
            "<Leave>",
            lambda _e: self._outer_canvas.unbind_all("<MouseWheel>"),
        )

        # arquivo
        file_outer, file_inner = self._card(body, title="Arquivo")
        file_outer.pack(fill="x")
        ttk.Button(
            file_inner, text="Abrir Planilha (.xlsx)",
            style="Primary.TButton", command=self.open_file,
        ).pack(side="left")
        self.file_lbl = ttk.Label(
            file_inner, text="Nenhum arquivo carregado", style="Muted.TLabel"
        )
        self.file_lbl.pack(side="left", padx=14)

        # disciplina (oculto até carregar arquivo)
        self.disc_outer, self.disc_inner = self._card(body, title="Disciplina")
        self.disc_var = tk.StringVar(value="(Todas)")
        self.disc_combo = ttk.Combobox(
            self.disc_inner, state="readonly",
            textvariable=self.disc_var, width=40,
        )
        self.disc_combo.pack(side="left")
        self.disc_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._populate_initial()
        )
        # ainda não fazemos pack — só após carregar a planilha

        # filtros em cascata (layout 2x2)
        self.filt_outer, filt_inner = self._card(body, title="Filtros (em cascata)")
        self.filt_outer.pack(fill="x", pady=(12, 0))

        self.combos = {}
        # posições: (linha-par, coluna-par) onde cada par = (label, combo)
        posicoes = {
            "regional":  (0, 0),
            "municipio": (0, 1),
            "escola":    (1, 0),
            "turma":     (1, 1),
        }
        for key, (linha, par) in posicoes.items():
            cell = ttk.Frame(filt_inner, style="Card.TFrame")
            cell.grid(row=linha, column=par * 3, columnspan=2, sticky="ew",
                      padx=(0, 16 if par == 0 else 0), pady=6)

            ttk.Label(
                cell, text=NIVEL_LABEL[key], style="FilterLabel.TLabel",
            ).pack(anchor="w", pady=(0, 4))

            cb = ttk.Combobox(cell, state="readonly", font=(FONT_BASE, 10))
            cb.pack(fill="x")
            cb.bind("<<ComboboxSelected>>", lambda e, k=key: self._on_select(k))
            self.combos[key] = cb

        ttk.Label(
            filt_inner,
            text="Deixe em branco para considerar 'todos' os valores. "
                 "Os filtros se encadeiam: o nível mais profundo selecionado define o resultado.",
            style="Muted.TLabel",
        ).grid(row=2, column=0, columnspan=6, sticky="w", pady=(10, 0))

        filt_inner.grid_columnconfigure(0, weight=1, uniform="cols")
        filt_inner.grid_columnconfigure(3, weight=1, uniform="cols")

        # habilidade
        hab_outer, hab_inner = self._card(body, title="Habilidade")
        hab_outer.pack(fill="x", pady=(12, 0))
        self.habilidade_var = tk.StringVar(value="")
        for txt, val in (
            ("Todas", ""),
            ("Produção textual", "Produção textual"),
            ("Palavra com sílaba não canônica", "Palavra com sílaba não canônica"),
            ("Palavra com sílaba canônica", "Palavra com sílaba canônica"),
        ):
            ttk.Radiobutton(
                hab_inner, text=txt, variable=self.habilidade_var, value=val,
            ).pack(side="left", padx=(0, 18))

        # ações
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(14, 0))
        ttk.Button(
            actions, text="Consultar", style="Primary.TButton", command=self.query,
        ).pack(side="left")
        ttk.Button(
            actions, text="Limpar filtros", command=self.clear_filters,
        ).pack(side="left", padx=10)
        self.status_lbl = ttk.Label(actions, text="", style="Status.TLabel")
        self.status_lbl.pack(side="left", padx=14)

        # resultado
        res_outer, res_inner = self._card(body, title="Resultado")
        res_outer.pack(fill="both", expand=True, pady=(14, 0))

        tree_holder = ttk.Frame(res_inner, style="Card.TFrame")
        tree_holder.pack(fill="both", expand=True)

        yscroll = ttk.Scrollbar(tree_holder, orient="vertical")
        xscroll = ttk.Scrollbar(tree_holder, orient="horizontal")
        self.tree = ttk.Treeview(
            tree_holder, show="headings", height=22,
            yscrollcommand=yscroll.set, xscrollcommand=xscroll.set,
        )
        yscroll.config(command=self.tree.yview)
        xscroll.config(command=self.tree.xview)
        yscroll.pack(side="right", fill="y")
        xscroll.pack(side="bottom", fill="x")
        self.tree.pack(fill="both", expand=True)

        self.tree.tag_configure("odd", background=PALETTE["stripe"])
        self.tree.tag_configure("even", background=PALETTE["card"])

    # ----- abrir arquivo -----
    def open_file(self):
        path = filedialog.askopenfilename(
            title="Selecione a planilha",
            filetypes=[("Excel", "*.xlsx *.xls"), ("Todos", "*.*")],
        )
        if not path:
            return
        try:
            sheets = find_sheets(path)
            if not sheets:
                messagebox.showerror(
                    "Aba não encontrada",
                    "Não foi possível localizar nenhuma aba de "
                    "'Resultados dos Aspectos nos Itens de Resposta Construída' "
                    "neste arquivo (nem pelo Índice nem pela estrutura).",
                )
                return

            frames = []
            for s in sheets:
                df = pd.read_excel(path, sheet_name=s)
                df = df.dropna(how="all").reset_index(drop=True)
                df.columns = [str(c).strip() for c in df.columns]
                df["_aba_origem"] = s
                frames.append(df)

            self.df = pd.concat(frames, ignore_index=True, sort=False)
            self.sheets_origem = sheets
            self._detect_columns()
            self.file_lbl.config(
                text=f"{os.path.basename(path)}  •  abas: {', '.join(sheets)}",
                foreground="black",
            )
            self._setup_disciplina()
            self._populate_initial()
            self.status_lbl.config(
                text=f"{len(self.df)} linha(s) carregada(s) ao todo."
            )
            for i in self.tree.get_children():
                self.tree.delete(i)
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao abrir arquivo:\n{e}")

    def _detect_columns(self):
        cols = list(self.df.columns)

        # Para Regional/Município/Escola/Turma damos preferência ao nome "puro"
        # (sem 'Código') quando ele existir.
        def detectar_nivel(palavras):
            puro = next(
                (c for c in cols
                 if any(p in normalize(c) for p in palavras)
                 and "codigo" not in normalize(c) and "cod " not in normalize(c)),
                None,
            )
            return puro or find_column(cols, *palavras)

        self.cols["regional"] = detectar_nivel(("regional",))
        self.cols["municipio"] = detectar_nivel(("munic",))
        self.cols["escola"] = detectar_nivel(("escola",))
        self.cols["turma"] = detectar_nivel(("turma",))
        self.cols["tipo"] = find_column(cols, "tipo")
        self.cols["disciplina"] = find_column(cols, "disciplina")

        # Habilidade = "Categoria da habilidade (IRC)"
        self.cols["habilidade"] = (
            find_column(cols, ("categoria", "habilidade"))
            or find_column(cols, "habilidade")
        )

        self.cols["codigo_aspecto"] = find_column(
            cols, ("codigo", "aspecto"), ("cod", "aspecto")
        )
        self.cols["descricao_aspecto"] = find_column(cols, ("descri", "aspecto"))
        self.cols["nota_media"] = find_column(cols, ("nota", "media"))

        faltando = [NIVEL_LABEL[k] for k in NIVEIS if not self.cols.get(k)]
        if faltando:
            messagebox.showwarning(
                "Colunas não detectadas",
                "Algumas colunas não foram detectadas e o filtro correspondente ficará vazio:\n- "
                + "\n- ".join(faltando),
            )

    def _setup_disciplina(self):
        col = self.cols.get("disciplina")
        try:
            self.disc_outer.pack_forget()
        except Exception:
            pass
        if col and self.df[col].dropna().nunique() > 1:
            vals = ["(Todas)"] + sorted(
                self.df[col].dropna().astype(str).unique().tolist()
            )
            self.disc_combo["values"] = vals
            self.disc_var.set("(Todas)")
            self.disc_outer.pack(fill="x", pady=(12, 0), before=self.filt_outer)

    # ----- valores em cascata -----
    def _base_df(self):
        df = self.df
        col = self.cols.get("disciplina")
        d = self.disc_var.get()
        if col and d and d != "(Todas)":
            df = df[df[col].astype(str) == d]
        return df

    def _populate_initial(self):
        df = self._base_df()
        if self.cols.get("regional"):
            vals = self._unique_sorted(df, self.cols["regional"])
            self._full_values["regional"] = vals
            self.combos["regional"]["values"] = vals
        for k in NIVEIS[1:]:
            self._full_values[k] = []
            self.combos[k]["values"] = []
        for k in NIVEIS:
            self.combos[k].set("")

    def _unique_sorted(self, df, col):
        if col is None or col not in df.columns:
            return []
        serie = df[col].dropna().astype(str)
        serie = serie[~serie.str.strip().isin(["", "-"])]
        out = serie.unique().tolist()
        try:
            out.sort(key=lambda x: (normalize(x), x))
        except Exception:
            out.sort()
        return out

    def _on_select(self, key):
        idx = NIVEIS.index(key)
        sub = self._filtered_df(up_to=idx + 1, ignore_tipo=True)
        for nxt in NIVEIS[idx + 1:]:
            col = self.cols.get(nxt)
            vals = self._unique_sorted(sub, col) if col else []
            self._full_values[nxt] = vals
            self.combos[nxt]["values"] = vals
            self.combos[nxt].set("")

    def _filtered_df(self, up_to=4, ignore_tipo=False):
        df = self._base_df()
        for k in NIVEIS[:up_to]:
            v = self.combos[k].get()
            col = self.cols.get(k)
            if v and col:
                df = df[df[col].astype(str) == v]

        if ignore_tipo:
            return df

        # filtra automaticamente pela coluna 'Tipo' de acordo com o nível mais
        # profundo escolhido — assim evitamos duplicar dados agregados
        nivel_profundo = None
        for k in NIVEIS:
            if self.combos[k].get():
                nivel_profundo = k
        tipo_col = self.cols.get("tipo")
        if tipo_col and nivel_profundo:
            alvo = NIVEL_TIPO[nivel_profundo]
            df = df[df[tipo_col].astype(str).str.upper() == alvo]
        return df

    # ----- consulta -----
    def query(self):
        if self.df is None:
            messagebox.showwarning("Aviso", "Carregue uma planilha primeiro.")
            return

        df = self._filtered_df(up_to=4).copy()

        hab = self.habilidade_var.get().strip()
        hab_col = self.cols.get("habilidade")
        if hab and hab_col:
            df = df[df[hab_col].astype(str).map(normalize) == normalize(hab)]

        # Ordenação garantida do código do aspecto quando for Produção Textual
        cod_col = self.cols.get("codigo_aspecto")
        if hab and "producao" in normalize(hab) and cod_col and cod_col in df.columns:
            df["__ordem"] = pd.to_numeric(
                df[cod_col].astype(str).str.extract(r"(\d+)", expand=False),
                errors="coerce",
            )
            df = df.sort_values("__ordem", kind="stable").drop(columns="__ordem")

        self._show_results(df)
        self.status_lbl.config(text=f"{len(df)} linha(s) encontrada(s).")

    def _ordered_visible_columns(self, df):
        """Mostra Categoria (habilidade), Código do aspecto, Descrição do aspecto,
        Nota Média e as colunas com porcentagem (%)."""
        all_cols = list(df.columns)
        prioridade = []
        for key in ("habilidade", "codigo_aspecto", "descricao_aspecto", "nota_media"):
            c = self.cols.get(key)
            if c and c in all_cols and c not in prioridade:
                prioridade.append(c)
        pct_cols = [
            c for c in all_cols
            if "%" in str(c) and c not in prioridade
        ]
        return prioridade + pct_cols

    @staticmethod
    def _is_percent_col(col_name):
        return "%" in str(col_name)

    @staticmethod
    def _format_percent(v):
        """Converte 0.38 -> '38%' (arredondado para inteiro)."""
        if pd.isna(v):
            return ""
        s = str(v).strip()
        if s in ("", "-"):
            return s
        try:
            num = float(str(v).replace(",", "."))
        except (TypeError, ValueError):
            return s
        # se já vier como 38 em vez de 0.38, mantém; senão, multiplica por 100
        if -1.0 <= num <= 1.0:
            num *= 100
        return f"{round(num)}%"

    @staticmethod
    def _format_nota(v):
        """Converte '9,37500000' -> '9,38' (2 casas decimais)."""
        if pd.isna(v):
            return ""
        s = str(v).strip()
        if s in ("", "-"):
            return s
        try:
            num = float(s.replace(",", "."))
        except (TypeError, ValueError):
            return s
        return f"{num:.2f}".replace(".", ",")

    def _show_results(self, df):
        for i in self.tree.get_children():
            self.tree.delete(i)

        if df.empty:
            self.tree["columns"] = ("msg",)
            self.tree.heading("msg", text="Resultado")
            self.tree.column("msg", width=600, anchor="w")
            self.tree.insert(
                "", "end",
                values=("Nenhum dado encontrado para os filtros selecionados.",),
            )
            return

        visible = self._ordered_visible_columns(df)
        nota_col = self.cols.get("nota_media")
        self.tree["columns"] = visible
        for c in visible:
            self.tree.heading(c, text=str(c))
            if self._is_percent_col(c):
                largura, anchor = 90, "center"
            elif c == nota_col:
                largura, anchor = 110, "center"
            elif any(w in normalize(c) for w in ("descri", "categoria")):
                largura, anchor = 240, "w"
            else:
                largura, anchor = 110, "w"
            self.tree.column(c, width=largura, anchor=anchor, stretch=False)

        for i, (_, row) in enumerate(df.iterrows()):
            vals = []
            for c in visible:
                v = row.get(c)
                if self._is_percent_col(c):
                    vals.append(self._format_percent(v))
                elif c == nota_col:
                    vals.append(self._format_nota(v))
                else:
                    vals.append("" if pd.isna(v) else str(v))
            tag = "odd" if i % 2 else "even"
            self.tree.insert("", "end", values=vals, tags=(tag,))

    def clear_filters(self):
        self.habilidade_var.set("")
        for k in NIVEIS:
            self.combos[k].set("")
        if self.df is not None:
            self._populate_initial()
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.status_lbl.config(text="")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
