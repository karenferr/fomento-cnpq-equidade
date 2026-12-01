"""Executa extração -> tratamento -> validação -> gravação da base tratada.

Uso (na raiz do projeto):
    python -m etl.pipeline
"""
from __future__ import annotations

import json

import pandas as pd

from etl.config import ANOS_ESPERADOS, ARQUIVO_RELATORIO, ARQUIVO_TRATADO, PASTA_TRATADOS
from etl.extrair import extrair
from etl.tratar import numero_br, tratar


def validar(tratado: pd.DataFrame, metas: list[dict]) -> dict:
    """Confere a base tratada contra a linha 'Total' oficial de cada export."""
    checagens = {}
    por_ano = tratado.groupby("ano")[["qtd_beneficiarios", "valor_nominal"]].sum()
    for meta in metas:
        ano = int(meta["arquivo"].split("_")[1].split(".")[0])
        ref_b = float(numero_br(pd.Series([meta["total_painel_beneficiarios"]]))[0])
        ref_v = float(numero_br(pd.Series([meta["total_painel_valor"]]))[0])
        obt_b, obt_v = por_ano.loc[ano, "qtd_beneficiarios"], por_ano.loc[ano, "valor_nominal"]
        checagens[ano] = {
            "beneficiarios_painel": ref_b, "beneficiarios_base": round(float(obt_b), 2),
            "valor_painel": ref_v, "valor_base": round(float(obt_v), 2),
            "ok": abs(obt_b - ref_b) < 0.5 and abs(obt_v - ref_v) < 1.0,
        }
    anos = sorted(tratado["ano"].unique().tolist())
    return {
        "anos_encontrados": anos,
        "anos_esperados_ausentes": sorted(set(ANOS_ESPERADOS) - set(anos)),
        "totais_conferem_com_painel": all(c["ok"] for c in checagens.values()),
        "conferencia_por_ano": checagens,
        "valores_nulos_em_dimensoes": int(tratado.drop(columns=["fator_deflacao"]).isna().sum().sum()),
    }


def main() -> None:
    print("1/4 Extraindo arquivos brutos...")
    bruto, metas = extrair()
    print(f"    total: {len(bruto):,} linhas")

    print("2/4 Tratando...")
    tratado, rel_tratamento = tratar(bruto)
    print(f"    {rel_tratamento['linhas_entrada']:,} -> {rel_tratamento['linhas_saida']:,} linhas agregadas")

    print("3/4 Validando contra os totais oficiais do painel...")
    rel_validacao = validar(tratado, metas)
    for ano, c in rel_validacao["conferencia_por_ano"].items():
        status = "OK" if c["ok"] else "DIVERGENTE"
        print(f"    {ano}: beneficiários {c['beneficiarios_base']:,.0f} | "
              f"R$ {c['valor_base']:,.2f}  [{status}]")
    if not rel_validacao["totais_conferem_com_painel"]:
        raise SystemExit("Validação falhou: totais diferentes do painel. Base não gravada.")

    print("4/4 Gravando...")
    PASTA_TRATADOS.mkdir(parents=True, exist_ok=True)
    tratado.to_parquet(ARQUIVO_TRATADO, index=False)
    relatorio = {"arquivos": metas, "tratamento": rel_tratamento, "validacao": rel_validacao}
    ARQUIVO_RELATORIO.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2, default=str),
                                 encoding="utf-8")
    print(f"    {ARQUIVO_TRATADO.relative_to(ARQUIVO_TRATADO.parents[2])} "
          f"({ARQUIVO_TRATADO.stat().st_size / 1e6:.1f} MB)")
    print("Pipeline concluído.")


if __name__ == "__main__":
    main()
