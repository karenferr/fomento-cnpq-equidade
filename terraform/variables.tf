variable "aiven_api_token" {
  description = "Token da API Aiven. Defina via variável de ambiente TF_VAR_aiven_api_token."
  type        = string
  sensitive   = true
}

variable "aiven_project" {
  description = "Nome do projeto no console Aiven."
  type        = string
}

variable "service_name" {
  description = "Nome do serviço PostgreSQL."
  type        = string
  default     = "pg-fomento-cnpq"
}

variable "plan" {
  description = "Plano do serviço. Free tier do Aiven for PostgreSQL."
  type        = string
  default     = "free-1-1gb"
}

variable "cloud_name" {
  description = "Nuvem/região. No free tier o Aiven define a nuvem; use a que aparece no console."
  type        = string
  default     = "do-nyc"
}

variable "pg_version" {
  description = "Versão principal do PostgreSQL."
  type        = string
  default     = "17"
}

variable "database_name" {
  description = "Banco da aplicação."
  type        = string
  default     = "fomento"
}

variable "dashboard_user" {
  description = "Usuário somente leitura usado pelo dashboard."
  type        = string
  default     = "dashboard_leitura"
}
