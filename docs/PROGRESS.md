# QueryPilot progress

Updated: 2026-12-09 (America/Los_Angeles).

## Completed

- Added offline-tested budget-aware finalization: up to 12 model turns, 10 tool
  calls and a 120-second loop deadline; the model is prompted to report missing
  evidence. A strict HTTP wall-clock deadline is not yet enforced or verified.
- Ran one bounded model investigation against the local fixture; the model
  inspected schema, statistics and Q1 plan, then reached the tool-call limit
  without a conclusion. No candidate test or self-correction was demonstrated.
- The OpenAI investigation adapter reads its key solely from the project-root
  .env; the real probe uses the same preflight. Offline credential tests passed.
- Added opt-in live probe evidence capture and offline checks; the December 9
  live attempt stopped at missing API credentials before any model request.
- Connected the bounded loop to filtered fixture inspectors in
  scripts/probe_real_investigation.py. Offline integration checks passed;
  no live model or database was used in this cycle.
- Added fixture-specific filtering of real schema, workload stats and plans in
  scripts/real_investigation_tools.py. Offline tests and read-only local target
  checks passed; no model connection or injection-attack demonstration yet.
- Aligned the synthetic probe's schema, statistics and Q1–Q3 plan responses with
  the actual inspector's response shapes and fixture table/index semantics.
  Offline contract tests mock database reads; no new live model or database call.
- Live synthetic investigation probe completed with GPT-6.2 Sol: three selected
  tools and a conclusion grounded in their invented results. No database accessed;
  this does not demonstrate candidate testing or self-correction.
- Added scripts/openai_investigator.py, a Responses adapter for the offline
  investigation loop. Mocked HTTP tests cover multi-step continuation and limits;
  no live model or database test was made for this adapter.
- Added an offline bounded investigation loop and allowlisted tool dispatcher in
  scripts/investigate.py. Fake-model tests passed; no real model, database or
  self-correction capability has been demonstrated by this loop.
- Added fixed Q1–Q3 plan inspection without ANALYZE. Eleven offline tests passed;
  live target plans returned through the investigator login and referenced the
  expected tables. This is plan inspection, not execution timing or agent work.
- Added fixed target workload-statistics inspection to scripts/inspect_workload.py.
  Eight offline tests and a live investigator-login check passed. Statistics are
  cumulative and query text is untrusted; no model received query text.
- Added scripts/inspect_workload.py: fixed read-only local target schema and index
  inspection through the independently authenticated investigator login.
  Five offline tests and one target fixture metadata check passed. This is a
  fixed fixture tool, not an agent or general PostgreSQL schema inspector.
- Provisioned querypilot_investigator_login on target and sandbox using the
  optional SCRAM-verifier path in scripts/provision_workload.sql. Independent
  TCP login, workload/statistics reads, role attributes and five write/DDL
  denials passed on both databases. The script refuses an existing login.
- An early standalone synthetic tool-call probe passed with GPT-6.2 Sol; its
  script was later removed after the investigation adapter and probes superseded
  it. No database connection was made; this was not an agent capability.
- Added scripts/measure_candidate.py: fixed sandbox index experiment with three
  alternating pairs, baseline read helpers, rolled-back write batches, per-pair
  thresholds, index size and cleanup/restoration checks. Runtime validation passed;
  candidate rejected by preset gates, index removed and original fixture restored.
- Retained original baseline JSON under evidence/baseline-2026-12-04.json;
  SHA256 matches the recorded original. No accepted optimization claimed.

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

- December 9: offline regression checks cover normal completion, all ten calls
  followed by finalization, refusal to execute a finalization tool call, an
  insufficient-evidence response, and deadline propagation. Provider tools are
  omitted in finalization, and request and database subprocess timeouts are
  bounded by remaining time. HTTP socket timeouts are not a strict total
  wall-clock deadline; model compliance with the evidence instruction is not
  guaranteed. No new live request was made. Capability map: scripts/investigate.py,
  investigate; scripts/openai_investigator.py, OpenAIInvestigator.next_step;
  scripts/probe_real_investigation.py, run_probe; scripts/inspect_workload.py,
  _read_target; tests/test_investigate.py and tests/test_openai_investigator.py.
- Statistics mapping investigation: the inspector selects at most ten cumulative
  pg_stat_statements entries, with query text capped at 512 characters; the
  fixture filter drops query IDs and text and explicitly marks query_identity as
  not_mapped. No verified Q1-Q3 association is currently implemented, and the
  recorded filtered evidence cannot reconstruct one. A sequential scan alone
  does not establish an index need.
