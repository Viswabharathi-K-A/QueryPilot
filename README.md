# QueryPilot

An original CSCI 599 Assignment 4 capstone: investigate PostgreSQL workloads,
measure candidate indexes in isolation, revise unsuccessful proposals, and apply
verified changes only after human approval.

## Current status

Only the database deployment configuration exists. There is no application,
agent, initialized database, workload, restricted executor, or measured result yet.
No advanced feature is claimed as implemented. See [progress](docs/PROGRESS.md).

## Architecture and deployment rationale

The intended application is a small FastAPI web service with one bounded LangGraph
agent and a restricted executor process. Python, psycopg, pytest, server-rendered
HTML, and PostgreSQL are the planned stack; dependencies and model provider have
not been selected or installed.

| Database service | Intended responsibility | Current configuration |
|---|---|---|
| `control` | Findings, approvals, measurements, workflow checkpoints | Separate volume and internal network; 0.5 CPU, 384 MiB memory limit |
| `target` | Synthetic workload; read-only investigation and approved index deployment | Separate volume and internal network; 1 CPU, 512 MiB memory limit |
| `sandbox` | Reproducible workload copy and index experiments | Separate volume and internal network; same workload settings and limits as target |

Separate PostgreSQL instances make the experiment boundary explicit and prevent
accidental connection to another database in the same cluster. No database ports
are published. Later application services must join only the networks they need.
All services still share a host: this is not protection against host administrators
or shared hardware contention. Benchmarks will run sequentially.

Local Docker Compose is justified under assignment section 4's alternative
deployment provision: reproducible isolated database instances fit this workflow,
durable named volumes preserve state across container replacement, and the source
and recorded demo can show operation without a public endpoint.

All services pin `postgres:17.12-bookworm`, a supported PostgreSQL 17 minor
release. The tag is not an immutable image digest; image availability and runtime
compatibility remain unverified. Target and sandbox preload `pg_stat_statements`
and enable query identifiers. Creating the extension in each database is future
work; preloading alone does not create it.

Bootstrap users created by the PostgreSQL image are superusers. They are for
initial provisioning only and must never become agent or executor credentials.
Restricted roles, schema initialization, timeouts, and executor policy are pending.
Separate password variables require nonempty values but do not enforce uniqueness;
operators must supply three distinct passwords.

## Setup and validation

Requirements: Docker Desktop with Linux containers and Compose, adequate available
RAM, and sufficient space in Docker's actual disk image location. The initial
machine inspection found about 3 GiB free RAM and only 13.8 GiB free on C:, so
verify Docker resources before any image pull. Database memory limits total
1,408 MiB, excluding the Docker VM and future application processes; these are
small starting limits, not demonstrated capacity.

From the repository root, validate structure without credentials or a daemon:

```powershell
docker compose config --no-interpolate --quiet
```

For a future approved startup, supply these variables through a secure local
process environment or secret-management workflow:

- `QUERYPILOT_CONTROL_PASSWORD`
- `QUERYPILOT_TARGET_PASSWORD`
- `QUERYPILOT_SANDBOX_PASSWORD`

Do not store real passwords in source, command history, screenshots, or logs.
Use `docker compose config --quiet` to validate resolved configuration without
printing credentials. Environment-based bootstrap credentials are visible to
Docker administrators; they are not a production secret manager.

## Run and persistence

Runtime has not been tested. After environment inspection, provisioning design,
and explicit approval, the intended database startup command is:

```powershell
docker compose up -d control target sandbox
docker compose ps
```

Do not run this as part of the current configuration-only cycle. It may download
images and creates services, networks, and volumes. There is no web application
command yet. Health checks use `pg_isready`: readiness does not prove password
authentication, role restrictions, extension installation, or workload correctness.

Named volumes mount at `/var/lib/postgresql/data`. Ordinary container replacement
and `docker compose down` retain those volumes; `docker compose down --volumes`
destroys them. Do not use volume deletion as a routine reset. Volumes are not
backups, and persistence across restart/recreation still needs runtime evidence.
Bootstrap password environment changes do not rotate passwords in an existing
initialized volume.

## Requirements and evidence register

The original [assignment](docs/Assignment_4_Description.pdf) is authoritative.
The supplied [mapping template](docs/Capability-to-Code-Map.md) is preserved.

| Requirement | Reference | Planned verification | Status |
|---|---|---|---|
| Original application; complexity at least Assignment 3 | Sections 1–2, 8 | Original implementation and comparison of meaningful workflows | Planned; prior complexity comparison pending |
| Multi-step planning and self-correction | Section 2 | Actual failed candidate, interpretation, revision, bounded stop | Not implemented |
| Human approval | Section 2 | Web approval/rejection, restart/resume, exact-candidate executor checks | Not implemented |
| Long-term memory | Sections 2, 4 | Restart survival and relevant findings reused in a new session | Not implemented |
| Deployment and durable state | Section 4 | Startup, isolation, restart/recreation tests | Configuration only |
| Enforceable guardrails | Section 5 | Restricted roles, structured validation, budgets, stale/replay denial | Not implemented |
| Quantitative evaluation | Sections 5–6 | Equivalent workloads; unchanged, single-pass and iterative comparisons; raw metrics | Not implemented |
| Three real prompt injections | Sections 5–6 | Exact injected text, operating-agent traces, mitigations and retests | Not run |
| Failure modes and costs | Sections 5–6 | Observed failures; tokens/session and estimated deployment cost/week | Not measured |
| Submission | Section 6 | Source/map; 5–10 minute MP4; 10+ slides covering five topics; report | Pending |
| Individual process log and attribution | Sections 6–7 | 200–300 words; actual AI use, verification and personal learning | Pending |

## Capability-to-Code Map

Line references identify configuration, not proof of runtime behavior. Refresh
them as files change and before submission. Test and demo evidence are pending
unless explicitly noted.

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | Long-term findings memory — planned | None | None | No persistence or reuse implemented |
| Advanced Feature 2 | Planning with self-correction — planned | None | None | No agent implemented |
| Advanced Feature 3 | Web HITL — planned | None | None | No approval or executor implemented |
| Guardrail 1 | Separate internal networks and no published database ports — configured | compose.yaml L3–75 | services; networks | Static configuration only; runtime isolation and least-privilege roles unverified |
| Adversarial Evals | Three actual prompt injections — planned | None | None | No attack traces |
| Evaluation Harness | Reproducible workload comparison — planned | None | None | No measurements |
| Deployment / Persistence | Three PostgreSQL services and distinct named volumes — configured | compose.yaml L3–80 | services; volumes | Static validation only; image pull, startup and restart survival unverified |

## Reference documentation

- [PostgreSQL version support](https://www.postgresql.org/support/versioning/)
- [Docker Compose service configuration](https://docs.docker.com/reference/compose-file/services/)
- [Docker Desktop resource and storage settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)

AI assistance is being used for development. The individual process log must
disclose actual use and verification; personal learning must come from the author.
