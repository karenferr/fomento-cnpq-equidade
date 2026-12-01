-- =====================================================================
-- Regras de negócio (camada semântica consumida pelo dashboard)
-- =====================================================================

-- Visão "achatada": fato + todas as dimensões
CREATE OR REPLACE VIEW vw_fomento AS
SELECT
    f.ano,
    s.sexo,
    r.cor_raca,
    r.grupo_racial,
    s.sexo || ' ' || CASE r.grupo_racial
        WHEN 'Negra' THEN 'negra' WHEN 'Branca' THEN 'branca'
        WHEN 'Amarela' THEN 'amarela' WHEN 'Indígena' THEN 'indígena'
        ELSE '(raça não declarada)' END                  AS perfil,
    f.nacionalidade,
    l.pais, l.regiao, l.uf, l.sigla_uf,
    a.grande_area,
    m.linha_fomento, m.cod_modalidade, m.modalidade, m.etapa_carreira,
    o.origem_recurso,
    f.qtd_beneficiarios, f.qtd_bolsas, f.qtd_auxilios,
    f.valor_nominal, f.valor_real
FROM fato_fomento f
JOIN dim_sexo s            ON s.id_sexo = f.id_sexo
JOIN dim_raca r            ON r.id_raca = f.id_raca
JOIN dim_localidade l      ON l.id_localidade = f.id_localidade
JOIN dim_area a            ON a.id_area = f.id_area
JOIN dim_modalidade m      ON m.id_modalidade = f.id_modalidade
JOIN dim_origem_recurso o  ON o.id_origem = f.id_origem;

-- RN1-RN4: participação, valor médio e índice de equidade por sexo x grupo racial
--   participacao_beneficiarios = beneficiários do grupo / total do ano
--   participacao_valor         = valor real do grupo / total do ano
--   valor_medio_real           = valor real / beneficiários
--   indice_equidade            = participacao_valor / participacao_beneficiarios
--                                (1 = recebe na proporção do seu peso; < 1 = sub-financiado)
CREATE OR REPLACE VIEW vw_kpi_interseccional AS
WITH base AS (
    SELECT ano, sexo, grupo_racial,
           SUM(qtd_beneficiarios) AS beneficiarios,
           SUM(valor_real)        AS valor_real
    FROM vw_fomento
    WHERE sexo <> 'Não informado'
    GROUP BY ano, sexo, grupo_racial
)
SELECT ano, sexo, grupo_racial, beneficiarios, valor_real,
       ROUND(100 * beneficiarios / SUM(beneficiarios) OVER (PARTITION BY ano), 2) AS participacao_beneficiarios,
       ROUND(100 * valor_real    / SUM(valor_real)    OVER (PARTITION BY ano), 2) AS participacao_valor,
       ROUND(valor_real / NULLIF(beneficiarios, 0), 2)                         AS valor_medio_real,
       ROUND((valor_real / SUM(valor_real) OVER (PARTITION BY ano))
           / NULLIF(beneficiarios / SUM(beneficiarios) OVER (PARTITION BY ano), 0), 3) AS indice_equidade
FROM base;

-- RN5: funil da carreira científica - composição sexo x raça em cada etapa
CREATE OR REPLACE VIEW vw_funil_carreira AS
WITH base AS (
    SELECT ano, etapa_carreira, sexo, grupo_racial, SUM(qtd_beneficiarios) AS beneficiarios
    FROM vw_fomento
    WHERE sexo <> 'Não informado'
    GROUP BY ano, etapa_carreira, sexo, grupo_racial
)
SELECT ano, etapa_carreira, sexo, grupo_racial, beneficiarios,
       ROUND(100 * beneficiarios / SUM(beneficiarios) OVER (PARTITION BY ano, etapa_carreira), 2)
           AS participacao_na_etapa
FROM base;

-- RN6: qualidade do dado (Veracidade) - % de raça não declarada por ano
CREATE OR REPLACE VIEW vw_qualidade_raca AS
SELECT ano,
       ROUND(100 * SUM(qtd_beneficiarios) FILTER (WHERE grupo_racial = 'Não declarada')
             / SUM(qtd_beneficiarios), 2) AS pct_raca_nao_declarada
FROM vw_fomento
GROUP BY ano;
