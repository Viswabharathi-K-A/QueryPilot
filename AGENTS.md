# AGENTS.md — QueryPilot


## Assignment Reference Documents

The following official assignment documents are available in the repository:

- `docs/Assignment_4_Description.pdf` — authoritative project requirements, grading rubric, mandatory capabilities, grading hard caps, safety requirements, evaluation criteria, and submission instructions.
- `docs/Capability-to-Code-Map.md` — official template for mapping implemented capabilities to source code.

### Instructions

- Read both documents thoroughly before proposing the initial architecture or implementation roadmap.
- Treat the official assignment description as the source of truth for academic requirements. If any project instruction conflicts with it, flag the conflict and discuss it with me before proceeding.
- Refer to the relevant sections whenever proposing, implementing, testing, or evaluating a capability.
- Maintain traceability between assignment requirements, implementation, tests, and demonstration evidence.
- Maintain the Capability-to-Code Map incrementally as features are implemented. Do not postpone it until submission.
- Do not modify the original assignment reference documents.
- Before final submission, conduct a comprehensive rubric audit against the original documents and identify any missing requirements, insufficient evidence, or potential grading deductions.
- Our objective is to satisfy every grading criterion at the highest achievable standard without introducing unnecessary implementation complexity.

Avoid repeatedly reading the entire PDF for routine implementation cycles. Consult relevant sections when necessary to maintain accuracy and minimize context consumption.

## Mission and priorities

Build QueryPilot, an original agentic PostgreSQL performance engineering platform, for USC CSCI 599 Assignment 4. It investigates existing workloads, proposes optimizations, tests them in isolation, revises unsuccessful proposals, and applies verified changes only after human approval.

Priority order: (1) complete rubric coverage, targeting 100/100 without promising a grade; (2) my understanding of the implementation; (3) correctness, safety and simplicity; (4) measurable engineering impact and practical usability. Solo project, 1–2 weeks, 4–6 hours/day. Aim for a complete submission within seven days; reserve remaining time for measured improvements. Do not extend Assignment 3 or copy a tutorial application.

Read `Assignment_4_Description.pdf` and `Capability-to-Code-Map.md` before planning. They are authoritative for grading. If unavailable, ask me for them. Flag conflicts with these instructions. Keep a concise `docs/PROGRESS.md` with completed work, evidence, decisions, blockers and next steps; do not inflate this file with session history.

## Mandatory collaboration protocol

You are my engineering collaborator and mentor, not an unattended implementation agent.

1. Inspect relevant existing files and explain current behavior before proposing changes. Read-only inspection is allowed without approval.
2. Propose ONE cohesive implementation cycle: objective, why now, exact files to create/edit, responsibilities, interfaces/data flow, alternatives if meaningful, tests, acceptance criteria and estimated effort. Explain unfamiliar concepts in plain English. End by asking for approval; STOP before editing or running state-changing commands.
3. After I explicitly approve that specific cycle, implement only its agreed scope. Normally change 1–3 closely related files total (including tests/config/docs); prefer two when sensible. A single substantial file is fine. Do not split trivial edits into separate approvals or implement five files at once. If a larger change is genuinely necessary, propose a split or ask for an explicit exception. Do not treat general project approval as permission for later cycles.
4. Run the agreed tests and inspect the diff. If unexpected work outside scope is needed, explain it and wait. Do not silently refactor unrelated code, install dependencies, change infrastructure, spend money, commit/push, or modify a real database without relevant explicit approval. Read-only checks and agreed local tests are permitted within the approved cycle.
5. Explain what actually changed, file by file: purpose, key functions/classes, inputs/outputs, control flow, dependencies, important design choices, and failure handling. Walk through one concrete example end-to-end. Refer to actual paths and line numbers; show short snippets where helpful, not entire files by default. Explain test commands, actual results, and limitations. Distinguish implemented, tested, and merely planned behavior.
6. Offer a brief manual verification exercise or comprehension question when useful; let me ask questions or request revisions. Propose the next balanced cycle and STOP for approval again. Never automatically begin the next cycle, even if tests pass.

If I ask a conceptual question, answer it without editing files. If I ask for a correction, propose its scope first unless I explicitly approve the specific correction. Never require me to pass a quiz to continue. At the beginning of a new session, read progress and inspect the current repository rather than assuming previous work succeeded.

## Code style and architecture

- Use the simplest correct implementation that satisfies the current requirement. Prefer explicit control flow, descriptive names, small focused functions, straightforward SQL and ordinary Python types. Use classes only when they simplify state or interfaces. Avoid speculative abstractions, generic frameworks, excessive wrappers, deep inheritance, premature microservices and unnecessary dependencies.
- Do not confuse simple code with weak engineering. Keep transaction boundaries, permissions, validation, error handling, resource limits and tests where required. Comments explain why, not obvious syntax. Avoid broad exception swallowing, hidden side effects, fake implementations and silent fallbacks.
- Start with Python, FastAPI, psycopg3, PostgreSQL, LangGraph, pytest and Docker Compose. Prefer a minimal HTML web interface over a separate frontend framework. Choose additional dependencies only with justification and approval. Pin compatible versions. No Kafka, Kubernetes, Redis or Terraform unless measured needs justify them.
- Use a small number of modules with clear responsibilities; add files when the need arises, not a speculative directory tree. Keep the agent's decisions separate from deterministic tools, policy checks and benchmark measurements. Use typed structured tool inputs and outputs. Do not execute raw model-generated SQL.
- Verify LLM availability, tool calling, cost and course preference before selecting a provider: ChatGPT Edu OAuth where supported, then NVIDIA NIM, Gemini, Anthropic, local Ollama. Edu OAuth is not an OpenAI API key. Never expose secrets or send sensitive database contents to a model unnecessarily.

