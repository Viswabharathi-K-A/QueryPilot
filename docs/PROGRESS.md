# QueryPilot progress

Updated: 2026-12-03 (America/Los_Angeles).

## Completed

- Read AGENTS.md, all 13 assignment pages, and the official mapping template.
- Inspected the initial repository and local environment without changing services.
- Created the approved three-file deployment foundation: compose.yaml, README.md,
  and this file. No application implementation or database initialization yet.
- Implemented scripts/verify_databases.ps1 for approved startup, authenticated
  settings checks, and marker survival across container replacement. Runtime
  success remains unverified. README includes usage and incremental code mapping.
- Corrected credential loading: Compose resolves root .env or explicit -EnvFile,
  with process-variable precedence; resolved secrets are kept out of output.
- Added .gitignore for local environment secrets, Python artifacts and editor files;
  git check-ignore confirms .env is ignored; placeholder examples remain eligible.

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
- No containers started, images pulled, dependencies installed, performance
  measurements collected, or advanced features demonstrated.
- New script parses successfully in Windows PowerShell; Compose structural
  validation passed. Sandboxed execution failed to access Docker; an approved
  outside-sandbox check confirmed a Linux engine. Outside-sandbox script run
  exited 1 at missing credential variables before startup or database writes.
- Credential-loading correction: syntax and read-only preflight tests passed for
  root .env resolution and explicit -EnvFile with synthetic process overrides
  triggering duplicate-password rejection. No containers started in these tests.

## Decisions

- Preserve the official documents; maintain the actual capability map in README.
- Plan one agent, minimal HTML/FastAPI, restricted executor, PostgreSQL persistence.
- Configure separate control, target and sandbox services, networks and volumes.
- Pin postgres:17.12-bookworm; target/sandbox share settings and resource limits.
- Use bootstrap superusers only for future provisioning; restricted roles pending.
- Approved cycle permits database startup and verification writes/recreation.
  Runtime is blocked by missing credentials; model/provider selection is separate.

## Blockers and unknowns

- User added local .env credentials; file contents have not been displayed.
  Credential resolution passed; full runtime verification remains pending.
- Docker needs outside-sandbox access; disk location and available runtime memory
  remain unconfirmed (current host resource queries were inconclusive).
- Image availability and all runtime networking, authentication and durability checks.
- Provider access, structured tool support, quotas, token reporting and cost.
- Submission deadline, Assignment 3 complexity comparison, external spending limit.

## Next steps (require a new approved cycle)

- Supply bootstrap credentials securely and finish the already approved runtime
  verification; do not put values in source or chat. Preserve any existing data.
- Propose restricted-role/extension provisioning as the next implementation cycle.
- Then define workload provenance, evaluation thresholds and reproducible baseline.
