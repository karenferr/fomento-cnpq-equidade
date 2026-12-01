# Auditoria de Viés Étnico-Gênero no Fomento à Pesquisa (CNPq)

**Disciplina:** Big Data e Analytics · UCSAL · Engenharia de Software
**ODS:** 5 (Igualdade de Gênero) e 18 (Igualdade Étnico-Racial)
**Dashboard publicado:** `https://fomento-cnpq-equidade-32b4tdket8cnqjmimixuq2.streamlit.app/`

> **Pergunta de negócio:** o fomento do CNPq chega de forma equitativa a mulheres e pessoas
> negras? Elas recebem uma parte do valor proporcional à sua presença? Conseguem chegar ao topo
> da carreira científica?

---

## Sumário
1. [Arquitetura](#1-arquitetura)
2. [Entendimento do negócio e LGPD](#2-entendimento-do-negócio-e-lgpd)
3. [Dados utilizados (ingestão)](#3-dados-utilizados-ingestão)
4. [Análise dos 5 V's e tipos de dados](#4-análise-dos-5-vs-e-tipos-de-dados)
5. [Tratamento (ETL)](#5-tratamento-etl)
6. [Modelagem e armazenamento](#6-modelagem-e-armazenamento)
7. [Regras de negócio e indicadores](#7-regras-de-negócio-e-indicadores)
8. [Dashboard](#8-dashboard)
9. [Resultados e análise crítica (ODS 5 e 18)](#9-resultados-e-análise-crítica-ods-5-e-18)
10. [Infraestrutura (Terraform) e segurança](#10-infraestrutura-terraform-e-segurança)
11. [Como executar (passo a passo)](#11-como-executar-passo-a-passo)
12. [Limitações](#12-limitações)
13. [Estrutura do repositório](#13-estrutura-do-repositório)

---

## 1. Arquitetura

```mermaid
flowchart LR
    A["Painel de Fomento CNPq<br/>5 exports CSV (UTF-16)<br/>436.885 linhas"] -->|"etl/extrair.py"| B["Ingestão<br/>pandas"]
    B -->|"etl/tratar.py"| C["Tratamento<br/>tipagem · LGPD · IPCA<br/>agregação"]
    C -->|"validação vs total oficial"| D[("fomento_tratado.parquet<br/>113.706 linhas · 1,5 MB")]
    D -->|"etl/carregar.py (COPY)"| E[("Aiven for PostgreSQL<br/>Free Tier · esquema estrela")]
    T["Terraform<br/>aiven provider"] -.->|provisiona| E
    E -->|"usuário somente leitura"| F["Dashboard Streamlit<br/>Streamlit Community Cloud"]
    G["GitHub Actions<br/>testes · terraform validate · carga"] -.-> E
```

| Camada | Tecnologia | Por quê |
|---|---|---|
| Fonte | Painel de Fomento em CT&I (CNPq) | Única base pública de fomento com **sexo e cor/raça** por concessão |
| ETL | Python + pandas | Volume (~437 mil linhas, ~300 MB) cabe em memória; Spark seria superdimensionado |
| Armazenamento intermediário | Parquet | Colunar e compactado: 300 MB → 1,5 MB |
| Banco | Aiven for PostgreSQL (Free Tier) | Dados estruturados e relacionais; SQL com funções de janela para os KPIs |
| IaC | Terraform (provider `aiven/aiven`) | Infraestrutura versionada e reprodutível |
| Visualização | Streamlit + Altair | Python de ponta a ponta, deploy gratuito, consulta o banco em tempo real |
| CI | GitHub Actions | Testes do ETL, validação do Terraform e carga sob demanda |

---

## 2. Entendimento do negócio e LGPD

**Problema interseccional.** Políticas de equidade costumam olhar gênero *ou* raça. Este projeto
cruza os dois (sexo × cor/raça) e mede três coisas:
1. **Acesso:** que parte dos beneficiários cada grupo representa;
2. **Valor:** se o grupo recebe uma parte do dinheiro proporcional à sua presença;
3. **Trajetória:** se o grupo chega ao topo da carreira (bolsas de Produtividade em Pesquisa).

**Valor gerado.** Evidência para órgãos de fomento, universidades e comitês de avaliação
direcionarem ações afirmativas para os pontos do funil onde a desigualdade aparece.

**Conformidade com a LGPD.**
- Os dados são **públicos** (Lei de Acesso à Informação e Política de Dados Abertos), publicados
  pelo CNPq **sem nome nem CPF**.
- Sexo e cor/raça são **autodeclarados** no Currículo Lattes. Cor/raça é dado pessoal
  **sensível** (art. 5º, II, LGPD), por isso aplicamos **minimização** (art. 6º, III):
  - removemos **naturalidade, cidade, código do município, instituição e área específica**;
    combinados com sexo e raça, esses campos poderiam isolar uma pessoa em grupos pequenos;
  - os dados são **agregados** no grão analítico (436.885 → 113.706 linhas);
  - o dashboard mostra apenas **agregados** e acessa o banco com usuário **somente leitura**.

---

## 3. Dados utilizados (ingestão)

| Item | Valor |
|---|---|
| Fonte | Painel de Fomento em Ciência, Tecnologia e Inovação do CNPq: <http://bi.cnpq.br/painel/fomento-cti/> |
| Base de origem | Plataforma Integrada Carlos Chagas (PICC), extração de **11/05/2026** |
| Formato | CSV **UTF-16 LE**, separador **TAB**, 28 colunas, um arquivo por ano, com linha final "Total" |
| Recorte temporal | **2005, 2015, 2023, 2024 e 2025** (comparação de 10 e 20 anos + série recente). 2026 foi excluído porque o ano ainda está incompleto |
| Volume bruto | 5 arquivos, ~295 MB, **436.885 linhas** |
| Integridade | hash SHA-256 de cada arquivo em `dados/brutos/CHECKSUMS.sha256` |

**Como obter os dados.** No painel, escolha o ano em *Ano de Exercício*, clique no ícone de
**download (listagem)**, marque todas as colunas e exporte em CSV. Salve como
`dados/brutos/fomento_<ano>.csv`. Os arquivos brutos não são versionados por causa do tamanho
(ver `.gitignore`). A base **tratada** (`dados/tratados/fomento_tratado.parquet`) está no
repositório, o que permite refazer a carga sem baixar nada.

---

## 4. Análise dos 5 V's e tipos de dados

| V | Neste projeto |
|---|---|
| **Volume** | ~295 MB e 436.885 linhas brutas. O limite de 1 GB do Aiven Free foi respeitado com **minimização de colunas**, **agregação** e **Parquet**: o banco final ocupa **~25 MB** |
| **Variedade** | Dados **estruturados** (tabela de concessões). Metadados **semiestruturados** (relatório de validação em JSON). Formatos heterogêneos: UTF-16/TAB, moeda BR (`R$ 5.600,00`), estornos (`-R$ 1.618,06`), contábil (`($ 608,21)`) |
| **Velocidade** | Processamento em **lote anual** (o CNPq atualiza o painel periodicamente). O pipeline completo roda em ~15 s e a recarga é disparável pelo GitHub Actions (`workflow_dispatch`) |
| **Veracidade** | Os totais tratados **batem exatamente** com a linha "Total" oficial de cada ano (beneficiários e R$). Estornos foram identificados e mantidos. A % de raça **não declarada** é medida por ano (34% em 2005 → 7% em 2025) |
| **Valor** | Indicadores interseccionais (sexo × raça) de acesso, equidade de valor e funil de carreira, ligados às ODS 5 e 18 |

**Classificação dos tipos de dados**
- **Estruturados:** exports do painel (linhas × colunas tipadas) e tabelas do PostgreSQL.
- **Semiestruturados:** `relatorio_validacao.json` (metadados de execução e checagens).
- **Não estruturados:** não utilizados; a fonte não traz texto livre.

---

## 5. Tratamento (ETL)

Código: `etl/extrair.py`, `etl/tratar.py`, `etl/pipeline.py`. Testes: `tests/test_tratar.py`.

| # | Problema identificado | Decisão | Justificativa |
|---|---|---|---|
| 1 | Arquivo em UTF-16 com TAB | Leitura com `encoding="utf-16", sep="\t"` | Formato nativo do export do painel |
| 2 | Linha "Total" ao final de cada arquivo | Separada e **usada como gabarito** de validação | Garante Veracidade: a base tratada precisa reproduzir o total oficial |
| 3 | Números em formato BR (`R$ 5.600,00`, `0,67`) | Conversão para `float` | Tipagem correta para somas e médias |
| 4 | **6 estornos** com valor negativo (`-R$ 1.618,06`) | **Mantidos** como negativos | O total oficial os inclui; descartá-los gerava divergência de R$ 55 mil em 2015 |
| 5 | Quase-identificadores (naturalidade, cidade, município, instituição, área) | **Removidos** | Minimização (LGPD), ver seção 2 |
| 6 | Colunas redundantes (valor em US$, contagem inteira de auxílio, programa, nível) | Removidas | US$ é derivável do R$; o nível das bolsas PQ mudou de nomenclatura em 2023 |
| 7 | Cor/raça "Não desejo declarar" | Padronizada como "Não declarada" e **mantida** | Excluir distorceria os totais; a proporção vira indicador de qualidade |
| 8 | Preta e Parda separadas | Criado `grupo_racial` (Preta + Parda = **Negra**) | Convenção do IBGE; mantém também a raça detalhada |
| 9 | Código da grande área nulo em 2023+ | Recuperado pelo nome em outros anos | Completa a dimensão sem inventar valores |
| 10 | "Lingüística" (grafia antiga) | Corrigido para "Linguística" | Padronização |
| 11 | 136 modalidades | Derivada `etapa_carreira` (Iniciação → Mestrado → Doutorado → Pós-doc → Produtividade) | Permite medir o funil da carreira |
| 12 | Valores de 2005 e 2025 não comparáveis | **Correção pelo IPCA** para R$ de dez/2025 (`valor_real`) | Comparação justa no tempo (fator 2,92 para 2005) |
| 13 | Volume × limite de 1 GB | **Agregação** no grão analítico (436.885 → 113.706 linhas) | Reduz armazenamento e risco de reidentificação |
| 14 | Duplicatas exatas | Verificadas: **0** na base original | Registrado no relatório |

**Resultado da validação** (`dados/tratados/relatorio_validacao.json`):

| Ano | Linhas brutas | Beneficiários | Valor nominal (R$) | Confere com o painel |
|---|---|---|---|---|
| 2005 | 51.565 | 91.686 | 840.924.648,82 | ✅ |
| 2015 | 107.541 | 189.309 | 2.642.045.271,35 | ✅ |
| 2023 | 84.149 | 169.432 | 2.431.511.870,91 | ✅ |
| 2024 | 92.438 | 174.719 | 2.616.329.758,37 | ✅ |
| 2025 | 101.192 | 192.545 | 2.867.546.023,88 | ✅ |

---

## 6. Modelagem e armazenamento

**Por que relacional (PostgreSQL) e não NoSQL?** Os dados são **estruturados e tabulares**, as
perguntas são **agregações e comparações** (GROUP BY, funções de janela) e precisamos de
**integridade referencial**. Um banco de documentos ou de busca textual (OpenSearch) não traria
ganho, porque não há texto livre nem esquema variável.

**Por que esquema estrela?** Separa **o que se mede** (fato: beneficiários, bolsas, auxílios,
R$) de **como se filtra** (dimensões). Isso evita repetir texto em 113 mil linhas e deixa as
consultas do dashboard simples e indexáveis.

```mermaid
erDiagram
    fato_fomento }o--|| dim_ano : ano
    fato_fomento }o--|| dim_sexo : id_sexo
    fato_fomento }o--|| dim_raca : id_raca
    fato_fomento }o--|| dim_localidade : id_localidade
    fato_fomento }o--|| dim_area : id_area
    fato_fomento }o--|| dim_modalidade : id_modalidade
    fato_fomento }o--|| dim_origem_recurso : id_origem
    fato_fomento {
        bigint id_fato PK
        smallint ano FK
        varchar nacionalidade
        numeric qtd_beneficiarios
        numeric qtd_bolsas
        numeric qtd_auxilios
        numeric valor_nominal
        numeric valor_real
    }
    dim_ano {
        smallint ano PK
        numeric ipca_pct
        numeric fator_deflacao
        date data_extracao
    }
    dim_sexo {
        smallint id_sexo PK
        varchar sexo
    }
    dim_raca {
        smallint id_raca PK
        varchar cor_raca
        varchar grupo_racial
    }
    dim_localidade {
        int id_localidade PK
        varchar pais
        varchar regiao
        varchar uf
        char sigla_uf
    }
    dim_area {
        smallint id_area PK
        varchar cod_grande_area
        varchar grande_area
    }
    dim_modalidade {
        smallint id_modalidade PK
        varchar cod_modalidade
        varchar modalidade
        varchar linha_fomento
        varchar etapa_carreira
    }
    dim_origem_recurso {
        smallint id_origem PK
        varchar origem_recurso
    }
```

| Tabela | Linhas | Conteúdo |
|---|---|---|
| `fato_fomento` | 113.706 | Métricas por combinação de dimensões |
| `dim_ano` | 5 | Ano, IPCA, fator de deflação, data da extração |
| `dim_sexo` | 3 | Feminino, Masculino, Não informado |
| `dim_raca` | 6 | Cor/raça declarada + grupo racial |
| `dim_localidade` | 103 | País, região, UF |
| `dim_area` | 12 | Grande área do conhecimento |
| `dim_modalidade` | 136 | Modalidade, linha de fomento, etapa da carreira |
| `dim_origem_recurso` | 3 | CNPq, FNDCT, Outras |

- **Restrições:** `CHECK` (ano válido, beneficiários ≥ 0, fator ≥ 1), `UNIQUE` nas dimensões e
  `FOREIGN KEY` em todas as chaves do fato.
- **Índices:** ano, (sexo, raça), localidade, modalidade e área, que são os filtros do dashboard.
- **Tamanho no banco:** ~25 MB (2,5% do limite de 1 GB).
- **Carga:** `COPY` em **uma transação**, com `TRUNCATE` antes (idempotente) e conferência de
  linhas e totais ao final. Se algo divergir, a transação é desfeita.

**Dicionário de dados: `vw_fomento` (camada semântica consumida pelo dashboard)**

| Campo | Tipo | Descrição |
|---|---|---|
| `ano` | smallint | Ano de exercício do pagamento |
| `sexo` | varchar | Feminino / Masculino / Não informado (autodeclarado no Lattes) |
| `cor_raca` | varchar | Branca, Preta, Parda, Amarela, Indígena, Não declarada |
| `grupo_racial` | varchar | Branca, **Negra** (Preta + Parda), Amarela, Indígena, Não declarada |
| `nacionalidade` | varchar | Brasileira / Estrangeira |
| `pais`, `regiao`, `uf`, `sigla_uf` | varchar | Destino da concessão (região "Exterior" para bolsas fora do país) |
| `grande_area` | varchar | Grande área do conhecimento (árvore do CNPq) |
| `linha_fomento` | varchar | Bolsas de formação; Apoio a projetos; Cooperação internacional; Divulgação científica |
| `cod_modalidade`, `modalidade` | varchar | Ex.: IC – Iniciação Científica, PQ – Produtividade em Pesquisa |
| `etapa_carreira` | varchar | 1. Iniciação · 2. Mestrado · 3. Doutorado · 4. Pós-doutorado · 5. Produtividade (PQ/DT) · 6. Auxílio a projetos · 7. Outras |
| `origem_recurso` | varchar | CNPq, FNDCT, Outras |
| `qtd_beneficiarios` | numeric | Beneficiários-ano (fracionário: 6 meses de bolsa = 0,5) |
| `qtd_bolsas` | numeric | Bolsas-ano |
| `qtd_auxilios` | numeric | Auxílios-ano |
| `valor_nominal` | numeric | R$ pagos no ano (pode ser negativo em estornos) |
| `valor_real` | numeric | R$ corrigidos pelo IPCA para dez/2025 |

---

## 7. Regras de negócio e indicadores

Implementadas em SQL (`sql/02_views.sql`) e replicadas no dashboard, sempre respeitando os
filtros escolhidos.

| Regra | Fórmula | Leitura |
|---|---|---|
| **RN1 – Participação nos beneficiários** | beneficiários do grupo ÷ total do ano × 100 | Acesso |
| **RN2 – Participação no valor** | valor real do grupo ÷ valor real total × 100 | Quanto do dinheiro chega ao grupo |
| **RN3 – Valor médio real** | valor real ÷ beneficiários | Valor médio por pessoa |
| **RN4 – Índice de equidade** | RN2 ÷ RN1 | **1,00** = recebe na proporção do seu peso; **< 1** = sub-financiado |
| **RN5 – Funil da carreira** | participação do grupo **dentro** de cada etapa | Onde o grupo "some" na carreira |
| **RN6 – Gap de valor médio** | (RN3 do grupo foco ÷ RN3 da referência − 1) × 100 | Diferença percentual de valor médio |
| **RN7 – Qualidade racial** | beneficiários com raça não declarada ÷ total | Confiabilidade das comparações raciais |
| **RN8 – Correção monetária** | valor × Π(1 + IPCA) dos anos seguintes até 2025 | R$ comparáveis entre anos |

**Os 4 KPIs do dashboard** (grupo em foco e grupo de referência são escolhidos pelo usuário;
padrão: mulher negra × homem branco):
1. **Participação nos beneficiários** (RN1), com variação em p.p. desde o primeiro ano filtrado;
2. **Índice de equidade** (RN4), com variação;
3. **Gap de valor médio** em relação ao grupo de referência (RN6);
4. **Presença no topo (PQ/DT)** e a queda em p.p. em relação à Iniciação Científica (RN5).

---

## 8. Dashboard

**Acesso:** `https://fomento-cnpq-equidade-32b4tdket8cnqjmimixuq2.streamlit.app/`. Para rodar localmente: `streamlit run dashboard/app.py`.

- **Conexão direta** com o PostgreSQL no Aiven a cada interação (cache de 5 min), usando o
  usuário **somente leitura** `dashboard_leitura`.
- **Filtros cruzados:** ano, região → **UF (drill-down)**, grande área, linha de fomento,
  etapa da carreira, inclusão de bolsas no exterior.
- **Seletores dinâmicos:** grupo em foco, grupo de referência e métrica (participação nos
  beneficiários, participação no valor, valor médio ou índice de equidade).
- **Abas:**
  - Participação e equidade: barras por perfil e evolução no tempo;
  - Funil da carreira: composição de cada etapa e trajetória foco × referência;
  - Território: regiões, com drill-down por UF;
  - Qualidade dos dados.
- **Acessibilidade:** cor fixa por perfil (a cor segue o grupo, não a posição), legenda em
  todos os gráficos, tooltip, tabela de dados e download em CSV em cada aba.

![Participação e equidade](docs/img/dashboard_equidade.png)
![Funil da carreira](docs/img/dashboard_funil.png)
![Território](docs/img/dashboard_territorio.png)

---

## 9. Resultados e análise crítica (ODS 5 e 18)

Valores para todas as regiões, incluindo bolsas no exterior. R$ de dez/2025.

**1. Mulheres já são maioria entre os beneficiários, mas não no dinheiro (ODS 5).**
Em 2025, mulheres eram **52,9%** dos beneficiários, mas receberam **45,0%** do valor. Em 2005
eram 47,5% e 39,5%. A presença cresceu; a diferença entre presença e dinheiro continua em
cerca de 8 pontos.

**2. Mulheres negras são o grupo mais sub-financiado (ODS 5 + 18).**

| Grupo | Part. beneficiários 2015 → 2025 | Part. valor 2025 | Índice de equidade 2025 | Valor médio 2025 |
|---|---|---|---|---|
| Mulher negra | 13,6% → **18,7%** | 12,9% | **0,69** | R$ 10.300 |
| Homem negro | 12,9% → 14,6% | 13,4% | 0,92 | R$ 13.633 |
| Mulher branca | 30,7% → 30,2% | 28,0% | 0,93 | R$ 13.775 |
| Homem branco | 29,9% → 27,0% | 33,8% | **1,25** | R$ 18.661 |

O acesso de mulheres negras cresceu 5 p.p. em 10 anos, mas o índice de equidade praticamente
não mudou (0,68 em 2015 → 0,69 em 2025). Elas recebem **cerca de 45% menos por pessoa** que
homens brancos.

**3. O funil explica o gap: o topo da carreira continua branco e masculino.**

| Etapa (2025) | Mulheres negras | Homens brancos | Mulheres (total) | Negros (total) |
|---|---|---|---|---|
| Iniciação Científica | **22,8%** | 22,9% | 57,8% | 38,2% |
| Mestrado | 21,6% | 23,6% | 57,0% | 37,9% |
| Doutorado | 18,5% | 26,1% | 52,9% | 35,6% |
| Pós-doutorado | 15,0% | 25,0% | 54,4% | 29,1% |
| Produtividade (PQ/DT) | **3,9%** | **43,3%** | 35,8% | 13,2% |

Na base, mulheres negras e homens brancos têm a mesma presença (≈23%). No topo, homens
brancos são **11 vezes** mais presentes. Entre 2015 e 2025, a presença de pessoas negras no
topo subiu de 9,2% para 13,2%, mas a de mulheres no topo ficou parada (35,0% → 35,8%). O
valor médio menor é, em grande parte, efeito de **composição**: as bolsas de PQ valem mais e
quase não chegam a mulheres negras.

**4. Áreas exatas são o gargalo mais estreito.** Entre as bolsas PQ/DT de 2025, mulheres negras
são 2,0% em Engenharias e 2,7% em Ciências Exatas e da Terra, contra 6,7% em Ciências Humanas.

**5. Contexto: o fomento encolheu.** Em valores reais, o total pago caiu de **R$ 4,35 bi
(2015)** para **R$ 2,87 bi (2025)**. A ampliação do acesso aconteceu num orçamento menor.

**Recomendações:** ações afirmativas nas chamadas de **pós-doutorado e PQ**, que é onde o funil
se fecha; metas por área (exatas e engenharias); monitoramento contínuo deste painel a cada
nova extração.

---

## 10. Infraestrutura (Terraform) e segurança

`terraform/` provisiona no Aiven:
- `aiven_pg.fomento`: serviço PostgreSQL no **Free Tier** (1 CPU, 1 GB RAM, 1 GB disco);
- `aiven_pg_database.fomento`: banco dedicado `fomento`;
- `aiven_pg_user.dashboard`: usuário `dashboard_leitura` com **apenas SELECT**
  (`sql/03_permissoes.sql`, aplicado na carga).

**Gestão de segredos**

| Segredo | Onde fica | Nunca em |
|---|---|---|
| Token da API Aiven | variável `TF_VAR_aiven_api_token` | código, `.tfvars` versionado |
| Senha do administrador | `.env` local / GitHub Secrets (carga) | repositório |
| Senha do dashboard | Streamlit Cloud → *Secrets* | repositório |
| Estado do Terraform (contém senhas) | máquina local | repositório (`*.tfstate` no `.gitignore`) |

- `.gitignore` bloqueia `.env`, `secrets.toml`, `*.tfvars`, `*.tfstate` e dados brutos.
- Arquivos `*.example` mostram o formato sem valores reais.
- **Menor privilégio:** a carga usa o administrador; o dashboard usa só leitura.
- Conexões com `sslmode=require`.

---

## 11. Como executar (passo a passo)

Pré-requisitos: Python 3.12+, Terraform 1.5+, conta no Aiven, conta no GitHub e no Streamlit
Community Cloud. Comandos em **PowerShell**, a partir da raiz do projeto.

### 11.1 Ambiente Python
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q tests
```

### 11.2 Provisionar o banco (Terraform)
1. No console do Aiven: *User information → Tokens → Generate token*.
2. Configure e aplique:
```powershell
$env:TF_VAR_aiven_api_token = "COLE_O_TOKEN"
cd terraform
copy terraform.tfvars.example terraform.tfvars   # edite aiven_project
terraform init
terraform plan
terraform apply
terraform output                                  # host, porta, banco, usuários
terraform output -raw pg_admin_password
terraform output -raw dashboard_password
cd ..
```
> **O Free Tier permite 1 serviço PostgreSQL por organização.** Se já existir um serviço
> gratuito, apague-o no console antes do `apply` ou importe-o:
> `terraform import aiven_pg.fomento NOME_DO_PROJETO/NOME_DO_SERVICO`.
> Se o `apply` recusar o plano ou a nuvem, use os valores mostrados no console
> (variáveis `plan` e `cloud_name`).

### 11.3 ETL e carga
```powershell
copy .env.example .env      # preencha com os valores do terraform output (usuário admin)
python -m etl.pipeline      # só se tiver baixado os brutos; o .parquet já está no repo
python -m etl.carregar      # cria tabelas, views e permissões e carrega 113.706 fatos
```

### 11.4 Dashboard
- **Local:** crie `.streamlit/secrets.toml` a partir do `.example` (usuário `dashboard_leitura`)
  e rode `streamlit run dashboard/app.py`.
- **Publicar:** em <https://share.streamlit.io>: *New app* → repositório → arquivo
  `dashboard/app.py` → *Advanced settings → Secrets*: cole o conteúdo do
  `secrets.toml.example` preenchido → *Deploy*. Depois, cole o link no topo deste README.

> O Free Tier do Aiven pode **desligar o serviço por inatividade**. Antes da apresentação,
> confira no console se ele está *Running*.

---

## 12. Limitações

- **Autodeclaração:** sexo e cor/raça vêm do Lattes. Em 2005, **34%** não declararam raça,
  então comparações raciais com 2005 são indicativas.
- **Composição:** o valor médio reflete o mix de modalidades. Por isso o funil é a leitura
  principal de desigualdade, e não o valor da bolsa.
- **Sem população de referência:** o projeto compara grupos entre si dentro do fomento, não com
  a população de pesquisadores elegíveis.
- **Anos não contínuos:** 2005, 2015 e 2023–2025; a série não mostra o que aconteceu entre eles.
- **Correção monetária aproximada:** IPCA anual (dez/dez), tratando cada ano como preços de
  dezembro.
- **Sexo binário** no cadastro de origem; a base não permite análise de identidade de gênero.

---

## 13. Estrutura do repositório

```text
.
├── .github/workflows/ci.yml      # testes, terraform validate, carga sob demanda
├── .streamlit/                   # config do tema + exemplo de secrets
├── dados/
│   ├── brutos/                   # exports do CNPq (não versionados) + CHECKSUMS.sha256
│   ├── referencia/ipca_anual.csv # IPCA anual (IBGE)
│   └── tratados/                 # fomento_tratado.parquet + relatorio_validacao.json
├── dashboard/app.py              # aplicação Streamlit
├── docs/                         # imagens do dashboard e roteiro do pitch
├── etl/                          # config, extrair, tratar, pipeline, carregar
├── sql/                          # 01_schema, 02_views (regras de negócio), 03_permissoes
├── terraform/                    # main.tf, variables.tf, outputs.tf, tfvars.example
├── tests/                        # testes do ETL (pytest)
├── .env.example
├── requirements.txt
└── README.md
```

**Fontes:** CNPq, Painel de Fomento em CT&I e Guia do Usuário (2023); IBGE, IPCA (série anual,
2025 = 4,26%); Lei nº 13.709/2018 (LGPD); Aiven, documentação do Free Tier.