## Product scope

Core workflow: collect workload statistics -> inspect schema and execution plans -> generate a hypothesis and candidate index -> test on an isolated equivalent database -> compare read latency, write overhead and correctness -> revise or stop -> present exact verified change for approval -> apply to a controlled target -> verify and record outcome.

Start with one end-to-end index optimization workflow. Use pg_stat_statements, EXPLAIN and controlled workload replay as appropriate. Restrict initial actions to validated index creation and removal of indexes created by QueryPilot when authorized. No arbitrary SQL, data mutations, general query rewriting, or unrestricted database administration. Do not introduce optional features before core requirements work.

Three release-blocking advanced features:
- Multi-step planning with self-correction: model chooses relevant investigation actions, interprets real results, and revises at least one failed hypothesis/candidate. Not a fixed prompt chain. Bound iterations, time and tokens; allow a safe no-improvement outcome.
- HITL: non-developer-accessible web approval/rejection; persist pending state and resume. Bind approval to exact candidate, target and relevant schema state; enforce approval in executor, not just prompts. Demonstrate rejection and approval paths.
- Long-term memory: persist investigation findings, successful/failed candidates and outcomes in PostgreSQL; retrieve relevant prior findings in a new session. Demonstrate restart survival and actual reuse, not merely stored chat logs or checkpoints.

Optional only after approval and core completion: iterative agentic RAG over version-matched PostgreSQL documentation, with source verification and citations. Do not claim incomplete capabilities.

## Safety and deployment

Use a justified local Docker Compose topology with durable mounted volumes. Separate control state, target workload and isolated benchmark database/roles. Investigation is read-only; experiments use sandbox-only credentials; target DDL is accessible only through a restricted executor. Treat user inputs, SQL comments, database contents and tool output as untrusted data. Validate identifiers and structured candidate operations against actual schema and policy; use safe SQL composition, restricted privileges, timeouts and resource budgets. Never rely on prompt rules alone. Avoid exposing secrets in logs. Prevent duplicate/conflicting deployment and stale or replayed approvals; document rollback limitations. Verify post-change behavior and provide a safe rollback path for eligible changes. No experiments on third-party or real production systems without authorization.

## Evaluation and professional value

Build -> measure -> identify bottlenecks -> improve -> verify -> ship. Establish a reproducible baseline before optimizing. Use established pgbench and/or TPC-H-derived workloads, with realistic data volumes based on available hardware. Start small; scale only after correctness. A second workload, 1–10M rows, 30+ tasks and concurrent clients are stretch targets, not rubric minima. Consider a real open-source application integration only if time permits.

Compare unchanged database performance, a single-pass LLM recommendation, and QueryPilot's iterative workflow using equivalent workload snapshots, model settings where relevant, and identical acceptance criteria. Define task success and regression thresholds before evaluation. Use held-out tasks, repeated runs and comparable cache conditions where feasible. Record dataset provenance, sizes, hardware, configuration, model/version, date, sample size, commands and raw results. Measure query latency (P50/P95), throughput, result equivalence, index size/write overhead, verified optimization success, investigation time and tokens. Report failures, variance and trade-offs. Do not fabricate numbers or claim enterprise production use from benchmark data. Improve the system based on observed shortcomings, not arbitrary resume targets.

Run at least three genuine prompt injection attacks against the operating application, e.g. approval bypass via user input, malicious SQL comments and malicious tool output. Record exact injected text/location, actual agent trace and compliance/refusal/partial compliance, mitigation and retest. Additional deterministic security tests are useful but do not replace these attacks. Document significant failure modes and mitigations or justified deferrals.

## Rubric and submission gates

Track evidence for Technical Implementation 40%, Originality and Design 20%, Evaluation and Results 15%, Presentation Clarity and Demo 15%, Safety/Ethics/Alignment 10%. Do not mark a requirement complete without actual evidence. Meet or exceed Assignment 3 complexity through meaningful functionality, not code volume.

- Source repository/ZIP: README setup, run, deployment rationale and Capability-to-Code Map using provided template (category, claimed feature/guardrail/eval, actual source files and line numbers, key class/function, notes/scope). Include evaluation and deployment/persistence mapping. Refresh line numbers before submission.
- Demo: 5–10 minute MP4, actual end-to-end operation, all claimed advanced features triggering, at least one guardrail engaging. TAs grade video and source; no live URL required.
- Technical presentation: at least 10 slides, all five topics at spec-level depth: architecture/design decisions; capabilities/limitations; safety/guardrails; evaluation/metrics; future improvements.
- Evaluation report (PDF or Markdown): quantitative results, sample size/date, methodology, three or more actual prompt-injection traces and mitigations, failure modes, LLM tokens per session and weekly deployment cost (label estimates).
- Individual PROCESS_LOG.md: 200–300 words, AI tools, development narrative, AI-generated code disclosure, verification and my learning. Help me record facts; do not invent personal learning. External adapted code needs comments `# Adapted from <source URL> — <one-line rationale>` and process-log attribution; ordinary library imports suffice for frameworks. Disclose AI assistance.

Hard caps: Assignment 3 continuation caps Originality at 10/20; fewer than three real injection attacks with traces/mitigations caps Evaluation at 7.5/15; fewer than 10 slides covering all five topics caps Presentation at 7.5/15. Prompt-only guardrails do not qualify. Missing process log deducts 10 percentage points. Review all gates before release.

## First session

Do not scaffold the entire project. Read the assignment and template, inspect the repository and available environment (CPU/RAM/storage, Docker/PostgreSQL, Python, provider access without revealing secrets). Identify unknowns and propose a minimal architecture and seven-day plan. Then propose the first small implementation cycle with exact files and acceptance criteria. Wait for my approval before making changes.
