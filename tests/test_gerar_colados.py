"""
A tela da v6 (o colado que caiu sozinho), aberta pela marca "caiu sozinho" da v3.2.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gerar_colados import dias_seguidos, escore_serie, monta_pagina
from gerar_extremos import escores_de_hoje

RAIZ = Path(__file__).resolve().parents[1]
TEMPLATE = (RAIZ / "template_colados.html").read_text(encoding="utf-8")


def _close(n=700, semente=3, queda=0):
    rng = np.random.default_rng(semente)
    c = 30 * np.exp(np.cumsum(rng.normal(0.0, 0.01, size=n)))
    if queda:
        c[-queda:] = c[-queda - 1] * np.linspace(0.97, 0.70, queda)
    return pd.Series(c, index=pd.bdate_range("2023-01-02", periods=n))


def _correlacoes():
    return pd.DataFrame([
        {"ticker": "CSNA3", "setor": "Siderurgia e Metalurgia", "correlacao": 0.74, "colado": True},
        {"ticker": "GGBR4", "setor": "Siderurgia e Metalurgia", "correlacao": 0.81, "colado": True},
        {"ticker": "ENGI11", "setor": "Energia Elétrica", "correlacao": 0.72, "colado": True},
        {"ticker": "CPFE3", "setor": "Energia Elétrica", "correlacao": 0.05, "colado": False},
        {"ticker": "PETR4", "setor": "Petróleo. Gás e Biocombustíveis", "correlacao": 0.50, "colado": False},
        {"ticker": "ABEV3", "setor": "Bebidas", "correlacao": np.nan, "colado": False},
    ])


def _linha(t="CSNA3", desde="2026-03-12", pregoes=7):
    return {"ticker": t, "setor": "Siderurgia e Metalurgia", "correlacao": 0.74, "janelas": "130",
            "desde": desde, "pregoes": pregoes}


def _pagina(linhas, **kw):
    return monta_pagina(TEMPLATE, linhas, _correlacoes(), "2026-03-20", "<nav></nav>", **kw)


class TestEscoreEDuracao:
    def test_o_escore_da_serie_termina_no_escore_de_hoje_da_v3(self):
        c = _close()
        hoje = escores_de_hoje(pd.DataFrame({"Close": c}), [20, 90], 252, 5)
        assert escore_serie(c, 20, 252).iloc[-1] == pytest.approx(hoje[20])
        assert escore_serie(c, 90, 252).iloc[-1] == pytest.approx(hoje[90])

    def test_conta_os_pregoes_seguidos_ate_hoje_e_a_data_de_inicio(self):
        papel, setor = _close(queda=6), _close(semente=9)
        z = escore_serie(papel, 20, 252)
        # O corte do papel logo acima do escore dos seis últimos dias; o do setor bem abaixo.
        corte = float(z.iloc[-6:].max()) + 1e-9
        n, desde = dias_seguidos(papel, setor, [20], {20: corte}, {20: -99.0}, 252)
        assert n >= 6 and desde == str(papel.index[-n].date())

    def test_setor_no_fundo_hoje_zera(self):
        papel, setor = _close(queda=6), _close(semente=9)
        n, desde = dias_seguidos(papel, setor, [20], {20: 99.0}, {20: 99.0}, 252)
        assert n == 0 and desde == ""


class TestPagina:
    def test_nenhum_marcador_escapa(self):
        for linhas in ([_linha()], []):
            assert "{{" not in _pagina(linhas)

    def test_a_tela_tem_a_paleta_de_alerta(self):
        assert "tela-alerta" in _pagina([_linha()])

    def test_a_linha_mostra_desde_quando_e_a_ancora_do_papel(self):
        html = _pagina([_linha()])
        assert "id='CSNA3'" in html and "12/03/2026" in html and "7 pregões" in html

    def test_a_coluna_das_medias_e_a_da_v3(self):
        # Mesmo padrão de exibição da v3: as médias do corte de 2,5%, com o mesmo cabeçalho.
        assert "janela <span class='sub2'>(faixa de janelas)</span>" in _pagina([_linha()])

    def test_sem_as_colunas_de_historico_por_papel(self):
        html = _pagina([_linha()])
        for fora in ("caiu em 45 pregões", "dias medidos", "retorno médio", "taxa de queda"):
            assert fora not in html.split("Como ler")[0]

    def test_dia_vazio_diz_com_todas_as_letras(self):
        html = _pagina([])
        assert "Nenhum papel caiu sozinho hoje" in html

    def test_quem_e_acompanhado_mostra_todos_os_setores_e_os_de_fora(self):
        html = _pagina([_linha()])
        parte = html.split("Quem é acompanhado")[1]
        # Os setores sem papel colado aparecem, com o motivo; o sem índice também.
        assert "Energia Elétrica" in parte and "CPFE3" in parte and "Petróleo" in parte
        assert "Bebidas" in parte
        # O papel sem índice de setor aparece pelo código, e não só pelo nome do setor.
        assert "ABEV3" in parte
        assert "<b>ENGI11</b>" in parte and "<b>CPFE3</b>" not in parte
