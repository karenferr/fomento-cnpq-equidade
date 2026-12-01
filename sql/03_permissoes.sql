-- Menor privilégio: o usuário do dashboard só pode LER.
-- O usuário é criado pelo Terraform (aiven_pg_user.dashboard).
-- Executado automaticamente pela carga (etl/carregar.py); ignorado se o usuário não existir.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dashboard_leitura') THEN
        EXECUTE format('GRANT CONNECT ON DATABASE %I TO dashboard_leitura', current_database());
        GRANT USAGE ON SCHEMA public TO dashboard_leitura;
        GRANT SELECT ON ALL TABLES IN SCHEMA public TO dashboard_leitura;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO dashboard_leitura;
        RAISE NOTICE 'Permissões de leitura concedidas a dashboard_leitura.';
    ELSE
        RAISE NOTICE 'Usuário dashboard_leitura não existe; permissões não aplicadas.';
    END IF;
END $$;
