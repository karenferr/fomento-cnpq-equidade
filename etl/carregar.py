"""Etapa 4 - Carga da base tratada no PostgreSQL (Aiven), no modelo estrela.

Credenciais via variáveis de ambiente (arquivo .env local ou Secrets do CI):
    PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD, [PGSSLMODE=require]

Uso:
    python -m etl.carregar

A carga é idempotente: recria o conteúdo das tabelas dentro de UMA transação.
Se qualquer conferência falhar, nada é gravado (rollback).
"""
from __future__ import annotations

import os

import pandas as pd
import psycopg
from dotenv import load_dotenv

from etl.config import ARQUIVO_IPCA, ARQUIVO_TRATADO, RAIZ

TABELAS = ["fato_fomento", "dim_ano", "dim_sexo", "dim_raca", "dim_localidade",
           "dim_area", "dim_modalidade", "dim_origem_recurso"]


def conectar() -> psycopg.Connection:
    load_dotenv(RAIZ / ".env")
    faltando = [v for v in ["PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD"]
                if not os.environ.get(v)]
    if faltando:
        raise SystemExit(f"Variáveis de ambiente ausentes: {faltando}. Veja .env.example.")
    return psycopg.connect(
        host=os.environ["PGHOST"], port=os.environ["PGPORT"],
        dbname=os.environ["PGDATABASE"], user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        sslmode=os.environ.get("PGSSLMODE", "require"), connect_timeout=15,
    )


def dimensao(df: pd.DataFrame, colunas: list[str], id_col: str) -> pd.DataFrame:
    dim = df[colunas].drop_duplicates().sort_values(colunas).reset_index(drop=True)
    dim.insert(0, id_col, range(1, len(dim) + 1))
    return dim


def montar_modelo(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    ipca = pd.read_csv(ARQUIVO_IPCA)
    dim_ano = (df[["ano", "fator_deflacao"]].drop_duplicates()
               .merge(ipca, on="ano", how="left").sort_values("ano"))
    dim_ano["data_extracao"] = pd.Timestamp("2026-05-11").date()  # data da extração no PICC
    dims = {
        "dim_ano": dim_ano[["ano", "ipca_pct", "fator_deflacao", "data_extracao"]],
        "dim_sexo": dimensao(df, ["sexo"], "id_sexo"),
        "dim_raca": dimensao(df, ["cor_raca", "grupo_racial"], "id_raca"),
        "dim_localidade": dimensao(df, ["pais", "regiao", "uf", "sigla_uf"], "id_localidade"),
        "dim_area": dimensao(df, ["cod_grande_area", "grande_area"], "id_area"),
        "dim_modalidade": dimensao(
            df, ["cod_modalidade", "modalidade", "linha_fomento", "etapa_carreira"], "id_modalidade"),
        "dim_origem_recurso": dimensao(df, ["origem_recurso"], "id_origem"),
    }
    fato = df
    for nome, dim in dims.items():
        if nome == "dim_ano":
            continue
        chaves = [c for c in dim.columns if not c.startswith("id_")]
        fato = fato.merge(dim, on=chaves, how="left", validate="many_to_one")
    colunas_fato = ["ano", "id_sexo", "id_raca", "id_localidade", "id_area", "id_modalidade",
                    "id_origem", "nacionalidade", "qtd_beneficiarios", "qtd_bolsas",
                    "qtd_auxilios", "valor_nominal", "valor_real"]
    fato = fato[colunas_fato]
    if fato.isna().any().any():
        raise ValueError("Fato com chave estrangeira nula após o join com as dimensões.")
    return {**dims, "fato_fomento": fato}


def copiar(cur: psycopg.Cursor, tabela: str, df: pd.DataFrame) -> None:
    colunas = ", ".join(df.columns)
    with cur.copy(f"COPY {tabela} ({colunas}) FROM STDIN") as cp:
        for linha in df.astype(object).where(df.notna(), None).itertuples(index=False, name=None):
            cp.write_row(linha)


def main() -> None:
    df = pd.read_parquet(ARQUIVO_TRATADO)
    modelo = montar_modelo(df)
    esperado_benef = round(float(df["qtd_beneficiarios"].sum()), 2)
    esperado_valor = round(float(df["valor_nominal"].sum()), 2)

    with conectar() as conn, conn.cursor() as cur:
        for arquivo in ["01_schema.sql", "02_views.sql", "03_permissoes.sql"]:
            cur.execute((RAIZ / "sql" / arquivo).read_text(encoding="utf-8"))
        cur.execute(f"TRUNCATE {', '.join(TABELAS)} RESTART IDENTITY CASCADE")
        for tabela in TABELAS[1:] + ["fato_fomento"]:
            copiar(cur, tabela, modelo[tabela])
            print(f"  {tabela}: {len(modelo[tabela]):,} linhas")

        cur.execute("SELECT COUNT(*), ROUND(SUM(qtd_beneficiarios), 2), ROUND(SUM(valor_nominal), 2) "
                    "FROM fato_fomento")
        n, benef, valor = cur.fetchone()
        if n != len(modelo["fato_fomento"]) or abs(float(benef) - esperado_benef) > 0.5 \
                or abs(float(valor) - esperado_valor) > 1:
            raise RuntimeError(f"Conferência falhou: {n} linhas, {benef} benef., R$ {valor}")
        cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
        tamanho = cur.fetchone()[0]
    print(f"Carga concluída e conferida: {n:,} fatos | {float(benef):,.0f} beneficiários | "
          f"R$ {float(valor):,.2f} nominais | banco com {tamanho}")


if __name__ == "__main__":
    main()
