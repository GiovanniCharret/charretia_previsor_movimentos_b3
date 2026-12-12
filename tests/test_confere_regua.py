from pathlib import Path

import pandas as pd
import pytest

from confere_regua import ARQUIVOS, motivo_da_recusa

RAIZ = Path(__file__).resolve().parents[1]


def _pasta(base, nome, tickers, colunas=("ticker", "percentil", "corte")):
    # As três tabelas com o mesmo formato bastam: a conferência olha colunas e papéis.
    pasta = base / nome
    pasta.mkdir()
    for arquivo in ARQUIVOS:
        pd.DataFrame([{c: (t if c == "ticker" else 0.1) for c in colunas} for t in tickers],
                     columns=list(colunas)).to_csv(pasta / arquivo, index=False)
    return pasta


PAPEIS = [f"AAA{i}" for i in range(100)]


def test_regua_com_os_mesmos_papeis_serve(tmp_path):
    antiga, nova = _pasta(tmp_path, "a", PAPEIS), _pasta(tmp_path, "n", PAPEIS + ["NOVO3"])
    assert motivo_da_recusa(nova, antiga) == ""


def test_poucos_papeis_perdidos_ainda_serve_e_muitos_nao(tmp_path):
    # O provedor de dados pode falhar no meio: régua com buraco faria papel sumir da tela calado.
    antiga = _pasta(tmp_path, "a", PAPEIS)
    assert motivo_da_recusa(_pasta(tmp_path, "n1", PAPEIS[:95]), antiga) == ""
    assert "94 de 100" in motivo_da_recusa(_pasta(tmp_path, "n2", PAPEIS[:94]), antiga)


def test_coluna_que_mudou_de_nome_e_recusada(tmp_path):
    antiga = _pasta(tmp_path, "a", PAPEIS)
    nova = _pasta(tmp_path, "n", PAPEIS, colunas=("ticker", "percentil", "limiar"))
    assert "colunas" in motivo_da_recusa(nova, antiga)


@pytest.mark.parametrize("arquivo", ARQUIVOS)
def test_arquivo_ausente_ou_vazio_e_recusado(tmp_path, arquivo):
    antiga, nova = _pasta(tmp_path, "a", PAPEIS), _pasta(tmp_path, "n", PAPEIS)
    (nova / arquivo).write_text("", encoding="utf-8")
    assert arquivo in motivo_da_recusa(nova, antiga)
    (nova / arquivo).unlink()
    assert arquivo in motivo_da_recusa(nova, antiga)


class TestFluxo:
    FLUXO = (RAIZ / ".github/workflows/publicar.yml").read_text(encoding="utf-8")

    def test_a_ordem_e_regua_tela_painel_tela(self):
        # O painel precisa da lista de destaques, e a página precisa do painel.
        passos = ["robusta_ml.faixa_extrema", "run: python gerar_extremos.py",
                  "robusta_ml.painel_classificacao", "run: python gerar_extremos.py",
                  "run: python gerar_setores.py"]
        posicao = 0
        for passo in passos:
            assert passo in self.FLUXO[posicao:], passo
            posicao = self.FLUXO.index(passo, posicao) + len(passo)

    def test_o_laboratorio_vem_de_um_commit_fixado(self):
        # Um ramo mudaria a medida do site sem ninguém decidir.
        import re
        assert re.search(r"LAB_COMMIT: [0-9a-f]{40}\b", self.FLUXO)
        assert "ref: ${{ env.LAB_COMMIT }}" in self.FLUXO

    def test_a_publicacao_no_pages_tenta_de_novo(self):
        assert self.FLUXO.count("uses: actions/deploy-pages@") == 2
