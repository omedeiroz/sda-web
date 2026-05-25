import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import pyodbc
from sqlalchemy import create_engine, VARCHAR

def escolher_arquivo():
    arquivo = filedialog.askopenfilename()
    entry_arquivo.delete(0, tk.END)
    entry_arquivo.insert(0, arquivo)

def obter_dados():
    try:
        servidor = combo_servidor.get()
        banco_de_dados = combo_banco.get()
        trusted_connection = var_autenticacao.get()
        arquivo = entry_arquivo.get()
        delimitador = entry_delimitador.get()
        nome_da_tabela = entry_tabela.get()

        # Crie a string de conexão
        if trusted_connection == 'yes':
            string_conexao = f'mssql+pyodbc://{servidor}/{banco_de_dados}?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes'
        else:
            usuario = entry_usuario.get()
            senha = entry_senha.get()
            string_conexao = f'mssql+pyodbc://{usuario}:{senha}@{servidor}/{banco_de_dados}?driver=ODBC+Driver+17+for+SQL+Server'

        # Crie a engine de conexão
        engine = create_engine(string_conexao, fast_executemany=True)

        # Verifica a extensão do arquivo
        if arquivo.endswith('.csv'):
            # Leitura do arquivo CSV com codificação ANSI e especificação de cabeçalho
            df = pd.read_csv(arquivo, encoding='ANSI', header=0, dtype=str, sep=delimitador)
        elif arquivo.endswith('.xlsx'):
            # Leitura do arquivo Excel
            df = pd.read_excel(arquivo, header=0, dtype=str)
        else:
            # Adicione aqui o tratamento para outros tipos de arquivos, se necessário
            raise ValueError("Formato de arquivo não suportado")

        # Análise das colunas e decisão do tipo de dados
        tamanhos_maximos = df.applymap(lambda x: len(str(x))).max()

        # Define o tipo de dados para todas as colunas como VARCHAR com o tamanho máximo adequado
        tipos_de_dados = {coluna: VARCHAR(tamanho_maximo) for coluna, tamanho_maximo in tamanhos_maximos.items()}

        # Cria a tabela no banco de dados
        df.to_sql(nome_da_tabela, engine, index=False, if_exists='append', dtype=tipos_de_dados)

        messagebox.showinfo("Sucesso", "Arquivo importado com sucesso!")

    except Exception as e:
        messagebox.showerror("Erro", f"Ocorreu um erro: {str(e)}")

# Criar a janela principal
root = tk.Tk()
root.title("Importação de Dados")

# Alterar o tema para uma versão escura
root.configure(bg="#2b2b2b")
root.option_add("*Background", "#2b2b2b")
root.option_add("*Foreground", "white")

# Servidor
label_servidor = tk.Label(root, text="Servidor:", bg="#2b2b2b", fg="white")
label_servidor.grid(row=0, column=0, padx=10, pady=5)
combo_servidor = ttk.Combobox(root, values=["192.168.250.8,61433"])
combo_servidor.grid(row=0, column=1, padx=10, pady=5)
combo_servidor.current(0)

# Banco de Dados
label_banco = tk.Label(root, text="Banco de Dados:", bg="#2b2b2b", fg="white")
label_banco.grid(row=1, column=0, padx=10, pady=5)
combo_banco = ttk.Combobox(root, values=["SDV_TESTE_IMPORTACAO"])
combo_banco.grid(row=1, column=1, padx=10, pady=5)
combo_banco.current(0)

# Autenticação do Windows
label_autenticacao = tk.Label(root, text="Autenticação do Windows:", bg="#2b2b2b", fg="white")
label_autenticacao.grid(row=2, column=0, padx=10, pady=5)
var_autenticacao = tk.StringVar()
check_autenticacao = tk.Checkbutton(root, text="Sim", variable=var_autenticacao, onvalue='yes', offvalue='no')
check_autenticacao.grid(row=2, column=1, padx=10, pady=5)
var_autenticacao.set('yes')

# Usuário (se não for autenticação do Windows)
label_usuario = tk.Label(root, text="Usuário:", bg="#2b2b2b", fg="white")
label_usuario.grid(row=3, column=0, padx=10, pady=5)
entry_usuario = tk.Entry(root, bg="#464646", fg="white")
entry_usuario.grid(row=3, column=1, padx=10, pady=5)

# Senha (se não for autenticação do Windows)
label_senha = tk.Label(root, text="Senha:", bg="#2b2b2b", fg="white")
label_senha.grid(row=4, column=0, padx=10, pady=5)
entry_senha = tk.Entry(root, show="*", bg="#464646", fg="white")
entry_senha.grid(row=4, column=1, padx=10, pady=5)

# Arquivo
label_arquivo = tk.Label(root, text="Arquivo:", bg="#2b2b2b", fg="white")
label_arquivo.grid(row=5, column=0, padx=10, pady=5)
entry_arquivo = tk.Entry(root, bg="#464646", fg="white")
entry_arquivo.grid(row=5, column=1, padx=10, pady=5)
btn_escolher_arquivo = tk.Button(root, text="Escolher Arquivo", command=escolher_arquivo, bg="#464646", fg="white")
btn_escolher_arquivo.grid(row=5, column=2, padx=10, pady=5)

# Delimitador (para arquivo .csv)
label_delimitador = tk.Label(root, text="Delimitador (para .csv):", bg="#2b2b2b", fg="white")
label_delimitador.grid(row=6, column=0, padx=10, pady=5)
entry_delimitador = tk.Entry(root, bg="#464646", fg="white")
entry_delimitador.grid(row=6, column=1, padx=10, pady=5)

# Nome da Tabela
label_tabela = tk.Label(root, text="Nome da Tabela:", bg="#2b2b2b", fg="white")
label_tabela.grid(row=7, column=0, padx=10, pady=5)
entry_tabela = tk.Entry(root, bg="#464646", fg="white")
entry_tabela.grid(row=7, column=1, padx=10, pady=5)

# Botão de Importar
btn_importar = tk.Button(root, text="Importar Dados", command=obter_dados, bg="#464646", fg="white")
btn_importar.grid(row=8, column=1, columnspan=1, pady=10)

# Obter as dimensões da tela
largura_tela = root.winfo_screenwidth()
altura_tela = root.winfo_screenheight()

# Obter as dimensões da janela
largura_janela = 450  # Substitua pelo tamanho desejado
altura_janela = 300   # Substitua pelo tamanho desejado

# Calcular as coordenadas para centralizar a janela
x = (largura_tela - largura_janela) // 2
y = (altura_tela - altura_janela) // 2

# Configurar as dimensões e a posição da janela
root.geometry(f"{largura_janela}x{altura_janela}+{x}+{y}")

# Iniciar a aplicação
root.mainloop()
