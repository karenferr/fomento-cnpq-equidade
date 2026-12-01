"""Configurações compartilhadas do pipeline."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_BRUTOS = RAIZ / "dados" / "brutos"
PASTA_TRATADOS = RAIZ / "dados" / "tratados"
ARQUIVO_IPCA = RAIZ / "dados" / "referencia" / "ipca_anual.csv"
ARQUIVO_TRATADO = PASTA_TRATADOS / "fomento_tratado.parquet"
ARQUIVO_RELATORIO = PASTA_TRATADOS / "relatorio_validacao.json"

# Anos de referência do projeto (comparação 2005 x 2015 x 2025 + série recente)
ANOS_ESPERADOS = [2005, 2015, 2023, 2024, 2025]
ANO_BASE_PRECOS = 2025  # valores reais expressos em R$ de dez/2025

# Nomes originais (export do Painel de Fomento CNPq) -> nomes padronizados
RENOMEAR = {
    "Ano de Exercício": "ano",
    "Nacionalidade": "nacionalidade",
    "Naturalidade": "naturalidade",
    "Linha de Fomento": "linha_fomento",
    "Origem do Recurso": "origem_recurso",
    "Grande Area": "grande_area",
    "Cod Grande Area": "cod_grande_area",
    "Area": "area",
    "Cod Area": "cod_area",
    "Modalidade": "modalidade",
    "Cod Modalidade": "cod_modalidade",
    "Programa": "programa",
    "Cod Categ Nivel": "nivel",
    "Instituição": "instituicao",
    "Sexo": "sexo",
    "Cor ou Raça": "cor_raca",
    "País": "pais",
    "Região": "regiao",
    "Unidade Federação": "uf",
    "Cidade": "cidade",
    "Cod Município IBGE": "cod_municipio_ibge",
    "Data Extração BD PICC": "data_extracao",
    "Quantidade de Auxilio / Ano": "qtd_auxilio_inteiro",
    "Auxílio / Ano": "qtd_auxilios",
    "Benef. Modal / Ano": "qtd_beneficiarios",
    "Bolsa / Ano": "qtd_bolsas",
    "Valor em Real (R$)": "valor_nominal",
    "Valor em Dólar (US$)": "valor_dolar",
}

# LGPD / minimização: campos que, combinados com sexo, raça e instituição,
# permitem reidentificar pessoas em grupos pequenos; ou são redundantes.
COLUNAS_DESCARTADAS = [
    "naturalidade",          # local de nascimento: quase-identificador
    "cidade",                # junto com instituição/área isola indivíduos
    "cod_municipio_ibge",    # idem cidade
    "valor_dolar",           # redundante (derivável do valor em R$)
    "qtd_auxilio_inteiro",   # contagem inteira redundante com qtd_auxilios
    "programa",              # 80 categorias, fora do escopo analítico
    "nivel",                 # nível da bolsa mudou de nomenclatura em 2023
    "area",                  # 111 áreas: granularidade além da análise (usa-se grande área)
    "cod_area",
    "instituicao",           # +1.600 instituições: aumenta risco de reidentificação
]

METRICAS = ["qtd_beneficiarios", "qtd_bolsas", "qtd_auxilios", "valor_nominal"]

DIMENSOES = [
    "ano", "sexo", "cor_raca", "grupo_racial", "nacionalidade",
    "pais", "regiao", "uf", "sigla_uf",
    "cod_grande_area", "grande_area",
    "linha_fomento", "cod_modalidade", "modalidade", "etapa_carreira",
    "origem_recurso",
]

# Raça/cor: padroniza rótulos e agrega pretos + pardos em "Negra" (convenção IBGE)
COR_RACA = {
    "Branca": "Branca",
    "Preta": "Preta",
    "Parda": "Parda",
    "Amarela": "Amarela",
    "Indígena": "Indígena",
    "Não desejo declarar": "Não declarada",
}
GRUPO_RACIAL = {
    "Branca": "Branca",
    "Preta": "Negra",
    "Parda": "Negra",
    "Amarela": "Amarela",
    "Indígena": "Indígena",
    "Não declarada": "Não declarada",
}
SEXOS_VALIDOS = {"Feminino", "Masculino", "Não informado"}

# Etapa da carreira científica (funil), a partir do código da modalidade
ETAPA_CARREIRA = {
    **dict.fromkeys(["IC", "ICJ", "IT", "ITI", "ITC", "IEX"], "1. Iniciação"),
    **dict.fromkeys(["GM"], "2. Mestrado"),
    **dict.fromkeys(["GD", "GDE", "SWE", "SWP", "SWI"], "3. Doutorado"),
    **dict.fromkeys(["PDJ", "PDS", "PDE", "PDI"], "4. Pós-doutorado"),
    **dict.fromkeys(["PQ", "DT", "SR"], "5. Produtividade (PQ/DT)"),
    **dict.fromkeys(["APQ"], "6. Auxílio a projetos"),
}
ETAPA_OUTRAS = "7. Outras modalidades"

SIGLA_UF = {
    "Acre": "AC", "Alagoas": "AL", "Amapá": "AP", "Amazonas": "AM", "Bahia": "BA",
    "Ceará": "CE", "Distrito Federal": "DF", "Espírito Santo": "ES", "Goiás": "GO",
    "Maranhão": "MA", "Mato Grosso": "MT", "Mato Grosso do Sul": "MS",
    "Minas Gerais": "MG", "Pará": "PA", "Paraíba": "PB", "Paraná": "PR",
    "Pernambuco": "PE", "Piauí": "PI", "Rio de Janeiro": "RJ",
    "Rio Grande do Norte": "RN", "Rio Grande do Sul": "RS", "Rondônia": "RO",
    "Roraima": "RR", "Santa Catarina": "SC", "São Paulo": "SP", "Sergipe": "SE",
    "Tocantins": "TO", "Exterior": "EX", "Não informada": "NI",
}
