# =====================================================================
# Infraestrutura como Código - camada de dados no Aiven (Free Tier)
# Provisiona: serviço PostgreSQL + banco da aplicação + usuário só-leitura
# para o dashboard (princípio do menor privilégio).
# =====================================================================

terraform {
  required_version = ">= 1.5"
  required_providers {
    aiven = {
      source  = "aiven/aiven"
      version = ">= 4.0.0, < 5.0.0"
    }
  }
}

# O token NUNCA fica no código: vem de TF_VAR_aiven_api_token (ver README)
provider "aiven" {
  api_token = var.aiven_api_token
}

resource "aiven_pg" "fomento" {
  project      = var.aiven_project
  service_name = var.service_name
  cloud_name   = var.cloud_name
  plan         = var.plan

  # Free tier: 1 CPU, 1 GB RAM, 1 GB disco, 1 nó, até 20 conexões
  termination_protection = false

  pg_user_config {
    pg_version = var.pg_version
  }
}

# Banco dedicado ao projeto (separado do defaultdb)
resource "aiven_pg_database" "fomento" {
  project       = aiven_pg.fomento.project
  service_name  = aiven_pg.fomento.service_name
  database_name = var.database_name
}

# Usuário usado pelo dashboard: recebe apenas SELECT (ver sql/03_permissoes.sql)
resource "aiven_pg_user" "dashboard" {
  project      = aiven_pg.fomento.project
  service_name = aiven_pg.fomento.service_name
  username     = var.dashboard_user
}
