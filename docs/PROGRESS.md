# QueryPilot progress

Updated: 2026-12-01 (America/Los_Angeles).

## Completed

- Read AGENTS.md, all 13 assignment pages, and the official mapping template.
- Inspected the initial repository and local environment without changing services.
- Created the approved three-file deployment foundation: compose.yaml, README.md,
  and this file. No application implementation or database initialization yet.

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
- Reviewed the three added files and refreshed capability-map line references.
  No Git diff is available because the directory is not a Git repository.
- Docker configuration access warning remains; no daemon needed for these checks.
- No containers started, images pulled, dependencies installed, performance
  measurements collected, or advanced features demonstrated.

## Decisions

- Preserve the official documents; maintain the actual capability map in README.
- Plan one agent, minimal HTML/FastAPI, restricted executor, PostgreSQL persistence.
- Configure separate control, target and sandbox services, networks and volumes.
- Pin postgres:17.12-bookworm; target/sandbox share settings and resource limits.
- Use bootstrap superusers only for future provisioning; restricted roles pending.
- Keep runtime actions and model/provider selection outside this approved cycle.

## Blockers and unknowns

- Docker engine access, Linux backend, disk location and available runtime memory.
- Image availability and all runtime networking, authentication and durability checks.
- Provider access, structured tool support, quotas, token reporting and cost.
- Submission deadline, Assignment 3 complexity comparison, external spending limit.

## Next steps (require a new approved cycle)

- Inspect Docker runtime readiness and model-access feasibility without secret output.
- Agree on a small provisioning/runtime cycle before starting any services.
- Then define workload provenance, evaluation thresholds and reproducible baseline.
