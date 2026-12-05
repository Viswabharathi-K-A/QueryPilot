\set ON_ERROR_STOP on

-- Model derived from pgbench account/history concepts, not its built-in workload.
-- Adapted from https://www.postgresql.org/docs/17/pgbench.html — account/history
-- vocabulary and the 100,000-account starting scale; data and queries are original.
-- Manual bootstrap operation only. No existing objects are replaced or reset.
SET statement_timeout = '60s';
SET lock_timeout = '3s';
SET datestyle = 'ISO, YMD';
BEGIN;
SET LOCAL search_path = pg_catalog, public;
DO $guard$
BEGIN
    IF current_database() <> 'querypilot_workload'
       OR current_user NOT IN ('target_bootstrap', 'sandbox_bootstrap') THEN
        RAISE EXCEPTION 'Seed requires a local workload database and bootstrap user';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'querypilot_investigator') THEN
        RAISE EXCEPTION 'Run provision_workload.sql first';
    END IF;
END
$guard$;

-- Unconditional CREATE deliberately refuses a rerun or partial name collision.
CREATE TABLE public.qp_accounts (
    aid integer PRIMARY KEY,
    bid integer NOT NULL CHECK (bid BETWEEN 1 AND 10),
    abalance integer NOT NULL,
    filler text NOT NULL
);
CREATE TABLE public.qp_history (
    hid integer PRIMARY KEY,
    aid integer NOT NULL REFERENCES public.qp_accounts(aid),
    delta integer NOT NULL,
    mtime timestamp without time zone NOT NULL,
    filler text NOT NULL
);
INSERT INTO public.qp_accounts
SELECT n, (n - 1) / 10000 + 1, n % 20001 - 10000, repeat('a', 84)
FROM generate_series(1, 100000) AS n;
INSERT INTO public.qp_history
SELECT n, (n::bigint * 7919 % 100000 + 1)::integer, n % 201 - 100,
       timestamp '2026-01-01 00:00:00' + n * interval '1 second', repeat('h', 64)
FROM generate_series(1, 300000) AS n;
ANALYZE public.qp_accounts;
ANALYZE public.qp_history;

-- Verify grants inherited from provisioning, real data and representative results.
SET LOCAL ROLE querypilot_investigator;
DO $checks$
BEGIN
    IF (SELECT count(*) FROM public.qp_accounts) <> 100000
       OR (SELECT count(*) FROM public.qp_history) <> 300000
       OR (SELECT abalance FROM public.qp_accounts WHERE aid = 42) <> -9958
       OR (SELECT count(*) FROM public.qp_history WHERE aid = 42) <> 3
       OR (SELECT array_agg(hid ORDER BY mtime DESC, hid DESC)
           FROM public.qp_history WHERE aid = 42) <> ARRAY[224839, 124839, 24839]
       OR (SELECT count(*) FROM public.qp_accounts WHERE bid = 3) <> 10000
       OR (SELECT sum(abalance) FROM public.qp_accounts WHERE bid = 3) <> -50005000 THEN
        RAISE EXCEPTION 'Workload data or investigator SELECT assertion failed';
    END IF;
END
$checks$;
RESET ROLE;
COMMIT;

-- Stable ordered fingerprints cover all column values; compare across services.
SELECT 'accounts' AS dataset, count(*) AS rows,
       md5(string_agg(md5(ROW(aid, bid, abalance, filler)::text), '' ORDER BY aid)) AS fingerprint
FROM public.qp_accounts
UNION ALL
SELECT 'history', count(*),
       md5(string_agg(md5(ROW(hid, aid, delta, mtime, filler)::text), '' ORDER BY hid))
FROM public.qp_history;

SET statement_timeout = '10s';
SET lock_timeout = '3s';
SET ROLE querypilot_investigator;
-- Q1: investigation query. Only primary-key indexes exist; history aid is unindexed.
SELECT hid, delta, mtime FROM public.qp_history
WHERE aid = 42 ORDER BY mtime DESC, hid DESC LIMIT 10;
EXPLAIN (COSTS OFF)
SELECT hid, delta, mtime FROM public.qp_history
WHERE aid = 42 ORDER BY mtime DESC, hid DESC LIMIT 10;
-- Q2: protected point read; Q3: protected aggregate.
SELECT abalance FROM public.qp_accounts WHERE aid = 42;
SELECT count(*), sum(abalance) FROM public.qp_accounts WHERE bid = 3;
RESET ROLE;
\echo PASS: workload v1 committed; fingerprints and representative reads emitted.
