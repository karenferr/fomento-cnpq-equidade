import pandas as pd
import pytest

from etl.tratar import fatores_deflacao, numero_br, tratar
from etl.config import RENOMEAR


def test_numero_br_formatos():
    s = pd.Series(["R$ 5.600,00", "-R$ 1.618,06", "($ 608,21)", "0,67", "91.686,000000000", "1"])
    assert numero_br(s).tolist() == pytest.approx([5600.0, -1618.06, -608.21, 0.67, 91686.0, 1.0])


def test_fator_deflacao_ano_base_eh_um():
    f = fatores_deflacao(2025)
    assert f[2025] == 1.0
    assert f[2024] == pytest.approx(1.0426)
    assert f[2015] > f[2023] > f[2024]


def _linha(**sobrescrever):
    base = {orig: "x" for orig in RENOMEAR.values()}
    base.update({
        "ano": "2025", "sexo": "Feminino", "cor_raca": "Parda", "uf": "Bahia",
        "regiao": "Nordeste", "pais": "Brasil", "grande_area": "Lingüística, Letras e Artes",
        "cod_grande_area": "80000002", "cod_modalidade": "PQ", "linha_fomento": "BOLSAS DE X",
        "qtd_beneficiarios": "1", "qtd_bolsas": "1,00", "qtd_auxilios": "0",
        "valor_nominal": "R$ 1.000,00", "qtd_auxilio_inteiro": "0", "valor_dolar": "$ 1,00",
    })
    base.update(sobrescrever)
    base["arquivo_origem"] = "fomento_2025.csv"
    return base


def test_tratar_regras_de_negocio():
    df = pd.DataFrame([_linha(), _linha(cor_raca="Não desejo declarar", valor_nominal="-R$ 100,00")])
    out, rel = tratar(df)
    assert {"naturalidade", "cidade", "cod_municipio_ibge", "instituicao"}.isdisjoint(out.columns)
    assert set(out["grupo_racial"]) == {"Negra", "Não declarada"}
    assert out["etapa_carreira"].unique().tolist() == ["5. Produtividade (PQ/DT)"]
    assert out["sigla_uf"].unique().tolist() == ["BA"]
    assert out["grande_area"].iloc[0].startswith("Linguística")
    assert out["valor_nominal"].sum() == pytest.approx(900.0)   # estorno mantido
    assert rel["linhas_estorno_valor_negativo"] == 1


def test_tratar_rejeita_categoria_desconhecida():
    with pytest.raises(ValueError):
        tratar(pd.DataFrame([_linha(cor_raca="Verde")]))
