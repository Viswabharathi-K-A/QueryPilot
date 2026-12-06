# QueryPilot progress

Updated: 2026-12-04 (America/Los_Angeles).

## Completed

- Added scripts/measure_baseline.py: standard-library read-only server execution
  timing for Q1–Q3, fixed fixture/settings validation, three rounds per service,
  raw JSON plans/results, warm-ups and nearest-rank P50/P95. No model involved.

- Added scripts/seed_workload.sql: deterministic 100,000-account/300,000-history
  fixture, investigator assertions, fingerprints and three representative reads.
  Verified on target/sandbox December 4. README defines measurement rules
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
  control-state schema and executor remain pending.

## Evidence

- December 4 baseline harness exited 0: 1,800 measured + 180 warm-ups across six
  rounds; all results correct and fingerprints/schema/settings unchanged.
  Target Q1 P50 86.828–93.625 ms, P95 98.857–203.365 ms; substantial noise,
  not optimization evidence. Full per-round table and artifact SHA256 in README.
  Raw JSON: C:\Users\viswa\AppData\Local\Temp\querypilot-baseline-9853be3c63b1460c84e20a6c213510e3.json
  (temporary local artifact; retain in final submission evidence bundle).
- Offline checks passed for parsing, percentile math, warm-up exclusion, missing
  samples, incorrect result order, command failures and evidence overwrite refusal.
  Independently checked all raw sample counts/results/percentiles and unchanged
  fixtures; eight altered-fixture checks rejected. Actual unavailable-service
  run exited 1 without evidence or service changes. No prompt-injection claim.

- December 4: existing services started healthy. Seed exited 0 on target/sandbox;
  all investigator assertions passed. Q1 IDs 224839/124839/24839, Q2 -9958 and
  Q3 count/sum 10000/-50005000 matched. Q1 uses parallel sequential scans.
  Columns and primary-key-only indexes match. Reruns both refused existing tables
  (exit 3); full-content fingerprints unchanged and equal across services:
  accounts d0d6eeff4e7ff47511893d5e763c3395 (100000 rows),
  history d4639c11b227f70aa9dae315a8feeb95 (300000 rows).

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
- No application dependencies installed or advanced features demonstrated.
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

- Docker availability blocker resolved December 4; outside-sandbox access required.

- User added local .env credentials; file contents have not been displayed.
  Credential resolution and full runtime verification passed.
- Docker needs outside-sandbox access; disk location and available runtime memory
  remain unconfirmed (current host resource queries were inconclusive).
- Runtime network-isolation and independent application-login checks are pending.
- Provider access, structured tool support, quotas, token reporting and cost.
- Submission deadline, Assignment 3 complexity comparison, external spending limit.

## Next steps (require a new approved cycle)

- Baseline evidence review complete. Sandbox write probe/reset and candidate
  comparisons require a new cycle; retain temporary raw evidence before submission.
- Verify provider/tool-calling feasibility before agent integration; application
  logins, control persistence and restricted executor require separate cycles.
