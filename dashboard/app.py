"""Dashboard - Auditoria de Viés Étnico-Gênero no Fomento à Pesquisa (CNPq).

Consulta o PostgreSQL no Aiven a cada interação (cache de 5 min), sempre com o
usuário SOMENTE LEITURA. Credenciais: st.secrets["postgres"] (Streamlit Cloud)
ou variáveis PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD (.env local).

Executar localmente:  streamlit run dashboard/app.py
"""
from __future__ import annotations

import os
from pathlib import Path

import altair as alt
import pandas as pd
import psycopg
import streamlit as st

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

st.set_page_config(page_title="Equidade no fomento CNPq · ODS 5 e 18", page_icon="📊",
                   layout="wide")

# ---------------------------------------------------------------- perfis e cores
# Cor fixa por perfil (a cor segue a entidade, nunca a posição no ranking)
PERFIS = {
    "Mulher negra": "#257de0", "Mulher branca": "#f47230",
    "Homem negro": "#00b894", "Homem branco": "#f2a600",
    "Mulher indígena": "#ee7fac", "Homem indígena": "#008a17",
    "Mulher amarela": "#6a4ce2", "Homem amarelo": "#ec4647",
    "Raça não declarada": "#9a9a9a",
}
ORDEM_PERFIS = list(PERFIS)
ESCALA_PERFIS = alt.Scale(domain=ORDEM_PERFIS, range=list(PERFIS.values()))

SQL_PERFIL = """
    CASE WHEN grupo_racial = 'Não declarada' THEN 'Raça não declarada'
         ELSE (CASE sexo WHEN 'Feminino' THEN 'Mulher ' ELSE 'Homem ' END) ||
              (CASE grupo_racial WHEN 'Negra' THEN
                    CASE sexo WHEN 'Feminino' THEN 'negra' ELSE 'negro' END
                    WHEN 'Branca' THEN CASE sexo WHEN 'Feminino' THEN 'branca' ELSE 'branco' END
                    WHEN 'Indígena' THEN 'indígena'
                    ELSE CASE sexo WHEN 'Feminino' THEN 'amarela' ELSE 'amarelo' END END) END
"""

METRICAS = {
    "participacao_benef": ("Participação nos beneficiários (%)", ".1f"),
    "participacao_valor": ("Participação no valor (%)", ".1f"),
    "valor_medio": ("Valor médio por beneficiário (R$ dez/2025)", ",.0f"),
    "indice_equidade": ("Índice de equidade (valor ÷ beneficiários)", ".2f"),
}


# ---------------------------------------------------------------- conexão
def _credenciais() -> dict:
    try:
        tem_secrets = "postgres" in st.secrets
    except Exception:  # noqa: BLE001 - sem secrets.toml: usa variáveis de ambiente
        tem_secrets = False
    if tem_secrets:
        s = st.secrets["postgres"]
        return dict(host=s["host"], port=s["port"], dbname=s["dbname"],
                    user=s["user"], password=s["password"])
    return dict(host=os.environ["PGHOST"], port=os.environ.get("PGPORT", "5432"),
                dbname=os.environ["PGDATABASE"], user=os.environ["PGUSER"],
                password=os.environ["PGPASSWORD"])


@st.cache_resource
def _conexao():
    return psycopg.connect(**_credenciais(), sslmode=os.environ.get("PGSSLMODE", "require"),
                           connect_timeout=15, autocommit=True)


def consultar(sql: str, params: tuple = ()) -> pd.DataFrame:
    for tentativa in (1, 2):
        try:
            with _conexao().cursor() as cur:
                cur.execute(sql, params)
                cols = [d.name for d in cur.description]
                df = pd.DataFrame(cur.fetchall(), columns=cols)
            break
        except psycopg.OperationalError:
            _conexao.clear()           # conexão caiu (free tier hiberna): reabre
            if tentativa == 2:
                raise
    for c in df.columns:               # NUMERIC -> float
        if df[c].dtype == object and len(df) and hasattr(df[c].dropna().iloc[0], "quantize"):
            df[c] = df[c].astype(float)
    return df


