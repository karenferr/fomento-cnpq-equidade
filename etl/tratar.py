"""Etapa 3 - Limpeza e tratamento (ETL).

Decisões documentadas no README, seção "Tratamento".
"""
from __future__ import annotations

import pandas as pd

from etl.config import (
    ANO_BASE_PRECOS, ARQUIVO_IPCA, COLUNAS_DESCARTADAS, COR_RACA, DIMENSOES,
    ETAPA_CARREIRA, ETAPA_OUTRAS, GRUPO_RACIAL, METRICAS, SEXOS_VALIDOS, SIGLA_UF,
)


def numero_br(serie: pd.Series) -> pd.Series:
    """Converte '-R$ 1.618,06', '($ 608,21)', '0,67', '91.686,000' em float.

    Valores negativos são estornos/devoluções e são mantidos: o total oficial
    do painel os inclui.
    """
    s = serie.astype("string").str.strip()
    negativo = s.str.startswith("-") | s.str.startswith("(")
    s = (
        s.str.replace(r"[R$\s\(\)\-]", "", regex=True)
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
    )
    valores = pd.to_numeric(s, errors="coerce")
    return valores.where(~negativo, -valores)


def fatores_deflacao(ano_base: int = ANO_BASE_PRECOS) -> pd.Series:
    """Fator para levar valores do ano Y a preços de dez/ano_base.

    fator(Y) = produto de (1 + IPCA_t) para t = Y+1 .. ano_base.
    Aproximação: valores pagos ao longo do ano Y tratados como preços de dez/Y.
    """
    ipca = pd.read_csv(ARQUIVO_IPCA).set_index("ano")["ipca_pct"] / 100
    fatores = {}
    for ano in ipca.index:
        if ano > ano_base:
            continue
        posteriores = ipca.loc[(ipca.index > ano) & (ipca.index <= ano_base)]
        fatores[ano] = float((1 + posteriores).prod())
    return pd.Series(fatores, name="fator_deflacao")


def tratar(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rel: dict = {"linhas_entrada": int(len(df))}

    # 1. Texto: remove espaços extras
    texto = [c for c in df.columns if c not in METRICAS]
    for c in texto:
        df[c] = df[c].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)

    # 2. Tipagem
    df["ano"] = pd.to_numeric(df["ano"], errors="raise").astype("int16")
    for c in METRICAS:
        df[c] = numero_br(df[c])
    rel["metricas_nao_convertidas"] = {c: int(df[c].isna().sum()) for c in METRICAS}
    if any(rel["metricas_nao_convertidas"].values()):
        raise ValueError(f"Métricas não convertidas: {rel['metricas_nao_convertidas']}")
    rel["linhas_estorno_valor_negativo"] = int((df["valor_nominal"] < 0).sum())
    # Duplicatas exatas na base original (antes de descartar colunas)
    rel["duplicatas_exatas_originais"] = int(df.drop(columns=["arquivo_origem"]).duplicated().sum())

    # 3. Minimização (LGPD) e remoção de colunas redundantes
    df = df.drop(columns=COLUNAS_DESCARTADAS)

    # 4. Padronização de categorias
    desconhecidas = set(df["cor_raca"].unique()) - set(COR_RACA)
    if desconhecidas:
        raise ValueError(f"Categorias de cor/raça inesperadas: {desconhecidas}")
    df["cor_raca"] = df["cor_raca"].map(COR_RACA)
    df["grupo_racial"] = df["cor_raca"].map(GRUPO_RACIAL)

    sexos = set(df["sexo"].unique()) - SEXOS_VALIDOS
    if sexos:
        raise ValueError(f"Categorias de sexo inesperadas: {sexos}")

    df["grande_area"] = df["grande_area"].str.replace("Lingüística", "Linguística", regex=False)
    # Código da grande área ausente em 2023+: recupera pelo nome quando ele existe em outro ano
    mapa_cod = (
        df.dropna(subset=["cod_grande_area"]).groupby("grande_area")["cod_grande_area"].first()
    )
    faltando = df["cod_grande_area"].isna()
    df.loc[faltando, "cod_grande_area"] = df.loc[faltando, "grande_area"].map(mapa_cod)
    df["cod_grande_area"] = df["cod_grande_area"].fillna("0")

    for c in ["regiao", "uf", "pais", "nacionalidade", "origem_recurso", "linha_fomento"]:
        df[c] = df[c].fillna("Não informada")
    df["linha_fomento"] = df["linha_fomento"].str.capitalize()
    df["sigla_uf"] = df["uf"].map(SIGLA_UF).fillna("NI")

    # 5. Atributos derivados (regras de negócio)
    df["etapa_carreira"] = df["cod_modalidade"].map(ETAPA_CARREIRA).fillna(ETAPA_OUTRAS)

    # 6. Agregação no grão analítico (reduz volume e tamanho de célula)
    data_extracao = df.groupby("ano")["data_extracao"].first().to_dict()
    agregado = (
        df.groupby(DIMENSOES, dropna=False, observed=True)[METRICAS]
        .sum()
        .reset_index()
    )

    # 7. Valor real (R$ de dez/2025, IPCA)
    fatores = fatores_deflacao()
    agregado["fator_deflacao"] = agregado["ano"].map(fatores)
    if agregado["fator_deflacao"].isna().any():
        raise ValueError("Ano sem IPCA na tabela de referência.")
    agregado["valor_real"] = (agregado["valor_nominal"] * agregado["fator_deflacao"]).round(2)
    agregado["valor_nominal"] = agregado["valor_nominal"].round(2)
    for c in ["qtd_beneficiarios", "qtd_bolsas", "qtd_auxilios"]:
        agregado[c] = agregado[c].round(4)

    rel["linhas_saida"] = int(len(agregado))
    rel["data_extracao_por_ano"] = {int(k): v for k, v in data_extracao.items()}
    rel["fator_deflacao_por_ano"] = {int(k): round(v, 4) for k, v in fatores.items()
                                     if k in agregado["ano"].unique()}
    return agregado, rel
