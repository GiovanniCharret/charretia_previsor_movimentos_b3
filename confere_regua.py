"""
Confere a régua da v3 recém-medida antes de a tela usá-la.

Por que este módulo existe: desde 30/11/2026 o GitHub mede a régua (cortes e frequências) todo dia,
com o código do laboratório. O provedor de dados falha em papéis avulsos e às vezes em muitos; uma
régua com buracos faria papel sumir da tela sem aviso. Recusada a régua nova, o fluxo de publicação
volta para a que está no repositório, e a página mostra a data dela.

Uso, no fluxo de publicação:

    python confere_regua.py PASTA_DA_REGUA_ANTERIOR        # sai com erro quando a nova não serve
"""

import sys                                                  # pasta pela linha de comando
from pathlib import Path                                    # caminhos

import pandas as pd                                         # as tabelas

# As três tabelas que a tela lê; todas precisam estar inteiras.
ARQUIVOS = ("faixa_extrema_cortes.csv", "faixa_extrema_medidas.csv", "faixa_extrema_por_janela.csv")

# Quanto da lista anterior a nova precisa cobrir. Deixa um ou outro papel falhar no download.
COBERTURA_MINIMA = 0.95


def motivo_da_recusa(nova, antiga):
    """
    Por que a régua nova não serve, ou texto vazio quando serve.

    Por que existe: separa a regra da linha de comando, para os testes a cobrirem sem rede.

    Entrada: nova e antiga (pastas com as três tabelas).
    Fase 1: cada tabela nova precisa abrir e ter as colunas da antiga.
    Fase 2: ela precisa cobrir quase todos os papéis da antiga.
    Saída: string com o motivo, vazia quando está tudo certo.
    """
    for arquivo in ARQUIVOS:
        # Fase 1: ausente, vazia ou com outro formato.
        try:
            n = pd.read_csv(Path(nova) / arquivo)
        except (OSError, ValueError) as erro:
            return f"{arquivo}: não abre ({erro})"
        a = pd.read_csv(Path(antiga) / arquivo)
        if list(n.columns) != list(a.columns):
            return f"{arquivo}: as colunas mudaram"
        # Fase 2: papéis da régua anterior que continuam na nova.
        antes = set(a["ticker"])
        mantidos = len(antes & set(n["ticker"]))
        if mantidos < COBERTURA_MINIMA * len(antes):
            return f"{arquivo}: só {mantidos} de {len(antes)} papéis da régua anterior"
    # Saída: sem motivo para recusar.
    return ""


if __name__ == "__main__":
    motivo = motivo_da_recusa(Path(__file__).resolve().parent / "estudo", sys.argv[1])
    if motivo:
        raise SystemExit(f"régua recusada — {motivo}")
    print("régua conferida")
