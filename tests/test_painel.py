"""A página de painel de cada destaque da v3 (30/11/2026): o registro do dia, o molde e o link."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

import painel
from gerar_extremos import COLUNAS, _secao_html
from publicacao import ESTATICOS

RAIZ = Path(__file__).resolve().parents[1]


def _registro():
    # Um registro mínimo no formato que o laboratório exporta.
    corte = {"vn": 40, "fp": 2, "fn": 50, "vp": 8, "precisao": 0.8, "cobertura": 0.1379,
             "acuracia": 0.48, "excesso": 0.22, "episodios": 3, "acaso_excesso": [-0.1, 0.0, 0.1]}
    tabela = {"dias": 100, "taxa_base": 0.58, "razao_cap": 0.01, "cap": [0.0, 0.6, 1.0],
              "inicio": "2014-01-02", "fim": "2026-10-29",
              "cortes": {"0.025": corte, "0.05": corte}, "acaso_razao": [-0.05, 0.0, 0.05],
              "acaso_cap": [[0.0, 0.4, 1.0], [0.0, 0.6, 1.0]]}
    return {"ticker": "AAA3", "inicio": "2010-01-04", "fim": "2026-11-30", "n_sim": 500,
            "janelas": [10, 30], "horizontes": [20, 45], "percentis": [0.025, 0.05],
            "grade": [0.0, 0.5, 1.0],
            "quantis": {"10": [x / 10 - 5 for x in range(101)], "30": [x / 10 - 5 for x in range(101)]},
            "tabelas": {"45_10": tabela, "20_30": tabela}}


def _cortes():
    return pd.DataFrame([{"ticker": "AAA3", "janela": w, "percentil": q, "corte": c}
                         for w in (10, 30) for q, c in ((0.025, -2.0), (0.05, -1.5))])


class TestHoje:
    def test_o_percentil_sai_dos_quantis_do_laboratorio(self):
        # Quantis de −5 a +5, um por ponto percentual: o escore zero está no meio.
        h = painel.hoje_por_janela({10: 0.0, 30: -5.0}, _registro()["quantis"], _cortes())
        assert h["10"]["percentil"] == pytest.approx(0.5)
        assert h["30"]["percentil"] == pytest.approx(0.0)

    def test_no_extremo_e_decidido_pelo_mesmo_corte_da_tabela(self):
        # A página e a tabela da v3 não podem discordar sobre quem está na faixa hoje.
        h = painel.hoje_por_janela({10: -1.5, 30: -1.49}, _registro()["quantis"], _cortes())
        assert h["10"]["extremo"] is True and h["30"]["extremo"] is False

    def test_janela_sem_escore_hoje_fica_ausente(self):
        h = painel.hoje_por_janela({10: float("nan"), 30: 0.0}, _registro()["quantis"], _cortes())
        assert "10" not in h and "30" in h


class TestMontaPainel:
    def _html(self, **kw):
        t = (RAIZ / "template_painel.html").read_text(encoding="utf-8")
        hoje = painel.hoje_por_janela({10: -2.1, 30: 0.0}, _registro()["quantis"], _cortes())
        return painel.monta_painel(t, _registro(), hoje, "2026-11-30", **{"n_alerta": 3, **kw})

    def test_nenhum_marcador_escapa_e_a_aba_e_a_da_faixa_extrema(self):
        html = self._html()
        assert "{{" not in html
        assert 'href="extremos.html" aria-current="page"' in html

    def test_traz_os_quatro_paineis_aprovados_e_nenhum_dos_retirados(self):
        # A escolha do usuário em 30/11/2026; a coluna "gráficos" já tinha saído por excesso.
        titulos = re.findall(r"<h2>(.*?)</h2>", self._html())
        assert titulos == ["As nove médias contra o acaso", "Matriz de confusão",
                           "As métricas, com a régua ao lado", "Curva CAP"]
        assert "r2_score" not in self._html()

    def test_os_dados_vao_na_pagina_e_sao_lidos_de_volta(self):
        bruto = re.search(r'<script type="application/json" id="dados">(.*?)</script>',
                          self._html(), re.S).group(1)
        d = json.loads(bruto)
        assert d["ticker"] == "AAA3" and d["tabelas"]["45_10"]["cortes"]["0.05"]["vp"] == 8
        assert d["hoje"]["10"]["extremo"] is True and d["pregao"] == "2026-11-30"

    def test_abre_na_tabela_que_levou_o_papel_ao_destaque(self):
        html = self._html(janela=30, horizonte=20, corte=0.05)
        d = json.loads(re.search(r'id="dados">(.*?)</script>', html, re.S).group(1))
        assert d["abre"] == {"janela": 30, "horizonte": 20, "corte": "0.05"}

    def test_sem_tabela_para_a_combinacao_pedida_abre_na_primeira_que_existe(self):
        # A média de 10 só tem medida em 45 pregões; pedir 20 abriria uma página vazia.
        html = self._html(janela=10, horizonte=20, corte=0.05)
        d = json.loads(re.search(r'id="dados">(.*?)</script>', html, re.S).group(1))
        assert f"{d['abre']['horizonte']}_{d['abre']['janela']}" in d["tabelas"]

    def test_o_aviso_de_que_e_descricao_aparece(self):
        assert "não é um teste" in self._html()

    def test_linka_todos_os_estilos_que_a_copia_leva(self):
        for css in ESTATICOS:
            assert f'href="{css}"' in self._html()


class TestGravaPainel:
    def test_sem_arquivo_do_laboratorio_nao_grava_e_diz_que_nao(self, tmp_path):
        assert painel.grava_painel(RAIZ, tmp_path, tmp_path, "ZZZ9", {}, _cortes(), "2026-11-30",
                                   1, 10, 45, 0.025) is False
        assert list(tmp_path.iterdir()) == []

    def test_com_arquivo_grava_a_pagina_com_o_nome_do_link(self, tmp_path):
        estudo, saida = tmp_path / "estudo", tmp_path / "saida"
        estudo.mkdir(); saida.mkdir()
        (estudo / "AAA3.json").write_text(json.dumps(_registro()), encoding="utf-8")
        assert painel.grava_painel(RAIZ, estudo, saida, "AAA3", {10: -2.1, 30: 0.0}, _cortes(),
                                   "2026-11-30", 1, 10, 45, 0.025) is True
        assert (saida / painel.nome_da_pagina("AAA3")).exists()

    def test_arquivo_estragado_nao_derruba_a_publicacao(self, tmp_path):
        (tmp_path / "AAA3.json").write_text("{quebrado", encoding="utf-8")
        assert painel.grava_painel(RAIZ, tmp_path, tmp_path, "AAA3", {}, _cortes(), "2026-11-30",
                                   1, 10, 45, 0.025) is False


class TestColunaNaTabela:
    def _linha(self):
        return pd.DataFrame([{"ticker": "AAA3", "faixa": 0.025, "janelas": "10", "janelas_2_5": 1,
                              "janelas_5": 1, "janelas_medidas": 9, "horizonte": 45, "freq": 0.63,
                              "taxa_base": 0.54, "acima_da_base": True, "divisoes_usadas": 5,
                              "inicio_medido": "2006-03-01", "fim_medido": "2026-08-31"}],
                            columns=COLUNAS).assign(queda="larga", janelas_largas=1, freq_ajustada=0.68)

    def test_a_coluna_vem_antes_de_dados_e_leva_a_pagina_do_papel(self):
        html = _secao_html("t", "n", self._linha(), ajustada=True, paineis={"AAA3"})
        assert html.index(">painel<") < html.index(">dados<")
        assert f'href="{painel.nome_da_pagina("AAA3")}"' in html

    def test_papel_sem_pagina_gravada_nao_vira_link_quebrado(self):
        html = _secao_html("t", "n", self._linha(), ajustada=True, paineis=set())
        assert painel.nome_da_pagina("AAA3") not in html and ">painel<" in html

    def test_a_v4_continua_sem_a_coluna(self):
        # O usuário deixou a v4 de fora; ela reaproveita esta mesma função.
        assert ">painel<" not in _secao_html("t", "n", self._linha(), prefixo="setores")
