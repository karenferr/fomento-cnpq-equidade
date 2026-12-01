-- =====================================================================
-- Auditoria de Viés Étnico-Gênero no Fomento à Pesquisa (CNPq)
-- Modelo dimensional (esquema estrela) - PostgreSQL (Aiven)
-- Grão do fato: ano x sexo x cor/raça x nacionalidade x localidade x
--               grande área x modalidade x origem do recurso
-- =====================================================================

CREATE TABLE IF NOT EXISTS dim_ano (
    ano             SMALLINT PRIMARY KEY CHECK (ano BETWEEN 2000 AND 2100),
    ipca_pct        NUMERIC(6,2),
    fator_deflacao  NUMERIC(10,6) NOT NULL CHECK (fator_deflacao >= 1),
    data_extracao   DATE
);

CREATE TABLE IF NOT EXISTS dim_sexo (
    id_sexo  SMALLINT PRIMARY KEY,
    sexo     VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_raca (
    id_raca       SMALLINT PRIMARY KEY,
    cor_raca      VARCHAR(20) NOT NULL UNIQUE,
    grupo_racial  VARCHAR(20) NOT NULL   -- Preta + Parda = Negra (convenção IBGE)
);

CREATE TABLE IF NOT EXISTS dim_localidade (
    id_localidade  INTEGER PRIMARY KEY,
    pais           VARCHAR(60) NOT NULL,
    regiao         VARCHAR(20) NOT NULL,
    uf             VARCHAR(40) NOT NULL,
    sigla_uf       CHAR(2)     NOT NULL,
    UNIQUE (pais, regiao, uf)
);

CREATE TABLE IF NOT EXISTS dim_area (
    id_area          SMALLINT PRIMARY KEY,
    cod_grande_area  VARCHAR(10) NOT NULL,
    grande_area      VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_modalidade (
    id_modalidade   SMALLINT PRIMARY KEY,
    cod_modalidade  VARCHAR(10)  NOT NULL,
    modalidade      VARCHAR(80)  NOT NULL,
    linha_fomento   VARCHAR(80)  NOT NULL,
    etapa_carreira  VARCHAR(40)  NOT NULL,
    UNIQUE (cod_modalidade, modalidade, linha_fomento)
);

CREATE TABLE IF NOT EXISTS dim_origem_recurso (
    id_origem       SMALLINT PRIMARY KEY,
    origem_recurso  VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fato_fomento (
    id_fato            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ano                SMALLINT NOT NULL REFERENCES dim_ano (ano),
    id_sexo            SMALLINT NOT NULL REFERENCES dim_sexo (id_sexo),
    id_raca            SMALLINT NOT NULL REFERENCES dim_raca (id_raca),
    id_localidade      INTEGER  NOT NULL REFERENCES dim_localidade (id_localidade),
    id_area            SMALLINT NOT NULL REFERENCES dim_area (id_area),
    id_modalidade      SMALLINT NOT NULL REFERENCES dim_modalidade (id_modalidade),
    id_origem          SMALLINT NOT NULL REFERENCES dim_origem_recurso (id_origem),
    nacionalidade      VARCHAR(20) NOT NULL,
    qtd_beneficiarios  NUMERIC(14,4) NOT NULL CHECK (qtd_beneficiarios >= 0),
    qtd_bolsas         NUMERIC(14,4) NOT NULL,   -- estornos podem gerar fração negativa
    qtd_auxilios       NUMERIC(14,4) NOT NULL,
    valor_nominal      NUMERIC(16,2) NOT NULL,   -- pode ser negativo (estornos)
    valor_real         NUMERIC(16,2) NOT NULL    -- R$ de dez/2025 (IPCA)
);

-- Índices nos filtros mais usados pelo dashboard
CREATE INDEX IF NOT EXISTS ix_fato_ano          ON fato_fomento (ano);
CREATE INDEX IF NOT EXISTS ix_fato_sexo_raca    ON fato_fomento (id_sexo, id_raca);
CREATE INDEX IF NOT EXISTS ix_fato_localidade   ON fato_fomento (id_localidade);
CREATE INDEX IF NOT EXISTS ix_fato_modalidade   ON fato_fomento (id_modalidade);
CREATE INDEX IF NOT EXISTS ix_fato_area         ON fato_fomento (id_area);
