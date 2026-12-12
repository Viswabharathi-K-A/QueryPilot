# QueryPilot

QueryPilot is an early-stage PostgreSQL performance engineering project. Finding
the cause of a slow workload is only part of the problem: a plausible index can
also slow writes, consume storage or leave other queries worse off. QueryPilot's
long-term goal is to investigate those trade-offs and **experimentally validate
optimization candidates** before recommending changes for human approval.

Today, this repository contains a local, fixture-specific research prototype.
The investigation and experiment are separate, and the experiment is manually
specified. General database discovery and autonomous experimentation are planned.

## What works today

- A bounded model-driven investigation loop selects among fixture-specific schema,
  statistics and plan tools. The tools query a local synthetic PostgreSQL target;
  statistics are not mapped to the fixed Q1–Q3 queries.
- A deterministic accounts/history fixture, baseline harness and sandbox index
  experiment measure real PostgreSQL behavior and save JSON evidence. The
  experiment checks results and protected reads, probes rolled-back writes and
  records index size and cleanup.
- Local Docker Compose defines separate control, target and sandbox instances.
  Provisioning scripts set up a restricted investigator role for the fixture.
- Offline tests cover the loop, provider adapter and fixture inspection contracts.

The project has no general database discovery, application API or web interface,
durable workflow state, human approval, controlled target executor, engineering
memory or monitoring. Autonomous candidate testing and revision have not been
demonstrated. The [progress record](docs/PROGRESS.md) separates current checks
from historical evidence.

## Architecture

**Implemented prototype**

```text
manual probe → bounded Python loop → model adapter
                         └→ fixture inspection → Docker / psql → target

manual measurement scripts → fixed workload and index → sandbox → JSON evidence
```

The loop validates tool names and arguments; the inspection layer filters fixture
results before they reach the model. The sandbox experiment is independent of the
loop. The control database is provisioned as infrastructure, but does not yet store
application workflow state.

**Target direction — proposed, not implemented**

```text
discovery → evidence and hypotheses → isolated experiments → recommendation
                    ↑                        │                       │
              agent orchestration ← feedback                 human approval
                                                                     │
                                            policy → restricted execution → verify
```

Discovery, experimentation, policy, execution and persistence should remain
independently usable and testable. LangGraph is the preferred future orchestration
framework for iterative investigation and resumable workflows; graph state,
conditional routing, persistence and failure handling remain design decisions.
Safety and authorization belong in deterministic controls outside the model and
orchestration layer.

The current code uses Python's standard library, PostgreSQL, Docker Compose and a
direct OpenAI Responses adapter. psycopg is a candidate for general database
connections; FastAPI is a possible future API. LangGraph, psycopg and FastAPI are
not currently integrated product dependencies. Local Compose is a laboratory,
not a required production topology.

## Experiment and lessons

The [recorded sandbox experiment](evidence/candidate-2026-12-06.json) tested one
manually specified index on a deterministic fixture of 100,000 accounts and
300,000 history rows. In three paired rounds, the targeted Q1 server execution
time P50 fell by approximately 99.94% per pair. **The candidate was rejected:**
each pair failed at least one preset protected-read or write-probe threshold.
The report records that the fixture was restored.

This illustrates why a fast target query alone is not an acceptance criterion.
The measurement was one warm-cache, single-client fixture experiment, not a
production or application-level benchmark. Its timed write batches were rolled
back and exclude commits; physical state was not reset between comparisons.
Variance, cache effects and the narrow workload limit what can be concluded.

The [baseline](evidence/baseline-2026-12-04.json) contains raw samples and
configuration. A [real investigation trace](evidence/real-investigation-2026-12-09.json)
shows model-selected fixture tools but ended at the then-configured tool limit
without a conclusion. The separate [synthetic trace](evidence/investigation-probe-2026-12-08.json)
is a model/tool probe, not evidence of real database integration. Subsequent
finalization changes have offline coverage but no newer recorded live validation.

## Run the offline tests

Python 3 is required; the tests use the standard library. From the repository root:

```powershell
python -B -m unittest discover -s tests -v
```

These tests do not connect to PostgreSQL or make model requests. The most recent
recorded audit passed 40 tests; run them locally to verify your checkout.

## Reproduce the local fixture experiment