@st.cache_data(ttl=300, show_spinner="Consultando o banco no Aiven...")
def q(sql: str, params: tuple = ()) -> pd.DataFrame:
    return consultar(sql, params)


# ---------------------------------------------------------------- filtros
try:
    opcoes = q("""SELECT DISTINCT ano, regiao, sigla_uf, grande_area, linha_fomento, etapa_carreira
                  FROM vw_fomento""")
except Exception as e:  # noqa: BLE001
    st.error("Não foi possível conectar ao banco. Verifique as credenciais (Secrets/.env).")
    st.caption(f"{type(e).__name__}: {e}")
    st.stop()

anos = sorted(opcoes["ano"].unique().tolist())
st.sidebar.header("Filtros")
f_anos = st.sidebar.multiselect("Ano de exercício", anos, default=anos)
regioes = sorted(r for r in opcoes["regiao"].unique() if r not in ("Exterior", "Não informada"))
f_regioes = st.sidebar.multiselect("Região (vazio = Brasil todo)", regioes)
ufs_disp = sorted(opcoes.loc[opcoes["regiao"].isin(f_regioes or regioes), "sigla_uf"].unique())
f_ufs = st.sidebar.multiselect("UF (drill-down da região)", ufs_disp)
f_areas = st.sidebar.multiselect("Grande área", sorted(opcoes["grande_area"].unique()))
f_linhas = st.sidebar.multiselect("Linha de fomento", sorted(opcoes["linha_fomento"].unique()))
f_etapas = st.sidebar.multiselect("Etapa da carreira", sorted(opcoes["etapa_carreira"].unique()))
incluir_exterior = st.sidebar.checkbox("Incluir bolsas no exterior", value=False)

st.sidebar.divider()
st.sidebar.subheader("Comparação")
foco = st.sidebar.selectbox("Grupo em foco", ORDEM_PERFIS[:-1], index=0)
referencia = st.sidebar.selectbox("Grupo de referência", ORDEM_PERFIS[:-1], index=3)
st.sidebar.caption("Dados consultados em tempo real no PostgreSQL (Aiven) · cache de 5 min.")

if not f_anos:
    st.warning("Selecione ao menos um ano.")
    st.stop()

condicoes, params = ["ano = ANY(%s)", "sexo <> 'Não informado'"], [f_anos]
for coluna, valores in [("regiao", f_regioes), ("sigla_uf", f_ufs), ("grande_area", f_areas),
                        ("linha_fomento", f_linhas), ("etapa_carreira", f_etapas)]:
    if valores:
        condicoes.append(f"{coluna} = ANY(%s)")
        params.append(valores)
if not incluir_exterior:
    condicoes.append("regiao <> 'Exterior'")
WHERE = "WHERE " + " AND ".join(condicoes)
PARAMS = tuple(params)


def por_perfil(extra_dims: list[str] | None = None) -> pd.DataFrame:
    """Beneficiários e valor real por ano x perfil (+ dimensões extras), com as regras de negócio."""
    dims = ["ano"] + (extra_dims or [])
    grp = ", ".join(dims)
    df = q(f"""SELECT {grp}, {SQL_PERFIL} AS perfil,
                      SUM(qtd_beneficiarios) AS beneficiarios, SUM(valor_real) AS valor_real
               FROM vw_fomento {WHERE}
               GROUP BY {grp}, {len(dims) + 1}""", PARAMS)
    if df.empty:
        return df
    tot = df.groupby(dims)[["beneficiarios", "valor_real"]].transform("sum")
    df["participacao_benef"] = 100 * df["beneficiarios"] / tot["beneficiarios"]
    df["participacao_valor"] = 100 * df["valor_real"] / tot["valor_real"]
    df["valor_medio"] = df["valor_real"] / df["beneficiarios"]
    df["indice_equidade"] = df["participacao_valor"] / df["participacao_benef"]
    return df


