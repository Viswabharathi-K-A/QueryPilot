# QueryPilot progress

Updated: 2026-12-04 (America/Los_Angeles).

## Completed

- Added scripts/seed_workload.sql: deterministic 100,000-account/300,000-history
  fixture, investigator assertions, fingerprints and three representative reads.
  Static review only; database execution pending. README defines measurement rules
  and maps the fixture. Original reference documents remain unchanged.

- Read AGENTS.md, all 13 assignment pages, and the official mapping template.
- Inspected the initial repository and local environment without changing services.
- Created the approved three-file deployment foundation: compose.yaml, README.md,
  and this file. No application implementation or database initialization yet.
- Implemented scripts/verify_databases.ps1 for approved startup, authenticated
  settings checks, and marker survival across container replacement. Full runtime
  verification passed December 3, 2026. README includes usage and incremental code mapping.
- Corrected credential loading: Compose resolves root .env or explicit -EnvFile,
  with process-variable precedence; resolved secrets are kept out of output.
- Added .gitignore for local environment secrets, Python artifacts and editor files;
  git check-ignore confirms .env is ignored; placeholder examples remain eligible.
- Provisioned pg_stat_statements and NOLOGIN querypilot_investigator permission
  role on target/sandbox using scripts/provision_workload.sql. Application logins,
  control-state schema, executor and workload remain pending.

## Evidence

- Initial environment: Windows 11, 12 logical CPUs, 15.78 GiB RAM (about 3 GiB
  free), GTX 1650 Ti 4 GiB; A: about 321 GiB free, C: about 13.8 GiB free.
- Python 3.13.5 and pytest available; FastAPI, psycopg and LangGraph absent.
- Docker CLI and Compose available; engine unreachable during initial inspection.
- Local Ollama endpoint responds; tool calling and model suitability untested.
- Compose structural and placeholder-resolved validation passed (exit 0).
- Static checks passed: distinct networks/volumes/credentials, no published ports,
  image parity, resource limits/health checks, and target/sandbox setting parity.
- Missing-password validation rejected all three individually absent variables.
- Foundation committed as 6b0e0d8; repository now supports Git diff review.
- Docker configuration access warning remains; no daemon needed for these checks.
- No application dependencies installed, performance measurements collected, or
  advanced features demonstrated.
- New script parses successfully in Windows PowerShell; Compose structural
  validation passed. Sandboxed execution failed to access Docker; an approved
  outside-sandbox check confirmed a Linux engine. Outside-sandbox script run
  exited 1 at missing credential variables before startup or database writes.
- Credential-loading correction: syntax and read-only preflight tests passed for
  root .env resolution and explicit -EnvFile with synthetic process overrides
  triggering duplicate-password rejection. No containers started in these tests.

- Full script exited 0 using local .env: control, target and sandbox authenticated,
  settings checks passed, container IDs changed, and all markers survived
  replacement. Verification tables removed; services remain running.
- Provisioning SQL ran twice per workload database (four exit-0 runs): each passed
  workload SELECT and cross-user query-statistics reads; all ten write/DDL probes
  were denied. Test fixtures rolled back; grants committed. Tests use SET ROLE in
  bootstrap sessions, not independent application-login authentication.
- Post-commit inspection confirmed both workload roles have no login or elevated
  flags, extensions exist, and probe tables are absent. Control has neither the
  investigator role nor extension. Diff whitespace check passed.

## Decisions

- Preserve the official documents; maintain the actual capability map in README.
- Plan one agent, minimal HTML/FastAPI, restricted executor, PostgreSQL persistence.
- Configure separate control, target and sandbox services, networks and volumes.
- Pin postgres:17.12-bookworm; target/sandbox share settings and resource limits.
- Bootstrap superusers are for manual provisioning only. The investigator role
  has public-table SELECT and pg_read_all_stats; no login, ownership or write grant.
- Default SELECT grants cover public tables made by the executing bootstrap user;
  future owners need explicit defaults. PUBLIC loses database CREATE/TEMPORARY
  and public-schema CREATE on workload databases. Extra future privileges or
  side-effecting functions require separate review and deterministic tool policy.
- Approved cycle permits database startup and verification writes/recreation.
  Runtime verification is complete; model/provider selection is separate.

## Blockers and unknowns

- December 4: Docker Linux engine unavailable both inside and outside sandbox.
  Approved seed execution, cross-service equivalence and safe-rerun tests blocked.
  Independent Python calculation confirmed Q1 IDs 224839/124839/24839, Q2 -9958,
  and Q3 sum -50005000; these are expectations, not PostgreSQL test results.

- User added local .env credentials; file contents have not been displayed.
  Credential resolution and full runtime verification passed.
- Docker needs outside-sandbox access; disk location and available runtime memory
  remain unconfirmed (current host resource queries were inconclusive).
- Runtime network-isolation and independent application-login checks are pending.
- Provider access, structured tool support, quotas, token reporting and cost.
- Submission deadline, Assignment 3 complexity comparison, external spending limit.

## Next steps (require a new approved cycle)

- Finish the approved seed/runtime verification when Docker is available. Then
  implement a baseline harness under a new approval; write probe/reset still pending.
- Verify provider/tool-calling feasibility before agent integration; application
  logins, control persistence and restricted executor require separate cycles.
