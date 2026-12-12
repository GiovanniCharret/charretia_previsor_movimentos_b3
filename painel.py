"""
A página de painel de cada destaque da v3: a regra da faixa extrema lida como classificador.

Por que este módulo existe: o usuário estuda `scikit-learn` e pediu, em 30/11/2026, uma coluna na
tabela da v3 que abre uma página por papel com quatro painéis — as nove médias contra o acaso, a
matriz de confusão, as métricas com a régua ao lado e a curva CAP.

O que ele NÃO faz, de propósito:

- **não mede nada.** As métricas e a faixa do acaso vêm do laboratório, um arquivo por papel em
  `estudo/painel/` (`robusta_ml.painel_classificacao`). A única conta de hoje é a posição do
  fechamento na história, que usa os escores que a tela já calculou;
- **não grava página para todos.** Só para os destaques do dia: a coluna "gráficos", que saiu em
  23/11/2026, pesava justamente por isso;
- **não derruba a publicação.** Sem o arquivo do papel, a linha sai com um traço.
"""

import json                                                 # o registro do laboratório
from pathlib import Path                                    # caminhos

import numpy as np                                          # interpolação do percentil

from publicacao import barra_de_abas                        # a navegação, igual à das outras páginas

# A pasta dos arquivos exportados pelo laboratório.
DIR_PAINEL = "estudo/painel"


def nome_da_pagina(ticker):
    """O nome do arquivo da página; usado na gravação e no link, para um não errar o outro (helper)."""
    return f"painel_{ticker}.html"


def link_painel(ticker):
    """O link da tabela da v3 para a página do papel, no desenho do link da planilha (helper)."""
    return (f"<a class='baixar compacto' href=\"{nome_da_pagina(ticker)}\" "
            f"title='painel de {ticker}'>painel →</a>")


def hoje_por_janela(escores, quantis, cortes):
    """
    Onde o fechamento de hoje está na história do papel, média por média.

    Por que existe: a tela baixa pouca história, e um percentil estimado nela sairia errado; os
    quantis da história inteira vêm do laboratório. Já "estar no extremo" usa o mesmo corte da
    tabela da v3, para a página e a tabela nunca discordarem.

    Entrada: escores (dicionário {janela: escore de hoje}), quantis (dicionário {janela em texto: 101
    quantis da história}), cortes (DataFrame do papel com janela, percentil e corte).
    Fase 1: descartar as janelas sem escore hoje ou sem quantis.
    Fase 2: o percentil, por interpolação entre os quantis.
    Fase 3: comparar com o corte mais largo, o de 5%.
    Saída: dicionário {janela em texto: percentil e se está no extremo}.
    """
    saida = {}
    for w, z in escores.items():
        # Fase 1: ausência continua ausência.
        if np.isnan(z) or str(w) not in quantis:
            continue
        # Fase 2: escore fora da história conhecida fica na ponta (0% ou 100%).
        pct = float(np.interp(z, quantis[str(w)], np.linspace(0, 1, len(quantis[str(w)]))))
        # Fase 3: o corte da tabela.
        c = cortes[(cortes["janela"] == int(w)) & np.isclose(cortes["percentil"], 0.05)]["corte"]
        saida[str(w)] = {"percentil": round(pct, 4),
                         "extremo": bool(len(c) and z <= float(c.iloc[0]))}
    # Saída: só as janelas com leitura hoje.
    return saida


def _tabela_de_abertura(registro, janela, horizonte, corte):
    """
    Qual tabela a página mostra ao abrir (helper).

    É a que levou o papel ao destaque; quando ela não foi medida, a primeira que existe.
    """
    def serve(chave):
        # A combinação precisa existir e ter o corte pedido.
        return str(corte) in registro["tabelas"].get(chave, {}).get("cortes", {})
    pedida = f"{horizonte}_{janela}"
    chave = pedida if serve(pedida) else next((k for k in registro["tabelas"] if serve(k)),
                                              next(iter(registro["tabelas"])))
    h, w = (int(v) for v in chave.split("_"))
    # O corte pedido pode não existir em tabela nenhuma; aí vale o primeiro da escolhida.
    cortes = registro["tabelas"][chave]["cortes"]
    return {"janela": w, "horizonte": h, "corte": str(corte) if str(corte) in cortes else next(iter(cortes))}


def monta_painel(template, registro, hoje, data_pregao, n_alerta=None, janela=None, horizonte=45,
                 corte=0.025):
    """
    Preenche o molde da página de um papel.

    Por que existe: separa a renderização do arquivo e da rede, para os testes a cobrirem.

    Entrada: template, registro (o arquivo do laboratório), hoje (saída de `hoje_por_janela`),
    data_pregao, n_alerta (contador da aba), janela, horizonte e corte em que a página abre.
    Fase 1: juntar ao registro o que é de hoje; os quantis já foram usados e não vão para a página.
    Fase 2: preencher os marcadores.
    Saída: string com o HTML completo.
    """
    # Fase 1: um objeto só, lido pela página.
    dados = {k: v for k, v in registro.items() if k != "quantis"}
    dados |= {"hoje": hoje, "pregao": data_pregao,
              "abre": _tabela_de_abertura(registro, janela, horizonte, corte)}
    # "</" encerraria o bloco de dados antes da hora se aparecesse dentro de um texto.
    bruto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    # Fase 2: os dados por último, para um marcador dentro deles não ser trocado.
    for marca, valor in (("ABAS", barra_de_abas("extremos", n_alerta)),
                         ("TICKER", registro["ticker"]), ("DATA_PREGAO", data_pregao),
                         ("DADOS", bruto)):
        template = template.replace("{{" + marca + "}}", valor)
    # Saída: a página pronta.
    return template


def grava_painel(raiz, dir_painel, saida, ticker, escores, cortes, data_pregao, n_alerta, janela,
                 horizonte, corte):
    """
    Grava a página de um papel, quando o laboratório já mediu o papel.

    Por que existe: o link da tabela só pode aparecer quando a página foi de fato gravada, e quem
    sabe disso é esta função.

    Entrada: raiz (pasta do molde), dir_painel (pasta dos arquivos do laboratório), saida, ticker,
    escores de hoje, cortes do papel, data_pregao, n_alerta, e a tabela em que a página abre.
    Fase 1: ler o arquivo do papel; ausente ou ilegível, não há página.
    Fase 2: montar e gravar.
    Saída: verdadeiro quando a página foi gravada.
    """
    # Fase 1: um papel sem arquivo não pode impedir a publicação dos outros.
    try:
        registro = json.loads((Path(dir_painel) / f"{ticker}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    # Fase 2: a página fica na raiz da pasta publicada, ao lado das outras.
    html = monta_painel((Path(raiz) / "template_painel.html").read_text(encoding="utf-8"), registro,
                        hoje_por_janela(escores, registro["quantis"], cortes), data_pregao, n_alerta,
                        janela, horizonte, corte)
    (Path(saida) / nome_da_pagina(ticker)).write_text(html, encoding="utf-8", newline="\n")
    return True