These PowerShell instructions are for **new, dedicated local development
databases**, not an existing or production PostgreSQL instance. They start Docker
containers and create persistent volumes, database roles, grants, tables and data.
The candidate script creates and removes an index and runs rolled-back writes in
the sandbox. Review the scripts before running them. Do not use real or sensitive
data, and do not run the experiment against shared workloads.

Prerequisites: Python, Docker with a reachable Linux engine and Compose, sufficient
disk and memory, and a repository-root `.env` containing three distinct nonempty
passwords named `QUERYPILOT_CONTROL_PASSWORD`, `QUERYPILOT_TARGET_PASSWORD` and
`QUERYPILOT_SANDBOX_PASSWORD`. The file is Git-ignored; keep credentials out of
source control and logs. Compose's existing named volumes may already contain
data and credentials. Changing `.env` does not rotate passwords in those volumes.

1. From the repository root, start the services and wait for them to be healthy:

   ```powershell
   docker compose up -d control target sandbox
   docker compose ps
   ```

   Startup can download an image. Health checks establish readiness, not role or
   fixture correctness. `docker compose down` preserves named volumes; removing
   volumes destroys their contents. Volumes are not backups.

2. Provision and seed both workload services. This uses their bootstrap users;
   it grants and revokes privileges and creates the fixture. Seeding refuses
   existing table names. If one service fails, inspect its state before retrying;
   the other service may already have committed.

   ```powershell
   $connection = 'export PGPASSWORD="$POSTGRES_PASSWORD"; exec psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
   foreach ($service in @('target', 'sandbox')) {
       Get-Content scripts/provision_workload.sql -Raw | docker compose exec -T $service sh -c $connection
       if ($LASTEXITCODE -ne 0) { throw "Provisioning failed for $service" }
       Get-Content scripts/seed_workload.sql -Raw | docker compose exec -T $service sh -c $connection
       if ($LASTEXITCODE -ne 0) { throw "Seed failed for $service; inspect before retrying" }
   }
   ```

   The default provisioning command creates the permission role, not an
   independently authenticated investigator login. The fixture measurement
   harnesses use a bootstrap session and switch roles; the separate inspection
   probe requires additional login provisioning and credentials.

3. With both services running and otherwise idle, write the baseline and candidate
   reports to new paths in an existing directory. The scripts refuse to overwrite
   existing reports. The candidate is sandbox-only; inspect its report and database
   state if it fails or cleanup is uncertain.

   ```powershell
   $baselineReport = Join-Path $env:TEMP ('querypilot-baseline-' + [guid]::NewGuid().ToString('N') + '.json')
   python -B scripts/measure_baseline.py --output $baselineReport
   if ($LASTEXITCODE -ne 0) { throw 'Baseline failed; inspect before continuing' }
   $candidateReport = Join-Path $env:TEMP ('querypilot-candidate-' + [guid]::NewGuid().ToString('N') + '.json')
   python -B scripts/measure_candidate.py --output $candidateReport
   ```

Measurements depend on hardware and workload conditions and need not reproduce the
historical numbers. The candidate harness expects the root `.env`. Model probes
are separate, can incur costs and require valid provider credentials; verify model
availability and rates before use. Local cost estimates are not billing caps.

## Roadmap

1. **Next:** general-purpose, bounded read-only discovery against unfamiliar
   PostgreSQL schemas, with explicit permissions and real integration tests.
2. Reproducible isolated experiments for structured candidates and explicitly
   supplied workloads, with correctness and regression checks.
3. Evidence-driven agentic investigation and revision, using LangGraph after its
   graph and persistence design is reviewed.
4. Durable proposals and approvals, restricted execution and recovery; then
   persistent engineering knowledge and reuse.
5. Broader workload validation, monitoring and additional optimization types as
   measurements justify them.

## Safety and limitations

The fixture tools use allowlists, read-only transactions and timeouts; the local
experiment is guarded to use the sandbox. These are prototype controls, not a
general production security guarantee. Read-only queries can still consume
resources, and `EXPLAIN ANALYZE` executes the statement. No target mutation is
currently exposed through an approval-enforcing executor. Future use with real
environments needs scoped credentials, privacy controls, workload and resource
budgets, explicit authorization, negative testing and recovery procedures.