# ---------------------------------------------------------------- cabeçalho
st.title("Equidade étnico-racial e de gênero no fomento do CNPq")
st.caption("ODS 5 (igualdade de gênero) · ODS 18 (igualdade étnico-racial) · Fonte: Painel de "
           "Fomento em CT&I do CNPq (extração 11/05/2026) · Valores em R$ de dez/2025 (IPCA)")

base = por_perfil()
if base.empty:
    st.info("Nenhum dado para os filtros escolhidos.")
    st.stop()

ano_ini, ano_fim = min(f_anos), max(f_anos)
fim = base[base["ano"] == ano_fim].set_index("perfil")
ini = base[base["ano"] == ano_ini].set_index("perfil")


def valor(df: pd.DataFrame, perfil: str, col: str) -> float | None:
    return float(df.loc[perfil, col]) if perfil in df.index else None


# ---------------------------------------------------------------- KPIs
st.subheader(f"Indicadores-chave · {foco} (foco) × {referencia} (referência) · {ano_fim}"
             + (f" (variação desde {ano_ini})" if ano_ini != ano_fim else ""))
k1, k2, k3, k4 = st.columns(4)

p_fim, p_ini = valor(fim, foco, "participacao_benef"), valor(ini, foco, "participacao_benef")
k1.metric("1 · Participação nos beneficiários",
          f"{p_fim:.1f}%" if p_fim is not None else "—",
          f"{p_fim - p_ini:+.1f} p.p." if None not in (p_fim, p_ini) and ano_ini != ano_fim else None)

e_fim, e_ini = valor(fim, foco, "indice_equidade"), valor(ini, foco, "indice_equidade")
k2.metric("2 · Índice de equidade",
          f"{e_fim:.2f}" if e_fim is not None else "—",
          f"{e_fim - e_ini:+.2f}" if None not in (e_fim, e_ini) and ano_ini != ano_fim else None,
          help="Participação no valor ÷ participação nos beneficiários. 1,00 = recebe na proporção "
               "do seu peso; abaixo de 1 = recebe menos.")

m_foco, m_ref = valor(fim, foco, "valor_medio"), valor(fim, referencia, "valor_medio")
gap = 100 * (m_foco / m_ref - 1) if None not in (m_foco, m_ref) else None
k3.metric(f"3 · Gap de valor médio vs ref.",
          f"{gap:+.1f}%" if gap is not None else "—",
          help=f"Valor médio real por beneficiário de {foco.lower()} comparado a {referencia.lower()}.")

funil = por_perfil(["etapa_carreira"])
pq = funil[(funil["ano"] == ano_fim) & (funil["etapa_carreira"].str.startswith("5."))]
pq_foco = pq.loc[pq["perfil"] == foco, "participacao_benef"]
inic = funil[(funil["ano"] == ano_fim) & (funil["etapa_carreira"].str.startswith("1."))]
inic_foco = inic.loc[inic["perfil"] == foco, "participacao_benef"]
k4.metric("4 · Presença no topo (PQ/DT)",
          f"{pq_foco.iloc[0]:.1f}%" if len(pq_foco) else "—",
          f"{pq_foco.iloc[0] - inic_foco.iloc[0]:+.1f} p.p. vs Iniciação"
          if len(pq_foco) and len(inic_foco) else None,
          help="Participação no topo da carreira (bolsas de Produtividade) comparada à base "
               "(Iniciação Científica). Mede o 'teto de vidro'.")

st.divider()


def tabela(df: pd.DataFrame, nome: str) -> None:
    with st.expander("Ver tabela de dados"):
        st.dataframe(df, hide_index=True, width="stretch")
        st.download_button("Baixar CSV", df.to_csv(index=False).encode("utf-8"),
                           f"{nome}.csv", "text/csv", key=f"dl_{nome}")


aba1, aba2, aba3, aba4 = st.tabs(["Participação e equidade", "Funil da carreira",
                                  "Território (drill-down)", "Qualidade dos dados"])

