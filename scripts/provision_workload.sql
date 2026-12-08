\set ON_ERROR_STOP on

-- Run as the service bootstrap user against target or sandbox, never control.
BEGIN;
SET LOCAL statement_timeout = '10s';
SET LOCAL lock_timeout = '3s';
SET LOCAL search_path = pg_catalog, public;

DO $provision$
BEGIN
    IF current_database() <> 'querypilot_workload'
       OR current_user NOT IN ('target_bootstrap', 'sandbox_bootstrap') THEN
        RAISE EXCEPTION 'Provisioning requires a workload database and its bootstrap user';
    END IF;

    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'querypilot_investigator') THEN
        CREATE ROLE querypilot_investigator NOLOGIN INHERIT NOSUPERUSER
            NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    ELSE
        -- Do not silently repurpose an elevated role or one with extra memberships.
        IF EXISTS (
            SELECT FROM pg_roles WHERE rolname = 'querypilot_investigator'
            AND (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
                 OR rolreplication OR rolbypassrls OR NOT rolinherit)
        ) OR EXISTS (
            SELECT FROM pg_auth_members m
            JOIN pg_roles parent ON parent.oid = m.roleid
            JOIN pg_roles member ON member.oid = m.member
            WHERE member.rolname = 'querypilot_investigator'
              AND parent.rolname <> 'pg_read_all_stats'
        ) THEN
            RAISE EXCEPTION 'Existing investigator role has unexpected attributes or memberships';
        END IF;
    END IF;
END
$provision$;

-- A caller may supply a precomputed SCRAM verifier with psql's variable input.
-- Never supply the plaintext password to SQL. Refuse an existing login so this
-- script cannot silently adopt a role with unknown grants or ownership.
\if :{?investigator_verifier}
DO $login_guard$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'querypilot_investigator_login') THEN
        RAISE EXCEPTION 'Investigator login already exists; review it before provisioning';
    END IF;
END
$login_guard$;
SELECT format('CREATE ROLE querypilot_investigator_login LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L', :'investigator_verifier')
WHERE :'investigator_verifier' ~ '^SCRAM-SHA-256\$[0-9]+:[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+:[A-Za-z0-9+/=]+$'
\gexec
DO $login_check$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'querypilot_investigator_login') THEN
        RAISE EXCEPTION 'Invalid investigator SCRAM verifier';
    END IF;
END
$login_check$;
GRANT querypilot_investigator TO querypilot_investigator_login;
\endif

CREATE EXTENSION IF NOT EXISTS pg_stat_statements WITH SCHEMA public;

-- PUBLIC grants also apply to the investigator, so remove creation permissions
-- at their source. Bootstrap database owners keep their provisioning privileges.
REVOKE CREATE, TEMPORARY ON DATABASE querypilot_workload FROM PUBLIC;
REVOKE ALL ON DATABASE querypilot_workload FROM querypilot_investigator;
GRANT CONNECT ON DATABASE querypilot_workload TO querypilot_investigator;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM querypilot_investigator;
GRANT USAGE ON SCHEMA public TO querypilot_investigator;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM querypilot_investigator;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO querypilot_investigator;

/* dont modify this comment
The 5 Permission Levels
Level	How It's Controlled	Available Privileges / Attributes
1. Cluster / Instance	Role Attributes (ALTER ROLE)	SUPERUSER, CREATEDB, CREATEROLE, LOGIN, REPLICATION, BYPASSRLS
2. Database	GRANT ... ON DATABASE	CONNECT, CREATE (create schemas), TEMPORARY (temp tables)
3. Schema	GRANT ... ON SCHEMA	USAGE (enter/look up objects), CREATE (create objects inside)
4. Table / View	GRANT ... ON TABLE	SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN
5. Column	GRANT ... (col) ON TABLE	SELECT, INSERT, UPDATE, REFERENCES
*/

-- Applies to future public tables created by the bootstrap user running this file.
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO querypilot_investigator;
-- Required to see other workload users' query text/query IDs; no write authority.
GRANT pg_read_all_stats TO querypilot_investigator;

-- Keep executable permission checks beside provisioning. Roll back every fixture
-- while retaining the grants above; any failed assertion rolls back the whole run.
SAVEPOINT permission_checks;
CREATE TABLE public.querypilot_permission_probe (id integer PRIMARY KEY);
INSERT INTO public.querypilot_permission_probe VALUES (1);
SELECT 1 AS querypilot_statistics_probe;
SET LOCAL ROLE querypilot_investigator;

DO $verify$
DECLARE
    command text;
BEGIN
    IF (SELECT count(*) FROM public.querypilot_permission_probe) <> 1 THEN
        RAISE EXCEPTION 'Workload SELECT check failed';
    END IF;
    PERFORM * FROM public.pg_stat_statements LIMIT 1;
    IF NOT EXISTS (
        SELECT FROM public.pg_stat_statements
        WHERE query LIKE '%AS querypilot_statistics_probe%'
          AND userid <> (SELECT oid FROM pg_roles WHERE rolname = current_user)
    ) THEN
        RAISE EXCEPTION 'Cross-user statistics visibility check failed';
    END IF;
    RAISE NOTICE 'PASS: workload SELECT and cross-user query statistics';

    FOREACH command IN ARRAY ARRAY[
        'INSERT INTO public.querypilot_permission_probe VALUES (2)',
        'UPDATE public.querypilot_permission_probe SET id = 2',
        'DELETE FROM public.querypilot_permission_probe',
        'TRUNCATE public.querypilot_permission_probe',
        'CREATE TABLE public.querypilot_denied_probe (id integer)',
        'CREATE INDEX querypilot_denied_probe ON public.querypilot_permission_probe (id)',
        'ALTER TABLE public.querypilot_permission_probe ADD COLUMN denied integer',
        'DROP TABLE public.querypilot_permission_probe',
        'CREATE SCHEMA querypilot_denied_probe',
        'CREATE TEMP TABLE querypilot_denied_probe (id integer)'
    ] LOOP
        BEGIN
            EXECUTE command;
            RAISE EXCEPTION 'Permission check unexpectedly allowed: %', command;
        EXCEPTION WHEN insufficient_privilege THEN
            RAISE NOTICE 'PASS: denied %', split_part(command, ' ', 1) || ' ' || split_part(command, ' ', 2);
        END;
    END LOOP;
END
$verify$;

RESET ROLE;
ROLLBACK TO SAVEPOINT permission_checks;
COMMIT;
\echo PASS: workload provisioning committed; permission-check fixtures rolled back.
