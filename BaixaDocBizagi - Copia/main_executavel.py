import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
import os
import sys
import threading
from datetime import datetime
from playwright.sync_api import sync_playwright

# --- Lógica de Automação ---

def processar_download(page, documento, label_aba, log_func, diretorio_salvamento):
    try:
        page.get_by_role("link", name=label_aba, exact=True).click()
        page.wait_for_timeout(600) 

        # Ajuste para P12 ou outros documentos
        if documento == 'P12':
            div = page.locator("tr").filter(has=page.locator(f"div[data-render-xpath*='{documento}']")).first
        else: 
            div = page.locator("div.bz-form-old-item").filter(has=page.locator(f"label:text-is('{documento}')"))
        
        if not div.is_visible() or div.count() == 0:
            return False
        
        itens = div.locator("li[data-id]").all()
        maior_id = -1
        elemento_clique = None

        for item in itens:
            current_id = int(item.get_attribute("data-id") or -1)
            if current_id > maior_id:
                maior_id = current_id
                elemento_clique = item.locator("a.bz-file-name")

        if elemento_clique:
            elemento_clique.scroll_into_view_if_needed()
            with page.expect_download(timeout=8000) as download_info:
                elemento_clique.click()
            
            download = download_info.value
            nome = download.suggested_filename
            if not nome.lower().endswith('.pdf'): nome += ".pdf"
            
            caminho_final = os.path.join(diretorio_salvamento, nome)
            download.save_as(caminho_final)
            
            log_func(f"OK: [{label_aba}] {documento} baixado!")
            return True
    except Exception:
        pass
    return False

def _launch_browser(p, log_func):
    """Tenta Chrome do sistema; se nao achar, cai pra Edge (sempre presente no Windows)."""
    try:
        return p.chromium.launch(headless=True, slow_mo=200, channel='chrome')
    except Exception as exc_chrome:
        log_func(f"AVISO: Chrome nao encontrado ({exc_chrome}). Tentando Edge...")
        try:
            return p.chromium.launch(headless=True, slow_mo=200, channel='msedge')
        except Exception as exc_edge:
            raise RuntimeError(
                "Nenhum navegador suportado encontrado. Instale o Chrome ou o Edge.\n"
                f"Chrome: {exc_chrome}\nEdge: {exc_edge}"
            ) from exc_edge


def iniciar_automacao(lista_projetos, lista_documentos, log_func, final_func, diretorio_salvamento):
    try:
        with sync_playwright() as p:
            log_func("START: Iniciando...")
            browser = _launch_browser(p, log_func)
            page = browser.new_page()
            
            # --- LOGIN ÚNICO ---
            log_func("AUTH: Autenticando...")
            page.goto('https://pesquisaavaliacao-caed.bizagi.com')
            page.fill('input[name="username"]', 'oped')
            page.fill('input[name="password"]', 'Oped@2026')
            page.click('button[type="button"]')
            page.wait_for_load_state("networkidle")

            # --- LOOP DE PROJETOS ---
            for cd_projeto in lista_projetos:
                cd_projeto = cd_projeto.strip()
                if not cd_projeto: continue

                log_func(f"BUSCA: Iniciando Projeto {cd_projeto}...")
                
                try:
                    # Tenta ir para a home de forma limpa
                    page.goto('https://pesquisaavaliacao-caed.bizagi.com', wait_until="domcontentloaded", timeout=10000)
                except:
                    # Se o goto falhar por ser "abortado", geralmente é porque já estamos lá
                    pass
                
                # Aguarda o menu carregar para garantir que o login persiste
                page.wait_for_selector('li[id="menuListQueries"]', timeout=10000)
                page.click('li[id="menuListQueries"]')
                page.locator('span', has_text="Aplicação").click()
                page.locator('span', has_text="Consulta Subprograma").click()
                
                page.fill('input[class="ui-bizagi-render-numeric"]', cd_projeto)
                page.click('button[id="submit-for-search"]')
                page.wait_for_timeout(1000)
                
                linha = page.locator("tr").filter(has=page.locator("span", has_text=str(cd_projeto))).first
                if not linha.is_visible():
                    log_func(f"AVISO: Projeto {cd_projeto} não encontrado. Pulando...")
                    continue

                linha.locator('i[title="Visualizar Resumo"]').click()
                page.locator('label', has_text="Documentação").click()
                page.wait_for_load_state("networkidle")

                for doc in lista_documentos:
                    log_func(f"WORK: [{cd_projeto}] Baixando {doc}...")
                    # Tenta em ambas as abas
                    if not processar_download(page, doc, "EP's", log_func, diretorio_salvamento):
                        if not processar_download(page, doc, "P's", log_func, diretorio_salvamento):
                            log_func(f"AVISO: {doc} não localizado para o projeto {cd_projeto}.")

                log_func(f"DONE: Projeto {cd_projeto} finalizado.")
                log_func("---") 

            log_func("FINISH: Todos os projetos processados!")
            browser.close()
    except Exception as e:
        log_func(f"CRÍTICO: {e}")
    finally:
        final_func()