# ---------------------------------------------------------------- aba 1
with aba1:
    metrica = st.radio("Métrica", list(METRICAS), horizontal=True,
                       format_func=lambda m: METRICAS[m][0], key="met1")
    titulo, fmt = METRICAS[metrica]
    c1, c2 = st.columns([1, 1])
    dados_fim = base[base["ano"] == ano_fim]
    barras = alt.Chart(dados_fim).mark_bar(cornerRadiusEnd=4).encode(
        y=alt.Y("perfil:N", sort=ORDEM_PERFIS, title=None),
        x=alt.X(f"{metrica}:Q", title=titulo),
        color=alt.Color("perfil:N", scale=ESCALA_PERFIS, legend=None),
        tooltip=["perfil", alt.Tooltip(f"{metrica}:Q", title=titulo, format=fmt),
                 alt.Tooltip("beneficiarios:Q", format=",.0f"),
                 alt.Tooltip("valor_real:Q", title="valor real (R$)", format=",.0f")],
    ).properties(title=f"{titulo} · {ano_fim}", height=380)
    if metrica == "indice_equidade":
        barras += alt.Chart(pd.DataFrame({"x": [1]})).mark_rule(strokeDash=[4, 4], color="#666") \
            .encode(x="x:Q")
    c1.altair_chart(barras, width="stretch")

    selecao = alt.selection_point(fields=["perfil"], bind="legend")
    linhas = alt.Chart(base).mark_line(point=alt.OverlayMarkDef(size=70), strokeWidth=2).encode(
        x=alt.X("ano:O", title="Ano de exercício", axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{metrica}:Q", title=titulo),
        color=alt.Color("perfil:N", scale=ESCALA_PERFIS, title="Perfil",
                        legend=alt.Legend(symbolLimit=0)),
        opacity=alt.condition(selecao, alt.value(1), alt.value(0.15)),
        tooltip=["ano", "perfil", alt.Tooltip(f"{metrica}:Q", title=titulo, format=fmt)],
    ).add_params(selecao).properties(title="Evolução (clique na legenda para destacar)", height=380)
    c2.altair_chart(linhas, width="stretch")
    st.caption("Anos disponíveis não são contínuos (2005, 2015, 2023-2025): o eixo é categórico.")
    tabela(base.round(3), "participacao_equidade")

# ---------------------------------------------------------------- aba 2
with aba2:
    ano_funil = st.select_slider("Ano", options=sorted(f_anos), value=ano_fim, key="ano_funil")
    df_f = funil[(funil["ano"] == ano_funil) & ~funil["etapa_carreira"].str.startswith("7.")]
    empilhado = alt.Chart(df_f).mark_bar(stroke="white", strokeWidth=2).encode(
        y=alt.Y("etapa_carreira:N", title=None, sort="ascending",
                axis=alt.Axis(labelLimit=260, labelOverlap=False)),
        x=alt.X("participacao_benef:Q", stack="normalize", title="Composição dos beneficiários",
                axis=alt.Axis(format="%")),
        color=alt.Color("perfil:N", scale=ESCALA_PERFIS, title="Perfil",
                        legend=alt.Legend(symbolLimit=0)),
        order=alt.Order("ordem:Q"),
        tooltip=["etapa_carreira", "perfil",
                 alt.Tooltip("participacao_benef:Q", title="% na etapa", format=".1f"),
                 alt.Tooltip("beneficiarios:Q", format=",.0f")],
    ).transform_calculate(
        ordem=f"indexof({ORDEM_PERFIS}, datum.perfil)"
    ).properties(title=f"Quem está em cada etapa da carreira · {ano_funil}", height=360)
    st.altair_chart(empilhado, width="stretch")

    comp = funil[funil["perfil"].isin([foco, referencia])
                 & funil["ano"].isin({ano_ini, ano_fim})
                 & ~funil["etapa_carreira"].str.startswith(("6.", "7."))]
    linha_funil = alt.Chart(comp).mark_line(point=True, strokeWidth=2).encode(
        x=alt.X("etapa_carreira:N", title=None, axis=alt.Axis(labelAngle=0, labelLimit=140)),
        y=alt.Y("participacao_benef:Q", title="% da etapa"),
        color=alt.Color("perfil:N", title="Perfil",
                        scale=alt.Scale(domain=[foco, referencia],
                                        range=[PERFIS[foco], PERFIS[referencia]])),
        strokeDash=alt.StrokeDash("ano:O", title="Ano", legend=None,
                                  scale=alt.Scale(domain=[ano_ini, ano_fim], range=[[5, 4], [1, 0]])),
        tooltip=["ano", "perfil", "etapa_carreira",
                 alt.Tooltip("participacao_benef:Q", format=".1f")],
    ).properties(title=f"Funil: {foco} × {referencia} ao longo da carreira "
                       f"({ano_ini} tracejado × {ano_fim})" if ano_ini != ano_fim else
                 f"Funil: {foco} × {referencia} ao longo da carreira", height=300)
    st.altair_chart(linha_funil, width="stretch")
    tabela(funil.round(3), "funil_carreira")

# ---------------------------------------------------------------- aba 3
with aba3:
    nivel = "sigla_uf" if (f_regioes or f_ufs) else "regiao"
    st.caption("Mostrando **regiões**. Escolha uma região no filtro lateral para detalhar por UF."
               if nivel == "regiao" else "Mostrando **UFs** da(s) região(ões) selecionada(s).")
    terr = por_perfil([nivel])
    terr = terr[~terr[nivel].isin(["Não informada", "NI", "EX", "Exterior"])]
    terr_fim = terr[(terr["ano"] == ano_fim) & (terr["perfil"] == foco)]
    metrica_t = st.radio("Métrica", ["participacao_benef", "indice_equidade", "valor_medio"],
                         horizontal=True, format_func=lambda m: METRICAS[m][0], key="met3")
    titulo_t, fmt_t = METRICAS[metrica_t]
    mapa = alt.Chart(terr_fim).mark_bar(cornerRadiusEnd=4, color=PERFIS[foco]).encode(
        y=alt.Y(f"{nivel}:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)),
        x=alt.X(f"{metrica_t}:Q", title=titulo_t),
        tooltip=[nivel, alt.Tooltip(f"{metrica_t}:Q", title=titulo_t, format=fmt_t),
                 alt.Tooltip("beneficiarios:Q", format=",.0f")],
    ).properties(title=f"{foco} · {titulo_t} · {ano_fim}", height=max(240, 34 * len(terr_fim)))
    st.altair_chart(mapa, width="stretch")
    tabela(terr.round(3), "territorio")

# ---------------------------------------------------------------- aba 4
with aba4:
    qual = q("SELECT ano, pct_raca_nao_declarada FROM vw_qualidade_raca ORDER BY ano")
    st.altair_chart(alt.Chart(qual).mark_bar(cornerRadiusEnd=4, color="#9a9a9a").encode(
        x=alt.X("ano:O", title="Ano"), y=alt.Y("pct_raca_nao_declarada:Q",
                                               title="% beneficiários sem raça declarada"),
        tooltip=["ano", alt.Tooltip("pct_raca_nao_declarada:Q", format=".1f")],
    ).properties(title="Veracidade: raça/cor não declarada no Lattes", height=260),
        width="stretch")
    st.markdown(
        "- **2005** tem cerca de 1/3 dos beneficiários sem raça declarada: comparações raciais "
        "com 2005 são indicativas, não conclusivas.\n"
        "- **Valor médio** reflete a composição de modalidades (bolsas de PQ valem mais que as de "
        "Iniciação). Use o **funil** para separar acesso ao topo de valor da bolsa.\n"
        "- **Negra** = preta + parda (convenção IBGE). Sexo e raça são autodeclarados no Lattes.\n"
        "- Beneficiários são fracionários: uma pessoa com bolsa por 6 meses conta 0,5 no ano.")
