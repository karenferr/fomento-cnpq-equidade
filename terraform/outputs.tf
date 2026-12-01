output "pg_host" {
  description = "Host do PostgreSQL (PGHOST)."
  value       = aiven_pg.fomento.service_host
}

output "pg_port" {
  description = "Porta do PostgreSQL (PGPORT)."
  value       = aiven_pg.fomento.service_port
}

output "pg_database" {
  description = "Banco da aplicação (PGDATABASE)."
  value       = aiven_pg_database.fomento.database_name
}

output "pg_admin_user" {
  description = "Usuário administrador (usado só pela carga do ETL)."
  value       = aiven_pg.fomento.service_username
}

output "pg_admin_password" {
  description = "Senha do administrador. Ver com: terraform output -raw pg_admin_password"
  value       = aiven_pg.fomento.service_password
  sensitive   = true
}

output "dashboard_user" {
  description = "Usuário somente leitura do dashboard."
  value       = aiven_pg_user.dashboard.username
}

output "dashboard_password" {
  description = "Senha do usuário do dashboard. Ver com: terraform output -raw dashboard_password"
  value       = aiven_pg_user.dashboard.password
  sensitive   = true
}
