# Roteiro do pitch: 10 minutos

**Equipe:** 4 pessoas (P1–P4). Ajustem os nomes. Ensaiem com cronômetro.
**Antes de começar:** serviço Aiven *Running*, dashboard aberto numa aba, terminal com
`terraform output` pronto e o README aberto no GitHub.

| Tempo | Quem | Bloco |
|---|---|---|
| 0:00–1:30 | P1 | Problema e contexto social |
| 1:30–3:30 | P2 | Arquitetura em nuvem e Terraform |
| 3:30–5:30 | P3 | Critérios de inclusão/exclusão e tratamento |
| 5:30–8:30 | P4 | Demonstração ao vivo do dashboard |
| 8:30–10:00 | P1 | Decisões técnicas, aprendizados e fechamento |

---

## 1. Problema e contexto social (P1, 1:30)
- "Mulheres já são maioria entre os bolsistas do CNPq. Então o problema de gênero na ciência
  acabou?"
- Pergunta do projeto: **o fomento chega de forma equitativa a mulheres e pessoas negras, e
  elas chegam ao topo da carreira?**
- ODS 5 (gênero) e ODS 18 (étnico-racial): a análise é **interseccional**, sexo × raça.
- Base: Painel de Fomento do CNPq, com **437 mil registros** de 2005, 2015 e 2023–2025.

## 2. Arquitetura em nuvem (P2, 2:00)
- Mostrar o diagrama do README (seção 1): CNPq → ETL Python → Parquet → PostgreSQL Aiven →
  Streamlit.
- Abrir `terraform/main.tf`: serviço PG Free Tier, banco `fomento` e usuário
  **somente leitura** para o dashboard.
- No terminal: `terraform plan` (mostra "No changes") e `terraform output` (sem exibir senhas).
- Segurança: token em `TF_VAR_`, senhas em `.env` e Secrets, `.gitignore`, menor privilégio.
- Por que relacional e esquema estrela: dados estruturados, agregações, integridade (seção 6).

## 3. Inclusão, exclusão e tratamento (P3, 2:00)
- **Incluído:** todas as concessões dos 5 anos, todas as linhas de fomento.
- **Excluído / recortado:**
  - 2026 (ano incompleto);
  - naturalidade, cidade, instituição e área (**LGPD: minimização**);
  - US$ (redundante).
- **Destaques do tratamento:**
  - Encontramos **estornos negativos**: sem eles os totais não batiam. Mantidos.
  - **Validação:** os 5 anos batem **centavo por centavo** com o total oficial do painel.
  - **IPCA:** R$ de 2005 × 2,92 para comparar com 2025.
  - **Agregação:** 437 mil → 114 mil linhas; o banco usa ~25 MB dos 1 GB.
- 5 V's em uma frase cada (seção 4). Veracidade: raça não declarada caiu de 34% para 7%.

## 4. Demonstração ao vivo (P4, 3:00)
Roteiro de cliques:
1. **KPIs** (padrão mulher negra × homem branco):
   - participação de 18,7% (+11,5 p.p. desde 2005);
   - índice de equidade 0,68;
   - valor médio cerca de 45% menor;
   - **3,9% no topo** contra cerca de 23% na Iniciação.
2. Aba **Participação e equidade**: trocar a métrica para **Índice de equidade** e mostrar a
   linha tracejada em 1,0. Homem branco acima, mulher negra abaixo.
3. Aba **Funil da carreira**: as barras mostram o laranja/amarelo dominando o topo; a linha
   mostra a mulher negra caindo de 22,8% para 3,9%.
4. **Filtro** Grande área = Engenharias: o topo cai para cerca de 2%.
5. Aba **Território**: escolher a região Nordeste no filtro → **drill-down por UF**.
6. Trocar o **grupo em foco** para "Homem negro" para mostrar a interatividade.
7. Dizer: "cada clique é uma consulta SQL no PostgreSQL do Aiven agora".

## 5. Decisões técnicas e aprendizados (P1, 1:30)
- **pandas e não Spark:** o volume cabe em memória; Spark seria custo sem ganho.
- **Agregar antes de carregar:** resolve o limite de 1 GB e reduz o risco de reidentificação.
- **Validar contra o total oficial:** foi isso que revelou os estornos.
- **Desafios:**
  - o painel Power BI de Chamadas PQ não permitia exportação, e por isso trocamos de fonte;
  - o arquivo vem em UTF-16 com moeda BR;
  - o Free Tier do Aiven permite só 1 serviço e hiberna quando fica parado.
- **Achado principal:** o acesso melhorou, a equidade não. O gargalo está na passagem do
  pós-doutorado para a Produtividade.
- Encerrar com a recomendação: ações afirmativas nas chamadas de **pós-doc e PQ**.

---

## Perguntas prováveis da banca
- **"Por que não usar OpenSearch/NoSQL?"** Não há texto livre nem esquema variável; as
  perguntas são agregações relacionais.
- **"O valor médio menor é discriminação?"** Não diretamente: é efeito de composição
  (modalidades). Por isso o funil é o indicador central.
- **"E quem não declarou raça?"** Mantido como categoria própria e monitorado (aba Qualidade).
- **"Como garantem que os dados estão certos?"** Conferência automática com a linha "Total"
  oficial de cada ano e testes com pytest no GitHub Actions.
- **"E a LGPD, se os dados já são públicos?"** Cor/raça é dado sensível; aplicamos
  minimização, agregação e acesso somente leitura.
