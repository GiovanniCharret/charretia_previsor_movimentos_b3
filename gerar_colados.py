"""
Tela da v6: o papel colado ao setor que caiu sozinho. Subpágina da faixa extrema, aberta pela marca
"caiu sozinho" da v3.2 e gravada por `gerar_extremos.py`, todo dia, com os preços que ele já baixou.

Por que este módulo existe: no laboratório (13/12/2026, `planning/PLAN.md` de lá, "o colado que se
descolou, sem classes irmãs", e de novo com os grupos do usuário na lista pro, "o colado que caiu sozinho,
grupos do usuário e lista pro"), o papel do terço mais correlacionado com o próprio grupo que chegou ao
corte de 2,5% da v3 enquanto o setor NÃO estava no fundo estava mais baixo 45 pregões depois em 68%
dos dias (num dia qualquer, 49%), valor-p 0,005. A hipótese nasceu na lista antiga e se apoia em 19
episódios. A v3 só marca a linha; esta tela explica o que a marca quer dizer, mostra desde quando o
papel cai sozinho e quem é acompanhado — e por que tantos setores ficam de fora.

O que ela NÃO faz, de propósito: não recalcula correlação nem corte (vêm do laboratório, em
`estudo/colados_v32.csv` e `estudo/colados_correlacoes.csv`); não mostra histórico por papel (de 8 a
28 dias, um ou dois episódios: ruído que contradizia o número do grupo); não trata a duração como
regra (o corte de dias nasceria dos mesmos 19 episódios).
"""

import numpy as np                                          # NaN e contas
import pandas as pd                                         # séries e tabelas

ARQUIVO_CORRELACOES = "estudo/colados_correlacoes.csv"      # todos os papéis, colados ou não


def escore_serie(close, janela, vol_lag):
    """
    O escore da v3 dia a dia: distância à média móvel dividida pelo desvio-padrão móvel dela.

    Por que existe: `escores_de_hoje` devolve só o último valor; para saber desde quando o papel cai
    sozinho é preciso a série. A conta é a mesma — um teste compara os dois no último dia.

    Entrada: close (Series de fechamento ou de nível do índice), janela, vol_lag.
    Saída: Series do escore.
    """
    # A distância relativa à média, e depois em unidades da dispersão recente dela.
    dist = close / close.rolling(janela).mean() - 1
    return dist / dist.rolling(vol_lag).std()


def dias_seguidos(close, indice, janelas, cortes_papel, cortes_setor, vol_lag):
    """
    Há quantos pregões seguidos, até hoje, o papel cai sozinho, e desde que dia.

    Por que existe: no laboratório, os episódios curtos subiram depois e os longos caíram. Não é
    regra, mas é a informação que mais ajuda a ler a linha.

    Entrada: close (fechamento do papel), indice (nível do índice das pares), janelas (as médias em
    que o papel cai sozinho hoje), cortes_papel ({janela: corte de 2,5%}), cortes_setor ({janela:
    corte de 30% do índice}), vol_lag.
    Fase 1: por média, a regra dia a dia (papel no corte e setor fora do fundo).
    Fase 2: o comprimento da sequência que termina hoje; vale a média em que ela é mais longa.
    Saída: tupla (pregões, data de início em AAAA-MM-DD); (0, "") quando a regra não vale hoje.
    """
    melhor, desde = 0, ""
    for w in janelas:
        # Fase 1: as duas condições no mesmo calendário.
        z = escore_serie(close, w, vol_lag)
        zs = escore_serie(indice, w, vol_lag).reindex(z.index)
        regra = ((z <= cortes_papel[w]) & (zs > cortes_setor[w])).to_numpy()
        # Fase 2: quantos verdadeiros seguidos no fim.
        n = len(regra) if regra.all() else int(np.argmin(regra[::-1]))
        if n > melhor:
            melhor, desde = n, str(z.index[-n].date())
    return melhor, desde


def _data_br(iso):
    """AAAA-MM-DD para DD/MM/AAAA (helper)."""
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso else "—"


def _tabela_html(linhas, planilhas):
    """A tabela do dia, uma linha por papel, mais tempo caindo sozinho primeiro (helper)."""
    if not linhas:
        return ("<div class='quadro'><table><tbody><tr><td class='esq'><span class='posicao'>nenhum "
                "papel colado ao setor caiu sozinho hoje</span></td></tr></tbody></table></div>")
    corpo = ""
    for r in sorted(linhas, key=lambda r: (-r["pregoes"], r["ticker"])):
        arq = planilhas.get(r["ticker"])
        # O link só aparece quando a planilha foi de fato gravada.
        dados = (f"<a class='baixar compacto' download href='dados/{arq}' "
                 f"title='planilha de estudo de {r['ticker']}'>↓ xlsx</a>" if arq
                 else "<span class='posicao'>—</span>")
        pl = "pregões" if r["pregoes"] > 1 else "pregão"
        corr = f"{r['correlacao']:.2f}".replace(".", ",")
        corpo += (f"<tr id='{r['ticker']}'><td class='esq papel'>{r['ticker']}</td>"
                  f"<td class='esq'>{r['setor']}</td>"
                  f"<td>{corr}</td>"
                  f"<td class='esq'>{r['janelas']}</td>"
                  f"<td class='esq'><b>{_data_br(r['desde'])}</b> "
                  f"<span class='posicao'>({r['pregoes']} {pl})</span></td>"
                  f"<td class='esq'>{dados}</td></tr>")
    return ("<div class='quadro'><table><thead><tr>"
            "<th class='esq'>papel</th><th class='esq'>setor</th>"
            "<th>colado ao setor <span class='sub2'>(correlação)</span></th>"
            "<th class='esq'>janela <span class='sub2'>(faixa de janelas)</span></th>"
            "<th class='esq'>caindo sozinho desde</th>"
            "<th class='esq'>dados</th>"
            f"</tr></thead><tbody>{corpo}</tbody></table></div>")


