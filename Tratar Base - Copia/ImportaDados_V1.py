import pandas as pd
from sqlalchemy import create_engine, VARCHAR

usuario = 'XXXXXX'
senha = 'XXXXXX'
servidor = '192.168.250.8,61433'
banco_de_dados = 'SDV_TESTE_IMPORTACAO'
trusted_connection = 'yes'

# Crie a string de conexão

if trusted_connection == 'yes':
    string_conexao = f'mssql+pyodbc://{servidor}/{banco_de_dados}?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes'
else:    
    string_conexao = f'mssql+pyodbc://{usuario}:{senha}@{servidor}/{banco_de_dados}?driver=ODBC+Driver+17+for+SQL+Server'

# Crie a engine de conexão
engine = create_engine(string_conexao, fast_executemany=True)

# Caminho do arquivo CSV ou Excel
arquivo = 'ARQ_AD_055_D_1427_20231120161037_000004002.csv'  # ou 'seu_arquivo.xlsx'

# Leitura do arquivo com codificação ANSI e especificação de cabeçalho

# Verifica a extensão do arquivo
if arquivo.endswith('.csv'):
    # Leitura do arquivo CSV com codificação ANSI e especificação de cabeçalho
    df = pd.read_csv(arquivo, encoding='ANSI', header=0, dtype=str, sep='|')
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

# Nome da tabela no banco de dados
nome_da_tabela = 'ARQ_AD_055_D_1427_20231120161037_000004002'

# Cria a tabela no banco de dados
df.to_sql(nome_da_tabela, engine, index=False, if_exists='append', dtype=tipos_de_dados)