- December 9: after the target started, the restricted fixture schema check
  passed. One real probe made four requests and three successful tool calls,
  ending at tool_limit in 9.712 seconds. Reported 2,559 input and 70 output
  tokens; estimated cost $0.005818 (not a billing cap). Q1 plan showed a
  sequential scan; statistics were cumulative and not mapped to query names.
  Trace: evidence/real-investigation-2026-12-09.json. Capability map:
  scripts/probe_real_investigation.py, run_probe and write_probe; scripts/
  investigate.py, investigate. No conclusion, optimization, injection attack
  or candidate experiment was demonstrated in this run.
- December 9: six adapter tests, six real-probe self-tests and two synthetic
  probe self-tests passed. Fake .env tests cover quoting, conflicting session
  values, missing, duplicate and malformed keys; the actual .env entry passed
  format validation without displaying its value. No API call was made.
  Capability map: scripts/openai_investigator.py, read_api_key and
  OpenAIInvestigator.next_step; scripts/probe_real_investigation.py, main;
  tests/test_openai_investigator.py, AdapterTests. Key validity is unverified.
- December 9: six runner self-tests, five loop tests and seven filter tests
  passed. The live command exited before creating evidence or making a request:
  OPENAI_API_KEY was absent. A separate Docker status check outside the sandbox
  could not reach the Docker Desktop Linux engine. No live integration claim.
  Capability map: probe and evidence capture, scripts/probe_real_investigation.py,
  run_probe, write_probe and OfflineTests; evidence can include model-generated
  conclusions, so it should be reviewed before sharing.
- December 9: three runner self-tests passed using a fake model and mocked raw
  inspectors: all three filtered results reached the model, invalid arguments
  stopped before inspection, and a filter failure stopped the run. Five loop
  and seven filter tests also passed. Capability map: fixture integration,
  scripts/probe_real_investigation.py, run_probe and OfflineTests. This is not
  evidence of live agent behavior, self-correction or injection resistance.
- December 8: seven filter tests passed for field removal, allowlists, hostile
  identifiers, truncated metadata, nonfinite numbers, excessive rows/depth and
  errors; eleven inspector and five loop tests passed. Local target check returned
  nine columns, two indexes, ten unmapped statistics rows and Q1–Q3 plan roots
  Limit, Index Scan and Aggregate. No model call was made. Capability map:
  deterministic fixture output filter, scripts/real_investigation_tools.py,
  inspect_schema, inspect_workload_stats and inspect_plan; tests in
  tests/test_real_investigation_tools.py. Query text, plan expressions and other
  extra fields are excluded; unsupported schema/plan values fail closed. This
  check does not replace operating-agent prompt-injection evaluations.
- December 8: contract review found synthetic schema used tables instead of
  identity/columns/indexes, stats used query_name/mean_ms instead of the actual
  query ID/text and execution metrics, and plans flattened PostgreSQL JSON plans.
  The assistant originally introduced these incorrect synthetic contracts; the
  user identified and challenged the mismatch, prompting the correction.
  Updated synthetic fixtures; four contract tests passed against mocked actual
  inspector consumers, alongside 2 probe, 11 inspector, 5 loop and 4 adapter tests.
  Original live evidence retains the old synthetic shapes and is not a live test
  of the corrected contract. Contract map: scripts/probe_investigation.py,
  synthetic_tools; tests/test_probe_contracts.py, ProbeContractTests. Mocked tests
  do not verify PostgreSQL output or ensure all future SQL projection changes.
- December 8 (Los Angeles): scripts/probe_investigation.py completed one live
  synthetic session in 7.891 s, four requests, 1,206 input and 158 output tokens;
  estimated $0.003992 at uncached standard rates. The model selected schema,
  workload stats, then Q1 plan, and concluded that an index merits testing but
  query filters must first be inspected. Raw sanitized result:
  evidence/investigation-probe-2026-12-08.json. Two probe self-tests, four
  adapter tests and five loop tests passed before the live run. Capability map:
  synthetic model-directed investigation; scripts/probe_investigation.py,
  run_probe and synthetic_tools; no real workload or self-correction claim.
- December 8: four offline adapter tests passed for two tool calls and a final
  response, continuation items/call IDs, usage, malformed responses, request
  limits, oversized inputs and timeout handling. Capability map: model adapter
  (offline only), scripts/openai_investigator.py, OpenAIInvestigator.next_step;
  tests/test_openai_investigator.py, AdapterTests. Rates dated December 7; budget
  is an estimate, not a provider billing cap. Real agent behavior remains untested.
- December 8: five offline loop tests passed for model-selected tool order,
  changed synthetic conclusion, tool/argument denial, failures and limits.
  The existing eleven inspection tests also passed. Capability map: planning
  control flow (offline only), scripts/investigate.py, investigate and dispatch;
  tests/test_investigate.py, InvestigationTests. The deadline is checked between
  calls, so adapters must enforce their own timeouts; token limits remain pending.