# --- Interface Gráfica ---

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Caed Bizagi Downloader")
        self.geometry("650x850")
        ctk.set_appearance_mode("dark")
        self.animando = False
        
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(pady=(30, 10), padx=40, fill="x")
        
        self.main_label = ctk.CTkLabel(self.header_frame, text="BIZAGI DOWNLOADER", font=("Segoe UI", 28, "bold"), text_color="#3B8ED0")
        self.main_label.pack(side="left")
        
        self.status_indicator = ctk.CTkLabel(self.header_frame, text="● Sistema Pronto", text_color="#00FF7F", font=("Segoe UI", 12))
        self.status_indicator.pack(side="right", pady=(10,0))

        # CARD CONFIGURAÇÕES
        self.card_config = ctk.CTkFrame(self, corner_radius=20, border_width=1, border_color="#333333")
        self.card_config.pack(pady=10, padx=40, fill="x")
        
        ctk.CTkLabel(self.card_config, text="CONFIGURAÇÕES", font=("Segoe UI", 13, "bold"), text_color="#AAAAAA").pack(pady=(15, 5), padx=20, anchor="w")

        self.inner_config = ctk.CTkFrame(self.card_config, fg_color="transparent")
        self.inner_config.pack(pady=(0, 20), padx=20, fill="x")

        # Placeholder atualizado para indicar múltiplos códigos
        self.entry_proj = ctk.CTkEntry(self.inner_config, placeholder_text="Códigos dos Projetos (Ex: 2213,2264,2218)", height=45, corner_radius=10)
        self.entry_proj.pack(fill="x", pady=5)

        self.dir_row = ctk.CTkFrame(self.inner_config, fg_color="transparent")
        self.dir_row.pack(fill="x", pady=5)
        self.entry_dir = ctk.CTkEntry(self.dir_row, height=45, corner_radius=10)
        self.entry_dir.pack(side="left", fill="x", expand=True)
        self.entry_dir.insert(0, os.path.join(os.path.expanduser("~"), "Downloads"))

        self.btn_browse = ctk.CTkButton(self.dir_row, text="Pasta", width=80, height=45, corner_radius=10, command=self.escolher_pasta)
        self.btn_browse.pack(side="right", padx=(10, 0))

        # CARD DOCUMENTOS
        self.card_docs = ctk.CTkFrame(self, corner_radius=20, border_width=1, border_color="#333333")
        self.card_docs.pack(pady=10, padx=40, fill="x")
        self.grid_frame = ctk.CTkFrame(self.card_docs, fg_color="transparent")
        self.grid_frame.pack(pady=20, padx=20, fill="x")
        self.grid_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.lista_nomes = ["EP01", "EP02", "EP03", "EP04", "EP05", "P08", "P11", "P12", "P13"]
        self.check_vars = {}
        for i, nome in enumerate(self.lista_nomes):
            var = ctk.BooleanVar(value=False)
            self.check_vars[nome] = var
            cb = ctk.CTkCheckBox(self.grid_frame, text=nome, variable=var, font=("Segoe UI", 12))
            cb.grid(row=i // 3, column=i % 3, padx=10, pady=8, sticky="w")

        self.btn_run = ctk.CTkButton(self, text="INICIAR DOWNLOADS", command=self.start_thread, height=55, corner_radius=15, font=("Segoe UI", 16, "bold"), fg_color="#3B8ED0")
        self.btn_run.pack(pady=20, padx=40, fill="x")

        self.log_view = ctk.CTkTextbox(self, height=200, corner_radius=15, fg_color="#0D0D0D", font=("Consolas", 12))
        self.log_view.pack(pady=(0, 20), padx=40, fill="both", expand=True)
        self.log_view.configure(state="disabled")

        self.log_view._textbox.tag_config("success", foreground="#00FF7F")
        self.log_view._textbox.tag_config("error", foreground="#FF5555")
        self.log_view._textbox.tag_config("warning", foreground="#FFF200")
        self.log_view._textbox.tag_config("info", foreground="#55CCFF")
        self.log_view._textbox.tag_config("timestamp", foreground="#777777")

    def escolher_pasta(self):
        caminho = ctk.filedialog.askdirectory()
        if caminho:
            self.entry_dir.delete(0, "end")
            self.entry_dir.insert(0, caminho)

    def write_log(self, message):
        self.log_view.configure(state="normal")
        ts = datetime.now().strftime("%H:%M:%S ")
        self.log_view._textbox.insert("end", ts, "timestamp")
        tag = "info"
        if "OK" in message: tag = "success"
        elif "ERRO" in message or "CRÍTICO" in message: tag = "error"
        elif "AVISO" in message or "WORK" in message or "---" in message: tag = "warning"
        self.log_view._textbox.insert("end", message + "\n", tag)
        self.log_view.see("end")
        self.log_view.configure(state="disabled")
        
    def animar_status(self):
        if self.animando:
            # Pega a cor atual e alterna
            cor_atual = self.status_indicator.cget("text_color")
            nova_cor = "#333333" if cor_atual == "#FFF200" else "#FFF200"
            self.status_indicator.configure(text_color=nova_cor)
            
            # Agenda a próxima troca para daqui a 500ms (meio segundo)
            self.after(500, self.animar_status)

    def unlock_ui(self):
        self.animando = False # Para o loop do after
        self.btn_run.configure(state="normal", text="INICIAR DOWNLOADS", fg_color="#3B8ED0")
        self.status_indicator.configure(text="● Sistema Pronto", text_color="#00FF7F")

    def start_thread(self):
        # Transforma a string de entrada (2213, 2264) em uma lista real de strings
        raw_proj = self.entry_proj.get().strip()
        if not raw_proj: return
        
        lista_projetos = [p.strip() for p in raw_proj.split(",") if p.strip()]
        diretorio = self.entry_dir.get().strip()
        docs = [n for n, v in self.check_vars.items() if v.get()]

        if not docs or not os.path.exists(diretorio):
            self.write_log("AVISO: Selecione documentos e uma pasta válida.")
            return

        self.animando = True
        self.status_indicator.configure(text="● Trabalhando", text_color="#FFF200")
        self.animar_status()
        
        self.write_log(f"START: Projetos selecionados")
        
        t = threading.Thread(target=iniciar_automacao, args=(lista_projetos, docs, self.write_log, self.unlock_ui, diretorio))
        t.daemon = True
        t.start()

if __name__ == "__main__":
    app = App()
    app.mainloop()