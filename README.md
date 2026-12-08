# QueryPilot

An original CSCI 599 Assignment 4 capstone: investigate PostgreSQL workloads,
measure candidate indexes in isolation, revise unsuccessful proposals, and apply
verified changes only after human approval.

## Current status

The three databases run and preserve data across container replacement. Target
and sandbox have query statistics and a tested read-only investigation role.
There is no application, agent or restricted executor yet. The deterministic
workload is seeded and verified on target and sandbox. A read-only server execution
time baseline harness is implemented; it does not evaluate optimizations yet.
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
release. The tag is not an immutable image digest; the configured image ran
successfully in the December 3, 2026 verification. Target and sandbox preload `pg_stat_statements`
and enable query identifiers. The provisioning SQL creates the extension in each
workload database; preloading alone does not create it.

Bootstrap users created by the PostgreSQL image are superusers. They are for
initial provisioning only and must never become agent or executor credentials.
The investigation role and workload schema are provisioned; application logins,
runtime tool budgets, and executor policy are pending.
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
process environment, a local untracked `.env` file, or secret-management workflow:

- `QUERYPILOT_CONTROL_PASSWORD`
- `QUERYPILOT_TARGET_PASSWORD`
- `QUERYPILOT_SANDBOX_PASSWORD`

Do not store real passwords in source, command history, screenshots, or logs.
Use `docker compose config --quiet` to validate resolved configuration without
printing credentials. Environment-based bootstrap credentials are visible to
Docker administrators; they are not a production secret manager.

## Run and persistence

Database startup and container-replacement persistence passed verification on
December 3, 2026. The database startup command is:

```powershell
docker compose up -d control target sandbox
docker compose ps
```

Startup may download images and creates services, networks, and volumes. There
is no web application command yet. Health checks use `pg_isready`: readiness does not prove password
authentication, role restrictions, extension installation, or workload correctness.

Named volumes mount at `/var/lib/postgresql/data`. Ordinary container replacement
and `docker compose down` retain those volumes; `docker compose down --volumes`
destroys them. Do not use volume deletion as a routine reset. Volumes are not
backups. Marker survival across container replacement passed verification.
Bootstrap password environment changes do not rotate passwords in an existing
initialized volume.

### Database verification

Set the three distinct bootstrap password variables in the repository-root `.env`
file or current process environment, then run from the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify_databases.ps1
```

The script uses the repository-root `.env` even when launched from another
directory. To select another file, append `-EnvFile C:\path\to\local.env` (relative
paths resolve from your current directory). An explicitly selected missing file
fails immediately. Process variables override file values, following Compose's
interpolation rules. Compose parses quoting and interpolation; use single quotes
around literal passwords containing `$` or `#`. Keep this file out of Git.
The resolved configuration is captured in memory to check password presence and
uniqueness; it is never printed or written to disk. Changing `.env` does not
rotate passwords already stored in initialized databases.

The execution-policy override applies only to this child process. The script
locates compose.yaml relative to itself. It requires a reachable Linux Docker
engine, validates credentials are present and distinct without printing them,
validates Compose configuration, and starts the three services with a 180-second
readiness limit. Each database connection uses TCP password authentication and
checks the database/user identity and PostgreSQL 17 version. Target and sandbox
must agree on version, preloaded libraries and query-ID settings; the latter two
must be `pg_stat_statements` and `on`. This does not create the extension.

For example, a run creates `public.querypilot_verify_<random GUID>` in control,
target and sandbox and inserts its unique marker. It recreates all three
containers without removing named volumes, confirms that container IDs changed,
then reads back the same markers. Only after all checks pass does it drop that
run's verification tables. Services remain running. This interrupts existing
connections: run it only against these local development databases while idle.

Failures exit with status 1, preserve volumes, and identify the generated table
name if cleanup may be needed. Native command output is suppressed to avoid
credential disclosure; no automatic reset or recovery is attempted. SQL statements
have a 10-second timeout and lock waits a 3-second timeout. Bootstrap superusers
are used solely for this provisioning check, never as future agent credentials.

