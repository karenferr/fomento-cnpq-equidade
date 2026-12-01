"""Etapa 2 - Ingestão: lê os exports do Painel de Fomento do CNPq.

Formato de origem (verificado na inspeção):
  - texto UTF-16 LE, separador TAB, 28 colunas, um arquivo por ano de exercício;
  - números no padrão brasileiro ("R$ 5.600,00", "0,67"), estornos como "-R$ 1.618,06";
  - última linha "Total" com a soma oficial do painel (usada para validar a carga).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from etl.config import PASTA_BRUTOS, RENOMEAR


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def ler_arquivo(caminho: Path) -> tuple[pd.DataFrame, dict]:
    """Lê um export e separa a linha 'Total' do painel."""
    df = pd.read_csv(caminho, sep="\t", encoding="utf-16", dtype=str)
    colunas_faltando = set(RENOMEAR) - set(df.columns)
    if colunas_faltando:
        raise ValueError(f"{caminho.name}: colunas ausentes {sorted(colunas_faltando)}")

    df = df.rename(columns=RENOMEAR)
    eh_total = df["ano"].str.strip().eq("Total")
    linha_total = df[eh_total]
    df = df[~eh_total].copy()

    meta = {
        "arquivo": caminho.name,
        "sha256": sha256(caminho),
        "linhas_brutas": int(len(df)),
        "total_painel_beneficiarios": (
            linha_total["qtd_beneficiarios"].iloc[0] if len(linha_total) else None
        ),
        "total_painel_valor": linha_total["valor_nominal"].iloc[0] if len(linha_total) else None,
    }
    df["arquivo_origem"] = caminho.name
    return df, meta


def extrair(pasta: Path = PASTA_BRUTOS) -> tuple[pd.DataFrame, list[dict]]:
    arquivos = sorted(pasta.glob("fomento_*.csv"))
    if not arquivos:
        raise FileNotFoundError(
            f"Nenhum arquivo fomento_*.csv em {pasta}. Veja 'Como obter os dados' no README."
        )
    partes, metas = [], []
    for arq in arquivos:
        df, meta = ler_arquivo(arq)
        print(f"  {arq.name}: {meta['linhas_brutas']:,} linhas")
        partes.append(df)
        metas.append(meta)
    return pd.concat(partes, ignore_index=True), metas
