import tkinter as tk
from tkinter import messagebox

import datetime

# Mapeamento de códigos de layout para layouts
layouts = {
'007':'DA',
'008':'DA',
'005':'DA',
'012':'DA',
'037':'DA',
'061':'DA',
'208':'DA',
'V08':'DA',
'207':'IT',
'213':'IT',
'022':'IT',
'001':'IT',
'002':'IT',
'003':'IT',
'004':'IT',
'009':'SU',
'011':'IN',
'059':'IN',
'076':'IN',
'204':'IN',
'V01':'IN',
'V02':'RE',
'P01':'RE',
'205':'RE',
'206':'RE',
'020':'RE',
'023':'RE',
'014':'RE',
'015':'RE',
'016':'RE',
'017':'RE',
'006':'CO',
'039':'CO',
'040':'CO',
'041':'CO',
'042':'CO',
'043':'CO',
'044':'CO',
'045':'CO',
'046':'CO',
'047':'CO',
'048':'CO',
'049':'CO',
'032':'CO',
'033':'CO',
'034':'CO',
'035':'CO',
'036':'CO',
'058':'CO',
'071':'CO',
'186':'CO',
'214':'CO',
'211':'CO',
'212':'CO',
'P03':'CO',
'087':'CO',
'075':'CO',
'183':'CO',
'177':'GP',
'V04':'GP',
'013':'GP',
'010':'SO',
'077':'SO',
'021':'SO',
'019':'SO',
'V05':'SO',
'V06':'SO',
'V07':'SO',
'V03':'SO',
'201':'SO',
'202':'SO',
'209':'ME',
'210':'ME',
'038':'ME',
'063':'ME',
'018':'ME',
'050':'FO',
'051':'FO',
'052':'FO',
'053':'FO',
'060':'FO',
'100':'FO',
'101':'FO',
'102':'FO',
'103':'FO',
'112':'AD',
'113':'AD',
'114':'AD',
'091':'AD',
'093':'AD',
'094':'AD',
'095':'AD',
'096':'AD',
'097':'AD',
'146':'AD',
'147':'AD',
'148':'AD',
'151':'AD',
'152':'AD',
'153':'AD',
'156':'AD',
'157':'AD',
'160':'AD',
'161':'AD',
'162':'AD',
'163':'AD',
'164':'AD',
'165':'AD',
'166':'AD',
'168':'AD',
'169':'AD',
'170':'AD',
'173':'AD',
'175':'AD',
'200':'AD',
'990':'AD',
'057':'AD',
'064':'AD',
'065':'AD',
'066':'AD',
'067':'AD',
'068':'AD',
'072':'AD',
'073':'AD',
'074':'AD',
'078':'AD',
'079':'AD',
'080':'AD',
'081':'AD',
'082':'AD',
'083':'AD',
'084':'AD',
'085':'AD',
'086':'AD',
'054':'AD',
'055':'AD',
'069':'US',
'062':'US',
'P04':'US',
'P05':'US',
'P06':'US',
'203':'US',
'P02':'US',
'184':'US',
'185':'US',
'118':'CE',
'056':'AC'
}

class GeradorNomeArquivoApp:
    def __init__(self, master):
        self.master = master
        self.master.title("Nome de Arquivo")

        # Variáveis para armazenar os valores dos inputs
        self.codigo_layout_var = tk.StringVar()
        self.identificador_var = tk.StringVar()
        self.sequencial_var = tk.StringVar()
        self.contador_var = tk.StringVar()

        # Label e Entry para o código de layout
        tk.Label(self.master, text="Código de Layout:",bg="#2b2b2b", fg="white").grid(row=0, column=0, padx=10, pady=10)
        tk.Entry(self.master, textvariable=self.codigo_layout_var).grid(row=0, column=1, padx=10, pady=10)

        # Label e Entry para o identificador
        tk.Label(self.master, text="Identificador (I/E/U/A):",bg="#2b2b2b", fg="white").grid(row=1, column=0, padx=10, pady=10)
        tk.Entry(self.master, textvariable=self.identificador_var).grid(row=1, column=1, padx=10, pady=10)

        # Label e Entry para o subprograma
        tk.Label(self.master, text="Subprograma:",bg="#2b2b2b", fg="white").grid(row=2, column=0, padx=10, pady=10)
        tk.Entry(self.master, textvariable=self.sequencial_var).grid(row=2, column=1, padx=10, pady=10)

        # Label e Entry para o contador
        tk.Label(self.master, text="Quantitativo:",bg="#2b2b2b", fg="white").grid(row=3, column=0, padx=10, pady=10)
        tk.Entry(self.master, textvariable=self.contador_var).grid(row=3, column=1, padx=10, pady=10)

        # Botão para gerar o nome do arquivo
        tk.Button(self.master, text="Gerar Nome do Arquivo",bg="#2b2b2b", fg="white", command=self.gerar_nome_arquivo).grid(row=4, column=0, columnspan=2, pady=10)

    def obter_layout_por_codigo(self, codigo_layout):
        # Procura o layout associado ao código fornecido
        for codigo, layout in layouts.items():
            if codigo_layout == codigo or codigo_layout in codigo.split(','):
                return layout
        return 'LayoutDesconhecido'

    def gerar_nome_arquivo(self):
        # Obter os valores dos inputs
        codigo_layout = self.codigo_layout_var.get()
        identificador = self.identificador_var.get().upper()
        sequencial = self.sequencial_var.get()
        contador = self.contador_var.get().zfill(9)

        # Obter o layout associado ao código fornecido
        layout = self.obter_layout_por_codigo(codigo_layout)

        # Verificar se o layout é conhecido
        if layout == 'LayoutDesconhecido':
            messagebox.showerror("Erro", f"Layout desconhecido para o código '{codigo_layout}'.")
            return None

        # Obter a data e hora atuais
        data_hora = datetime.datetime.now().strftime("%Y%m%d%H%M%S")

        # Construir o nome do arquivo
        nome_arquivo = f"ARQ_{layout}_{codigo_layout}_{identificador}_{sequencial}_{data_hora}_{contador}.csv"

        # Adiciona uma interface gráfica
        resultado_window = tk.Toplevel(self.master)
        resultado_window.title("Nome do Arquivo Gerado")

        # Exibe o nome do arquivo na interface gráfica
        tk.Label(resultado_window, text=f"Nome do Arquivo: {nome_arquivo}",bg="#2b2b2b", fg="white").pack(padx=10, pady=10)

        # Botão para copiar o nome do arquivo
        tk.Button(resultado_window, text="Copiar Nome do Arquivo", command=lambda: self.copiar_nome_arquivo(nome_arquivo)).pack(pady=10)

        # Centraliza a janela
        resultado_window.update_idletasks()
        width = resultado_window.winfo_width()
        height = resultado_window.winfo_height()
        x = (resultado_window.winfo_screenwidth() // 2) - (width // 2)
        y = (resultado_window.winfo_screenheight() // 2) - (height // 2)
        resultado_window.geometry(f"+{x}+{y}")

    def copiar_nome_arquivo(self, nome_arquivo):
        self.master.clipboard_clear()
        self.master.clipboard_append(nome_arquivo)
        self.master.update()
        messagebox.showinfo("Copiado", "Nome do arquivo copiado para a área de transferência.")

if __name__ == "__main__":
    root = tk.Tk()
    app = GeradorNomeArquivoApp(root)

    # Alterar o tema para uma versão escura
    root.configure(bg="#2b2b2b")
    root.option_add("*Background", "#2b2b2b")
    root.option_add("*Foreground", "white")

    # Centraliza a janela principal
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f"+{x}+{y}")

    root.mainloop()
    