- December 8: read-only EXPLAIN JSON for Q1, Q2 and Q3 returned top-level Limit,
  Index Scan and Aggregate respectively; each plan referenced its expected table.
  Eleven offline tests passed, including allowlist, malformed/oversized output,
  absence of ANALYZE and sanitized errors. Capability map: investigation / plan
  inspection; scripts/inspect_workload.py, inspect_plan; tests/test_inspect_workload.py,
  InspectTests. Output is rejected above 64 KiB after subprocess capture.
- December 8: inspect_workload_stats returned ten target statements ordered by
  total execution time; four query texts were truncated at 512 characters.
  Investigator identity and numeric fields passed validation. No statistics reset
  or synthetic workload generation; the inspection itself may appear in stats.
  Capability map: investigation / workload statistics; source
  scripts/inspect_workload.py, STATS_SQL and inspect_workload_stats; tests
  tests/test_inspect_workload.py, InspectTests. No agent integration claimed.
- December 8: inspect_schema returned the expected nine fixture columns and two
  primary-key indexes as the investigator login. Five offline tests passed for
  byte-preserved credential input, CLI argument refusal, malformed output,
  password validation and sanitized failures. SQL runs in a read-only transaction;
  no independent before/after fingerprint was collected. Metadata is capped at
  100 columns and 50 indexes; index definitions are limited to 2,048 characters.
  Capability map: investigation / schema inspection; source
  scripts/inspect_workload.py, SQL and inspect_schema; tests
  tests/test_inspect_workload.py, InspectTests. Model integration remains pending.
- December 7: target and sandbox provisioning committed; independent login
  checks passed SELECT on 100,000 accounts and pg_stat_statements; INSERT,
  UPDATE, DELETE, CREATE TABLE and CREATE INDEX were denied on each. An initial
  authentication test failed because Windows text-mode stdin added CR to the
  password; byte-preserving input passed. No password values were printed.
  Capability map: guardrail / independent read-only login; source
  scripts/provision_workload.sql, login_guard and login_check; scope limited to
  these checks, not a full privilege audit or application tool policy.
- December 7: four offline tests for the since-removed probe passed (tool exchange, invalid calls,
  timeout/missing usage, and budget); Python compilation and diff whitespace
  checks passed. Subsequent live probe completed in 4.666 seconds: 342 input and
  37 output tokens, estimated $0.001054 at configured standard rates. The model
  called the synthetic tool and reported its 137 ms result. Two requests; no
  database access. Feasibility only, not a planning or security evaluation.
- December 6: offline syntax, service denial, drift, pass/fail thresholds,
  malformed output and missing-write-sample checks passed. Mocked full alternating
  run, ambiguous CREATE failure cleanup and cleanup-failure reporting passed.
  Actual unavailable-engine attempt exited 1 before database operations; incomplete
  JSON retained as evidence/candidate-2026-12-06-unavailable.json.
- December 6: after user started Docker Desktop, started only existing sandbox.
  Candidate experiment exited 0: 1,980 ordered read-result checks, percentiles,
  write arithmetic and all indexed Q1 plans independently checked. Final fixture
  equals initial. Q1 P50 83.225–96.574 ms → 0.045–0.059 ms; 12,197,888-byte index.
  All pairs rejected: protected-read gates failed, write proxy varied substantially.
  Do not infer stable causal regression or production throughput from rollback probe.
  Raw candidate JSON and engine provenance retained under evidence/; hash/table
  in README. No model involved; zero LLM tokens; no target change.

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

- Provisioning consumes a precomputed SCRAM verifier; a reusable credential-safe
  provisioning command and password rotation process remain to be documented.
- Docker Desktop restarted December 6; sandbox healthy. Target/control remain
  stopped. Outside-sandbox Docker access is required.

- User added local .env credentials; file contents have not been displayed.
  Credential resolution and full runtime verification passed.
- Docker needs outside-sandbox access; disk location and available runtime memory
  remain unconfirmed (current host resource queries were inconclusive).
- Runtime network-isolation and independent application-login checks are pending.
- Provider access, structured tool support, quotas, token reporting and cost.
- Submission deadline, Assignment 3 complexity comparison, external spending limit.

## Next steps (require a new approved cycle)

- Sandbox experiment complete, candidate rejected without threshold changes.
  Committed-write throughput and equivalent physical-snapshot testing remain gaps.
- Verify provider/tool-calling feasibility before agent integration; application
  logins, control persistence and restricted executor require separate cycles.