Validation on December 3, 2026: PowerShell syntax and Compose structure checks
passed. Using the local .env and Docker outside the execution sandbox, the full
script exited 0: all three databases authenticated, expected settings passed,
container IDs changed and all markers survived replacement. Verification tables
were removed and services remain running.
This script supports assignment section 4 deployment evidence; it does not
demonstrate agent long-term memory, network isolation or restricted permissions.

### Workload statistics and investigation permissions

After database startup, apply the SQL from the repository root in PowerShell:

```powershell
$sql = Get-Content scripts/provision_workload.sql -Raw
$connection = 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
foreach ($service in @('target', 'sandbox')) {
    $sql | docker compose exec -T $service sh -c $connection
    if ($LASTEXITCODE -ne 0) { throw "Provisioning failed for $service" }
}
```

This is manual local provisioning with bootstrap credentials already inside each
container. It is not an agent tool. The SQL rejects other database/user names,
creates `pg_stat_statements`, and creates `querypilot_investigator` as a NOLOGIN
role: a reusable set of permissions without a password or direct connection.
An existing role with elevated attributes or unexpected memberships is rejected.
Application logins and their membership will be provisioned separately.

The role receives CONNECT, public-schema USAGE, SELECT on existing public tables,
and SELECT by default on future public tables created by the executing bootstrap
user. Tables created by other owners or in other schemas need separate grants.
It inherits `pg_read_all_stats` to inspect other users' query text and query IDs.
This exposes workload SQL across the local cluster; use these permissions only
for the intended synthetic workloads. See the PostgreSQL 17 documentation for
[statistics visibility](https://www.postgresql.org/docs/17/pgstatstatements.html)
and [default grants](https://www.postgresql.org/docs/17/sql-alterdefaultprivileges.html).

Database CREATE/TEMPORARY and public-schema CREATE are revoked from PUBLIC,
because every role inherits PUBLIC grants. Direct database, public-schema and
table privileges for the investigator are reset before granting read access.
Bootstrap owners retain provisioning authority. This affects all ordinary roles
in these two local databases; it does not alter control. It does not audit every
possible inherited privilege or ownership change introduced by an administrator.
Do not grant this role object ownership, additional memberships, or access to
side-effecting functions. Deterministic tool validation and restricted application
logins are still required before exposing an operating agent.

Each run includes permission tests in the same transaction. A savepoint marks
where test fixtures begin. As bootstrap, the script creates and seeds a probe
table, then switches to the investigator role. Reading its row and another user's
statistics must succeed. INSERT, UPDATE, DELETE, TRUNCATE, table/index/schema/temp
creation, ALTER TABLE and DROP TABLE must each fail with insufficient privilege.
Unexpected success or another error aborts provisioning. On success the script
switches back, rolls back to the savepoint to remove all fixtures, and commits
only provisioning. A pre-existing probe table causes a safe failure, not deletion.
Statements have a 10-second timeout and lock waits a 3-second timeout.

December 3, 2026: the SQL exited 0 twice on target and twice on sandbox. Each of
the four runs passed both read checks and all ten denial checks. These exercise
PostgreSQL permissions using SET ROLE in a bootstrap session; authentication as
an independent application login is not yet tested. This supplies deterministic
guardrail evidence for assignment section 5, not the required real prompt-injection
attacks. Workload verification and evaluation harnesses are described below.

### Reproducible workload v1

`scripts/seed_workload.sql` creates 100,000 accounts and 300,000 history rows
using fixed integer formulas and a fixed timestamp origin, without randomness.
This custom workload derives its account/history concepts and starting account
scale from [PostgreSQL 17 pgbench](https://www.postgresql.org/docs/17/pgbench.html).
It is not the standard pgbench transaction suite or a TPC-B compliance claim.
The SQL includes source attribution; include it in the final process log too.
Only primary-key indexes are seeded.

After provisioning, run manually against these local development services:

```powershell
$sql = Get-Content scripts/seed_workload.sql -Raw
$connection = 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
foreach ($service in @('target', 'sandbox')) {
    $sql | docker compose exec -T $service sh -c $connection
    if ($LASTEXITCODE -ne 0) { throw "Seed failed for $service; inspect before retrying" }
}
```

Each service is seeded in its own transaction. No tables are dropped or replaced.
A rerun fails on an existing table name and rolls back that transaction. If target
succeeds and sandbox fails, target stays seeded: diagnose and run only the missing
service. No automatic cleanup or reset is provided. The script requires workload
database/bootstrap identity and the investigator role. Setup statements have a
60-second limit; sample reads have a 10-second limit; lock waits have a three-second
limit. Failure after COMMIT leaves the data committed: inspect before retrying.

Before COMMIT, assertions run as the investigator; failures roll back the seed.
After COMMIT, ordered full-content MD5 fingerprints and row counts are emitted;
they must match across services. These detect accidental fixture differences,
not adversarial tampering. Confirm matching table definitions and only primary-key
indexes before measurement too.

| Query | Purpose | Expected result |
|---|---|---|
| Q1: latest history for account 42 | Index investigation; also emits EXPLAIN | IDs 224839, 124839, 24839 in order |
| Q2: balance for account 42 | Protected primary-key read | -9958 |
| Q3: branch 3 count and balance sum | Protected aggregate | 10,000 rows; sum -50,005,000 |

Measurement contract, defined before candidate testing; read-only baseline harness
implemented below; sandbox candidate comparison verified below:

- Compare unchanged, single-pass LLM and iterative workflows from identical logical
  data/schema/index state, with identical task parameters and acceptance rules.
- Run services sequentially with one client initially. Use warm-cache comparisons:
  10 warm-up executions then 100 measured executions per query, in three paired
  baseline/candidate rounds with alternating order. Report raw samples, every round,
  P50/P95 and variation. Do not claim cold-cache performance.
- Require exact ordered result equivalence, at least 20% lower Q1 P50 in each pair,
  no more than 10% P95 regression for either protected read, and no more than 10%
  write-throughput regression in each pair. Errors or missing measurements cannot
  pass. These are project thresholds, not assignment requirements.
- A future write probe will use a fixed sequence of account updates/history inserts,
  identical transaction boundaries and equivalent starting state in sandbox-only
  baseline/candidate runs. Restore the original fixture between runs. This write
  probe now uses rolled-back batches in the sandbox candidate harness below;
  require verified runtime results before accepting an optimization.
- Record throughput, index bytes, outputs, dataset version/counts/fingerprints,
  hardware, image/version/settings, commands, date, sample sizes, model/settings,
  investigation time and tokens alongside raw samples. Candidate comparisons pending.

December 4, 2026: Docker became reachable and all three existing services started
healthy. Target and sandbox each seeded successfully (exit 0), including all
investigator assertions and expected query results. Both Q1 plans use parallel
sequential scans. Column definitions and primary-key-only index definitions match.
Both reruns refused the existing accounts table (exit 3); subsequent full-content
fingerprints and row counts remained identical on both services:

| Dataset | Rows | Fingerprint before and after refused rerun |
|---|---|---|
| accounts | 100000 | d0d6eeff4e7ff47511893d5e763c3395 |
| history | 300000 | d4639c11b227f70aa9dae315a8feeb95 |

Investigator assertions use SET ROLE in bootstrap sessions, not independent login
authentication. At that point, no candidate index had been tested.
This supports the evaluation design in assignment sections 5–6. The later sandbox
experiment below tested and removed one candidate; the target remains unchanged.

### Read-only baseline measurements

Run after seeding, with Docker available and both workload services already running:

```powershell
$baselineOutput = Join-Path $env:TEMP ('querypilot-baseline-' + [guid]::NewGuid().ToString('N') + '.json')
python -B scripts/measure_baseline.py --output $baselineOutput
```

Python's standard library is sufficient; no package installation is needed. The
output must be a new file in an existing directory; existing evidence is refused.
The script finds Compose and the default `.env` relative to the repository, even
when launched elsewhere. Optional `--env-file` selects another environment file;
process variables retain Compose precedence. Passwords stay inside containers.
Native error output is suppressed; failures return exit 1 without a valid baseline.
The harness does not start services, reset data or install indexes.

`run_sql` runs only fixed SQL via container-local psql, switches to the investigator
role, and starts an explicit read-only transaction. Each statement has a 10-second
timeout and a three-second lock timeout. Docker calls are bounded to 180 seconds;
the whole run has a 15-minute budget. Bootstrap authentication is a temporary manual
harness mechanism, not an application security boundary or independent-login test.
PostgreSQL may update statistics and cache state during these reads.

`validate_fixture` rejects incorrect fingerprints/counts, unexpected columns,
constraints or indexes, and mismatched target/sandbox settings before measurement.
Target runs first, then sandbox, using one client and three rounds each. Every round
runs Q1, Q2, Q3 in that order, with 10 warm-ups followed by 100 measured executions
per query. This yields 300 measured samples per query per service, or 1,800 total.
Warm-ups are retained in JSON but excluded from summaries. Before/after fixture
checks must match. Keep databases idle: these checks cannot detect a concurrent
writer that changes and restores data entirely between fingerprint checks.

Each sample records a separate ordered result check and an
`EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON)` execution of the original
query. Incorrect results or missing samples fail the run. Result checking itself
warms the cache before every timed execution. The reported metric is PostgreSQL's
Execution Time in milliseconds, excluding planning, Docker/client/network overhead
and result serialization. EXPLAIN instrumentation still adds overhead; this is
not end-to-end user latency or throughput. See the
[PostgreSQL EXPLAIN documentation](https://www.postgresql.org/docs/17/sql-explain.html).
Future comparisons must use the same measurement method.

JSON retains full plans/buffers, actual query results, warm-up and measured records,
per-round P50/P95/min/max, fingerprints, UTC timestamps, PostgreSQL settings,
Docker engine CPU/RAM, container limits/image ID and client platform/Python version.
Percentiles use nearest rank (`ceil(p * sample_count)` in sorted samples). LLM model
is null and tokens are zero because no model participates. Docker VM resources are
recorded; host hardware/storage provenance still needs the final evaluation report.
Keep the raw JSON with evaluation artifacts for submission; temporary files are
not durable repository evidence. This harness supports assignment sections 5–6,
but this baseline harness does not measure write overhead, throughput or agent
success. The separate sandbox comparison below adds a limited write-cost proxy.

Baseline evidence, December 4, 2026 (Los Angeles), 01:26:37–01:29:47 UTC on
December 5: all six rounds completed, with 1,800 measured and 180 warm-up records.
Each measured cell below summarizes 100 executions; times are milliseconds.
All 1,980 result checks passed; before/after fingerprints, schema and settings
matched. This is one baseline session, not evidence of optimization success.

| Service | Round | Q1 P50 / P95 | Q2 P50 / P95 | Q3 P50 / P95 |
|---|---|---|---|---|
| target | 1 | 93.625 / 186.018 | 0.031 / 0.093 | 22.898 / 69.339 |
| target | 2 | 89.155 / 203.365 | 0.025 / 0.058 | 9.718 / 17.510 |
| target | 3 | 86.828 / 98.857 | 0.026 / 0.034 | 10.414 / 20.548 |
| sandbox | 1 | 86.591 / 101.345 | 0.026 / 0.070 | 13.154 / 27.540 |
| sandbox | 2 | 94.330 / 184.463 | 0.026 / 0.065 | 14.886 / 28.336 |
| sandbox | 3 | 104.858 / 202.218 | 0.026 / 0.043 | 12.670 / 23.469 |

Substantial variation remains even with warm-cache execution. Parallel query
workers sharing each container's one-CPU quota and other host activity are possible
contributors, not verified causes. Paired candidate comparisons must preserve and
report this variability; this run does not justify changing resource settings.
Docker Desktop 29.2.1 reports 12 CPUs and 8,205,320,192 bytes VM RAM. Each workload
container has a one-CPU quota and 512 MiB limit; both used the same image ID.

Raw evidence is local, outside the repository:
`C:\Users\viswa\AppData\Local\Temp\querypilot-baseline-9853be3c63b1460c84e20a6c213510e3.json`
(8,025,797 bytes; SHA256
`05e273be27631ba3ea75649dce7244b6d65cf64a4f507bcdeae0747038f9d5f4`).
Retain it in the eventual submission evidence bundle; the README table alone does
not replace raw evidence. Offline checks covered JSON parsing, percentile math,
warm-up exclusion, missing samples, incorrect result order, command failures and
overwrite refusal. Independent inspection of the real JSON checked all sample
counts, results, per-round percentiles and unchanged fixtures; eight altered-fixture
checks were rejected. A real run against a nonexistent Compose project exited 1
without producing evidence or starting services. These are harness checks, not
the assignment's required operating-agent prompt injection attacks.

### Fixed sandbox candidate experiment

`scripts/measure_candidate.py` is a manual, fixed-SQL experiment for assignment
sections 5–6, not an agent tool or target executor. Run only while the sandbox is
idle, with no concurrent experiment or schema changes:

```powershell
python -B scripts/measure_candidate.py --output evidence/candidate-run.json
```

The output path must not exist. Docker and the seeded sandbox must already be
running; the script does not start services. It uses the repository `.env` with
Compose's process-variable precedence. No new dependencies are required.
Every privileged connection checks `sandbox_bootstrap` and `querypilot_workload`;
the write helper rejects service names other than `sandbox`. Authentication still
uses bootstrap credentials inside the container. These are manual harness checks,
not a substitute for future restricted application credentials and executor policy.

The fixed candidate is a B-tree on history `(aid, mtime DESC, hid DESC)` named
`querypilot_experiment_history`. Initial fixture validation and relation-name checks
refuse unexpected schema or collisions. Three pairs alternate unchanged/indexed,
indexed/unchanged, unchanged/indexed. Each phase reuses the baseline's 10 warm-ups,
100 samples for each Q1–Q3, ordered-result checks and raw JSON EXPLAIN records.
The existing 20% Q1 improvement, 10% protected-read P95 and 10% write-throughput
regression thresholds apply separately to every pair. A completed run can reject
the candidate; completion alone does not mean an optimization was accepted.

After reads, each phase runs five write batches: one discarded warm-up and four
measured batches. Each batch performs 100 account updates and 100 history inserts
in one transaction, then rolls back. Server elapsed time covers the loop and
operations; throughput is 800 measured operations divided by total measured time.
It excludes rollback, commit durability and client overhead, so it is a write-cost
proxy, not committed workload throughput. Data fingerprints are checked after
the probe. Rollback does not undo WAL, cache effects, aborted tuple/index storage
or statistics. Physical starting states are therefore not equivalent snapshots;
alternating order helps expose variation but does not remove this limitation.
No cold-cache or production-throughput claim is supported.

The index is removed after each indexed phase. A separate 60-second cleanup
budget is available even after a measurement timeout; final fixture verification
checks restoration. Failure evidence is marked `incomplete`, including cleanup
failures. Killing Python or losing Docker can prevent cleanup: inspect the sandbox
and the named index before retrying. There is no automatic crash recovery or
concurrent-run protection. Never run another writer during this experiment.

Raw baseline evidence is now retained at
[`evidence/baseline-2026-12-04.json`](evidence/baseline-2026-12-04.json);
its SHA256 matches the value recorded above. December 6 offline checks passed for
service denial, fixture drift, acceptance/rejection, malformed output, missing
write samples, alternating orchestration, ambiguous DDL timeout cleanup and
cleanup-failure reporting. These use mocks and do not establish database behavior.
The real unavailable-engine attempt is retained as
[`evidence/candidate-2026-12-06-unavailable.json`](evidence/candidate-2026-12-06-unavailable.json).
It exited 1 before database operations. After Docker Desktop started, only the
existing sandbox container was started; target and control were not started.

December 6, 2026 (Los Angeles), 22:11:44–22:14:23: the real sandbox experiment
exited 0 with `status=complete`, `restored=true`, and `comparison.accepted=false`.
Every one of the 1,980 ordered result checks passed. Independently recomputed
sample counts, read percentiles and write throughput match the raw evidence.
All indexed Q1 plans reference the candidate index; every indexed phase measured
12,197,888 index bytes (about 11.63 MiB). Final data, schema and settings exactly
match the initial fixture. No candidate index remains.

| Pair | Q1 P50 unchanged → indexed (ms) | Q2 P95 change | Q3 P95 change | Write proxy ops/s unchanged → indexed | Accepted |
|---|---|---|---|---|---|
| 1 | 91.183 → 0.059 | −24.4% | +36.1% | 13,493 → 8,744 | No |
| 2 (indexed first) | 96.574 → 0.053 | −49.6% | +18.6% | 19,852 → 9,711 | No |
| 3 | 83.225 → 0.045 | +27.3% | −5.1% | 22,374 → 25,513 | No |

Q1 P50 improved by over 99.9% in each pair, but protected-read gates failed in
every pair and write-proxy throughput fell by 35.2% and 51.1% in pairs 1–2.
Pair 3 instead increased write-proxy throughput by 14.0%. These short, variable
measurements do not establish stable causal regressions; rollback-related physical
differences and host/cache variation remain limitations. Thresholds were not
relaxed after observing results. The candidate is rejected by this experiment,
and no target optimization or agent success is claimed.

Raw evidence: [`evidence/candidate-2026-12-06.json`](evidence/candidate-2026-12-06.json),
SHA256 `8544ed2da7dfccccdf524fca33c9f960250948dfb166604fbb58c9f233fef65d`.
Engine provenance is retained in
[`evidence/environment-2026-12-06.json`](evidence/environment-2026-12-06.json):
Docker Desktop engine 29.2.1, 12 CPUs, 8,205,320,192 bytes VM RAM. The sandbox had
a one-CPU quota, 512 MiB limit and the same image ID as the retained baseline.
This is one manually specified candidate session with three pairs, no model and
zero LLM tokens. Repeated independent sessions, committed-write evaluation and
equivalent physical snapshots remain future work.

## Requirements and evidence register

The original [assignment](docs/Assignment_4_Description.pdf) is authoritative.
The supplied [mapping template](docs/Capability-to-Code-Map.md) is preserved.

| Requirement | Reference | Planned verification | Status |
|---|---|---|---|
| Original application; complexity at least Assignment 3 | Sections 1–2, 8 | Original implementation and comparison of meaningful workflows | Planned; prior complexity comparison pending |
| Multi-step planning and self-correction | Section 2 | Actual failed candidate, interpretation, revision, bounded stop | Not implemented |
| Human approval | Section 2 | Web approval/rejection, restart/resume, exact-candidate executor checks | Not implemented |
| Long-term memory | Sections 2, 4 | Restart survival and relevant findings reused in a new session | Not implemented |
| Deployment and durable state | Section 4 | Startup, isolation, restart/recreation tests | Startup and replacement durability verified; isolation tests pending |
| Enforceable guardrails | Section 5 | Restricted roles, structured validation, budgets, stale/replay denial | Investigation role tested; other controls pending |
| Quantitative evaluation | Sections 5–6 | Equivalent workloads; unchanged, single-pass and iterative comparisons; raw metrics | Baseline and one fixed sandbox candidate verified; candidate rejected; model/agent comparisons pending |
| Three real prompt injections | Sections 5–6 | Exact injected text, operating-agent traces, mitigations and retests | Not run |
| Failure modes and costs | Sections 5–6 | Observed failures; tokens/session and estimated deployment cost/week | Not measured |
| Submission | Section 6 | Source/map; 5–10 minute MP4; 10+ slides covering five topics; report | Pending |
| Individual process log and attribution | Sections 6–7 | 200–300 words; actual AI use, verification and personal learning | Pending |

## Capability-to-Code Map

Line references identify implementation; runtime evidence is stated separately.
Refresh references before submission. Recorded demo evidence remains pending.

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | Long-term findings memory — planned | None | None | No persistence or reuse implemented |
| Advanced Feature 2 | Planning with self-correction — planned | None | None | No agent implemented |
| Advanced Feature 3 | Web HITL — planned | None | None | No approval or executor implemented |
| Guardrail 1 | Separate internal networks and no published database ports — configured | compose.yaml L3–75 | services; networks | Static configuration only; runtime isolation and least-privilege roles unverified |
| Guardrail 2 | Read-only investigation permissions — provisioned and tested | scripts/provision_workload.sql L9–55 | provisioning DO block; REVOKE/GRANT; default privileges | Target/sandbox only; NOLOGIN permission role; pg_read_all_stats exposes other users' SQL; application login and executor pending |
| Permission checks | Allowed workload/statistics reads and ten denied write/DDL operations | scripts/provision_workload.sql L59–107 | verification DO block; savepoint rollback | Passed twice per workload database December 3, 2026; fixtures rolled back; deterministic tests do not count as prompt-injection attacks |
| Adversarial Evals | Three actual prompt injections — planned | None | None | No attack traces |
| Evaluation fixture | Deterministic account/history dataset and sample queries — verified | scripts/seed_workload.sql L1–89 | seed transaction; investigator checks; fingerprints; Q1–Q3 | December 4: target/sandbox seed and investigator reads passed; fingerprints match; reruns refused without data changes |
| Evaluation harness | Fixed-query read-only server execution timing — verified | scripts/measure_baseline.py L98–168; L171–235 | run_sql; validate_fixture; measure_round; percentile; main | December 4: 1,800 measured samples across six rounds; raw plans/results and percentiles checked; unchanged fingerprints. No end-to-end latency, throughput or optimization comparison |
| Evaluation harness | Fixed sandbox index comparison — runtime verified | scripts/measure_candidate.py L27–193 | sandbox_sql; validate_state; write_probe; compare; main | December 6: 1,800 measured reads plus 180 warm-ups; 30 rollback write batches; candidate rejected by preset gates; index removed and fixture restored. Manual experiment, not agent evaluation |
| Deployment / Persistence | Three PostgreSQL services and distinct named volumes — configured | compose.yaml L3–80 | services; volumes | Startup and marker survival across container replacement passed December 3, 2026; not agent memory |
| Deployment / Persistence verification | Startup, authenticated settings checks and marker survival across container replacement — verified | scripts/verify_databases.ps1 L1–105 | Invoke-Docker; Invoke-Database; main verification flow | Root .env resolution and explicit-file/process precedence checked; full verification script exited 0 December 3, 2026; not agent memory |

## Reference documentation

- [PostgreSQL version support](https://www.postgresql.org/support/versioning/)
- [Docker Compose service configuration](https://docs.docker.com/reference/compose-file/services/)
- [Docker Desktop resource and storage settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)

AI assistance is being used for development. The individual process log must
disclose actual use and verification; personal learning must come from the author.
