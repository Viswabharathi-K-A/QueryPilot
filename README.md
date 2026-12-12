# QueryPilot

QueryPilot is an early-stage PostgreSQL performance engineering project. Its
long-term goal is to investigate unfamiliar workloads, test proposed changes in
representative isolated environments, and present evidence-backed recommendations
for human approval. Supported target changes must eventually be enforced through
deterministic authorization and execution controls.

## Current capabilities

The restored repository is a laboratory prototype, not a general-purpose service:

- A bounded model-driven investigation loop can select fixture-specific schema,
  workload-statistics and plan tools. The tools inspect only the local synthetic
  workload and fixed Q1–Q3 queries. Workload statistics are not mapped to those
  query names.
- A deterministic fixture, baseline measurement harness and fixed sandbox index
  experiment record actual database measurements. They are manual scripts, not
  integrated into the investigation loop.
- Docker Compose defines separate local control, target and sandbox PostgreSQL
  services. Provisioning scripts establish a restricted investigator role for
  the synthetic workload.
- Offline unit and contract tests cover the investigation loop, model adapter and
  inspection tools. See [progress](docs/PROGRESS.md) for verification and limits.

There is no general database discovery, application API or web interface, durable
workflow state, human approval, controlled target executor, engineering memory or
monitoring. No autonomous candidate experiment or self-correction has been verified.

## Architecture direction

The intended architecture is a modular application with independent database
discovery, experimentation, policy, execution and persistence components. Their
interfaces should be usable and testable without an orchestration framework.
LangGraph is the preferred future orchestration framework for iterative agentic
investigation and resumable workflows. Its graph, state, persistence and failure
semantics remain to be designed before adoption. Safety and authorization must be
enforced outside the model and orchestration layer.

The current prototype uses an explicit Python investigation loop and a direct
OpenAI Responses adapter; neither is a complete product orchestration design.
Local Compose is a development laboratory, not a required production topology.

## Local setup and tests

The offline suite uses Python's standard library and does not require a database
or model request:

```powershell
python -B -m unittest discover -s tests -v
```

The local laboratory requires Docker with Compose and the three password variables
referenced in [compose.yaml](compose.yaml). The ignored project `.env` can supply
local secrets; never commit credentials. The Compose configuration uses PostgreSQL
17.12, named volumes and separate internal networks. Container health alone does
not verify permissions, data or application functionality. Named volumes persist
database state and are not backups; deleting volumes destroys their contents.

The provisioning and measurement scripts in [scripts](scripts/) are specific to
the synthetic workload. Read the relevant script and its safety checks before
running it: provisioning and candidate experiments modify local database state.
The baseline and investigation scripts also have fixed identities and connection
assumptions. Model probes can make paid requests and require separate authorization.
Provider availability, model names and configured cost rates must be rechecked
before use; local cost estimates are not provider-enforced spending caps.

## Evidence and limitations

- [Baseline](evidence/baseline-2026-12-04.json): completed fixed-workload,
  single-client warm-cache measurements; values are PostgreSQL server execution
  times, not end-to-end application latency.
- [Candidate experiment](evidence/candidate-2026-12-06.json): one manually
  specified sandbox index was measured in three paired rounds and rejected by
  the preset combined criteria. The report records fixture restoration. Its
  rolled-back write probe does not establish committed-write throughput.
- [Real investigation](evidence/real-investigation-2026-12-09.json): a model
  selected real fixture inspection tools but reached the then-configured tool
  limit without a conclusion. Later finalization changes have offline tests,
  not a new recorded live verification.
- [Synthetic investigation](evidence/investigation-probe-2026-12-08.json): a
  model used synthetic tool results; this is not evidence of database integration.

These historical results do not demonstrate production readiness, generalized
performance improvements or current availability of the local services.
