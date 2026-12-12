# QueryPilot progress

Updated: 2026-12-11 (America/Los_Angeles).

## Current state

The restored repository contains a bounded model-driven fixture investigation,
local PostgreSQL inspection and provisioning scripts, a synthetic workload,
baseline measurements and a manual fixed-index sandbox experiment. The
investigation and experiment are not integrated. All inspection and measurement
paths have fixture-specific assumptions; general database discovery is pending.
There is no API, persistent workflow, approval, target executor, engineering
memory or monitoring.

## Evidence

- December 11 audit: `python -B -m unittest discover -s tests -v` passed 40
  offline tests. These tests do not establish current database or model access.
- Historical [baseline](../evidence/baseline-2026-12-04.json) records a
  single-client, warm-cache fixture measurement.
- Historical [candidate experiment](../evidence/candidate-2026-12-06.json)
  rejected one manually specified index under its preset combined criteria and
  records restoration. Its rolled-back write probe is not a committed-write test.
- Historical [real investigation](../evidence/real-investigation-2026-12-09.json)
  used real fixture tools but stopped at its then-configured tool limit without
  a conclusion. Subsequent finalization changes have offline coverage only.
- Earlier documentation reported local database persistence and restricted-role
  checks. They were not rerun during the December 11 audit.

## Decisions and limitations

- Keep deterministic discovery, experimentation, policy and execution usable
  independently of agent orchestration. Design their interfaces for independent
  tests and eventual integration as LangGraph nodes.
- Prefer LangGraph for the future agentic workflow; discuss its graph, state,
  routing, persistence and failure semantics before introducing it in small
  approved cycles. Safety and authorization stay outside model and graph logic.
- Retain the existing fixture and evidence as a laboratory baseline, not as proof
  of generality or a required deployment topology. Reassess experiment isolation
  and workload reproduction before choosing a generalized sandbox design.
- Docker's daemon was unavailable during the audit; current container and
  database state is unknown. RAM could not be inspected. Provider credentials
  exist locally, but access, pricing and model availability were not verified.
- The working tree reports the historical assignment PDF and mapping template as
  deleted; their disposition requires separate review. Preserve historical
  material and unrelated working-tree changes.

## Next steps

Discuss a small, independently testable read-only discovery slice for unfamiliar
PostgreSQL schemas, its permission and privacy boundaries, and real integration
tests. Agree its exact scope and obtain approval before implementation. Define
the broader roadmap and experimental isolation approach as the evidence develops.