def _acompanhados_html(correlacoes):
    """Todos os setores da lista, com quem é acompanhado em negrito e o motivo de quem fica de fora (helper)."""
    com = correlacoes[correlacoes["correlacao"].notna()]
    colado = com["colado"].astype(bool)
    corte = com.loc[colado, "correlacao"].min() if colado.any() else np.nan
    itens = ""
    # Setores com índice: do que tem mais papéis acompanhados para o que tem menos.
    ordem = colado.groupby(com["setor"]).sum().sort_values(ascending=False, kind="stable").index
    for s in ordem:
        g = com[com["setor"] == s].sort_values("correlacao", ascending=False)
        n = int(g["colado"].astype(bool).sum())
        nomes = ", ".join(
            (f"<b>{t}</b>" if col else t) + " <span class='posicao'>" + f"{v:.2f}".replace(".", ",") + "</span>"
            for t, v, col in zip(g["ticker"], g["correlacao"], g["colado"].astype(bool)))
        itens += (f"<div class='verbete'><dt>{s}<br><span class='posicao'>{n} de {len(g)} "
                  f"acompanhado{'s' if n != 1 else ''}</span></dt><dd>{nomes}</dd></div>")
    # Os papéis sem índice de setor, com o motivo.
    sem = correlacoes[correlacoes["correlacao"].isna()]
    if len(sem):
        # Cada setor com os seus papéis, para nenhum papel da lista sumir da página.
        setores = "; ".join(f"{st_}: " + ", ".join(sorted(g["ticker"]))
                            for st_, g in sorted(sem.groupby("setor"), key=lambda x: x[0]))
        itens += (f"<div class='verbete'><dt>sem índice de setor<br><span class='posicao'>{len(sem)} "
                  f"papéis</span></dt><dd>Grupos com menos de três empresas com dados: "
                  f"não há outras empresas bastantes para formar o índice. {setores}.</dd></div>")
    corte_txt = f"{corte:.2f}".replace(".", ",") if not np.isnan(corte) else "—"
    intro = (f"<p class='sub'>A regra testada acompanha só o <b>terço da lista mais colado ao próprio "
             f"setor</b>: correlação de <b>{corte_txt} ou mais</b> — {int(colado.sum())} dos {len(com)} "
             f"papéis que têm índice de grupo (os grupos são os da lista do usuário, por negócio). Em grupos onde cada empresa anda por conta própria, quase "
             f"ninguém passa desse corte: nas <b>elétricas</b>, cada uma tem a sua concessão e o seu risco "
             f"regulatório; no <b>petróleo</b>, Petrobras, distribuidoras e produtoras independentes "
             f"respondem a coisas diferentes; no <b>varejo</b>, cada rede tem o seu público. Nesses "
             f"setores, um papel cair sem os outros é o normal, e não diz nada. O corte é da lista "
             f"inteira, e não de cada setor, porque foi assim que a regra foi testada; mudar isso pede um "
             f"teste novo. Em negrito, quem é acompanhado; ao lado, a correlação de cada papel.</p>")
    return intro + "<dl>" + itens + "</dl>"


def monta_pagina(template, linhas, correlacoes, data_pregao, abas, planilhas=None):
    """
    Preenche o template da v6.

    Por que existe: separa a renderização do cálculo, para os testes cobrirem a página sem rede.

    Entrada: template, linhas (um dicionário por papel que caiu sozinho hoje: ticker, setor,
    correlacao, janelas — as médias do corte de 2,5%, escritas como na v3 —, desde, pregoes), correlacoes (todos os papéis da lista: ticker, setor,
    correlacao, colado), data_pregao, abas (a barra do site), planilhas ({papel: arquivo}).
    Fase 1: o título do dia.
    Fase 2: a tabela e a lista de acompanhados.
    Fase 3: os marcadores.
    Saída: string com o HTML completo.
    """
    planilhas = planilhas or {}
    # Fase 1: o dia vazio é o caso comum, e é dito com todas as letras.
    n = len(linhas)
    titulo = ("Nenhum papel caiu sozinho hoje" if n == 0 else
              f"{n} {'papéis caíram sozinhos' if n > 1 else 'papel caiu sozinho'}, longe do setor")
    selo = "sem alerta" if n == 0 else f"{n} em alerta"
    # Fase 2 e Fase 3: as partes e os marcadores.
    for marca, valor in (("ABAS", abas), ("TITULO", titulo), ("SELO", selo),
                         ("CLASSE_SELO", " v-alerta" if n else ""),
                         ("CORPO", _tabela_html(linhas, planilhas)),
                         ("ACOMPANHADOS", _acompanhados_html(correlacoes)),
                         ("N_ACOMP", str(int(correlacoes["colado"].astype(bool).sum()))),
                         ("DATA_PREGAO", data_pregao)):
        template = template.replace("{{" + marca + "}}", valor)
    return template
