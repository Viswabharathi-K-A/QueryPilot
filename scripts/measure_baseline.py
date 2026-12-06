"""Measure fixed fixture reads using PostgreSQL execution time, not client latency."""

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
WARMUPS, SAMPLES, ROUNDS = 10, 100, 3
QUERIES = {
    "Q1": "SELECT hid, delta, mtime FROM public.qp_history WHERE aid = 42 ORDER BY mtime DESC, hid DESC LIMIT 10",
    "Q2": "SELECT abalance FROM public.qp_accounts WHERE aid = 42",
    "Q3": "SELECT count(*) AS count, sum(abalance) AS sum FROM public.qp_accounts WHERE bid = 3",
}
EXPECTED = {
    "Q1": [
        {"hid": 224839, "delta": 21, "mtime": "2026-01-03T14:27:19"},
        {"hid": 124839, "delta": -82, "mtime": "2026-01-02T10:40:39"},
        {"hid": 24839, "delta": 16, "mtime": "2026-01-01T06:53:59"},
    ],
    "Q2": [{"abalance": -9958}],
    "Q3": [{"count": 10000, "sum": -50005000}],
}
FINGERPRINTS = {
    "accounts": [100000, "d0d6eeff4e7ff47511893d5e763c3395"],
    "history": [300000, "d4639c11b227f70aa9dae315a8feeb95"],
}
PREFIX = """
SET statement_timeout = '10s'; SET lock_timeout = '3s';
SET datestyle = 'ISO, YMD'; SET search_path = pg_catalog, public;
SET ROLE querypilot_investigator;
BEGIN READ ONLY;
"""
FIXTURE_SQL = """
SELECT json_build_object(
 'database', current_database(), 'role', current_user,
 'accounts', (SELECT json_build_array(count(*),
   md5(string_agg(md5(ROW(aid,bid,abalance,filler)::text), '' ORDER BY aid))) FROM public.qp_accounts),
 'history', (SELECT json_build_array(count(*),
   md5(string_agg(md5(ROW(hid,aid,delta,mtime,filler)::text), '' ORDER BY hid))) FROM public.qp_history),
 'columns', (SELECT json_agg(json_build_array(c.relname,a.attname,
   format_type(a.atttypid,a.atttypmod),a.attnotnull) ORDER BY c.relname,a.attnum)
   FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
   WHERE c.oid IN ('public.qp_accounts'::regclass,'public.qp_history'::regclass)
     AND a.attnum>0 AND NOT a.attisdropped),
 'indexes', (SELECT json_agg(indexdef ORDER BY tablename,indexname) FROM pg_indexes
   WHERE schemaname='public' AND tablename IN ('qp_accounts','qp_history')),
 'constraints', (SELECT json_agg(pg_get_constraintdef(oid) ORDER BY conrelid::regclass::text,conname)
   FROM pg_constraint WHERE conrelid IN ('public.qp_accounts'::regclass,'public.qp_history'::regclass)),
 'settings', (SELECT json_object_agg(name,setting) FROM pg_settings WHERE name IN
   ('server_version','server_version_num','shared_buffers','work_mem','effective_cache_size',
    'max_parallel_workers_per_gather','max_parallel_workers','jit','random_page_cost',
    'seq_page_cost','shared_preload_libraries','compute_query_id','track_io_timing',
    'block_size','default_statistics_target','statement_timeout','transaction_read_only')));
"""


class MeasurementError(Exception):
    """An incomplete or invalid run must never be presented as a baseline."""


def run_command(arguments, deadline, sql=None):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise MeasurementError("Run exceeded its 15-minute budget")
    try:
        result = subprocess.run(arguments, input=sql, capture_output=True, text=True,
                                encoding="utf-8", cwd=ROOT, timeout=min(180, remaining))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise MeasurementError("Docker unavailable or command timed out; native output suppressed") from error
    if result.returncode:
        raise MeasurementError(f"Docker/psql failed (exit {result.returncode}); native output suppressed")
    return result.stdout


def decode_documents(output):
    """psql emits JSON results and multi-line EXPLAIN arrays in sequence."""
    decoder = json.JSONDecoder()
    documents = []
    output = output.strip()
    try:
        while output:
            value, end = decoder.raw_decode(output)
            documents.append(value)
            output = output[end:].lstrip()
    except ValueError as error:
        raise MeasurementError("Unexpected non-JSON database output") from error
    return documents


def run_sql(compose, service, sql, deadline):
    # Password stays inside the container; no resolved Compose config is printed.
    connection = ('export PGPASSWORD="$POSTGRES_PASSWORD"; '
                  'exec psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 '
                  '-U "$POSTGRES_USER" -d "$POSTGRES_DB"')
    output = run_command(compose + ["exec", "-T", service, "sh", "-c", connection],
                         deadline, PREFIX + sql + "\nCOMMIT;\n")
    return decode_documents(output)


def validate_fixture(fixture):
    if fixture["database"] != "querypilot_workload" or fixture["role"] != "querypilot_investigator":
        raise MeasurementError("Unexpected measurement database or role")
    if any(fixture[name] != expected for name, expected in FINGERPRINTS.items()):
        raise MeasurementError("Fixture row counts or fingerprints do not match workload v1")
    columns = [
        ["qp_accounts", "aid", "integer", True], ["qp_accounts", "bid", "integer", True],
        ["qp_accounts", "abalance", "integer", True], ["qp_accounts", "filler", "text", True],
        ["qp_history", "hid", "integer", True], ["qp_history", "aid", "integer", True],
        ["qp_history", "delta", "integer", True],
        ["qp_history", "mtime", "timestamp without time zone", True],
        ["qp_history", "filler", "text", True],
    ]
    indexes = [f"CREATE UNIQUE INDEX qp_{table}_pkey ON public.qp_{table} USING btree ({key})"
               for table, key in [("accounts", "aid"), ("history", "hid")]]
    constraints = ["CHECK (((bid >= 1) AND (bid <= 10)))", "PRIMARY KEY (aid)",
                   "FOREIGN KEY (aid) REFERENCES qp_accounts(aid)", "PRIMARY KEY (hid)"]
    if (fixture["columns"] != columns or fixture["indexes"] != indexes
            or fixture["constraints"] != constraints):
        raise MeasurementError("Unexpected fixture columns, indexes or constraints")
    settings = fixture["settings"]
    if not settings["server_version_num"].startswith("17") or settings["transaction_read_only"] != "on":
        raise MeasurementError("PostgreSQL 17 and read-only measurement transaction required")


def percentile(values, percent):
    """Nearest-rank percentile: sorted values at ceil(p*n), starting from one."""
    return sorted(values)[math.ceil(percent * len(values)) - 1]


def measure_round(compose, service, round_number, deadline):
    statements = []
    for query in QUERIES.values():
        for _ in range(WARMUPS + SAMPLES):
            # EXPLAIN discards SELECT results, so validate a separate execution.
            statements.append(f"SELECT coalesce(json_agg(row_to_json(q)), '[]'::json) FROM ({query}) q;")
            statements.append(f"EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) {query};")
    documents = run_sql(compose, service, "\n".join(statements), deadline)
    if len(documents) != len(QUERIES) * (WARMUPS + SAMPLES) * 2:
        raise MeasurementError("Incomplete measurement output")
    records = []
    position = 0
    for name in QUERIES:
        for sample in range(WARMUPS + SAMPLES):
            result, explain = documents[position:position + 2]
            position += 2
            if result != EXPECTED[name]:
                raise MeasurementError(f"{service} {name}: incorrect ordered query result")
            timing = explain[0]["Execution Time"]
            if not isinstance(timing, (float, int)) or not math.isfinite(timing) or timing < 0:
                raise MeasurementError("Invalid execution timing")
            records.append({"round": round_number, "query": name,
                            "phase": "warmup" if sample < WARMUPS else "measured",
                            "sequence": sample + 1, "result": result, "explain": explain[0]})
    summaries = {}
    for name in QUERIES:
        times = [r["explain"]["Execution Time"] for r in records
                 if r["query"] == name and r["phase"] == "measured"]
        summaries[name] = {"samples": len(times), "p50_ms": percentile(times, .50),
                           "p95_ms": percentile(times, .95), "min_ms": min(times), "max_ms": max(times)}
    return {"round": round_number, "summary": summaries, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New JSON file; parent must exist")
    parser.add_argument("--env-file", type=Path, help="Compose environment file (default: repository .env)")
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Output must be a new file in an existing directory")
    env_file = args.env_file.resolve() if args.env_file else ROOT / ".env"
    if args.env_file and not env_file.is_file():
        parser.error("Environment file does not exist")
    compose = ["docker", "compose", "-f", str(ROOT / "compose.yaml")]
    if env_file.is_file():
        compose += ["--env-file", str(env_file)]
    started = datetime.now(timezone.utc).isoformat()
    deadline = time.monotonic() + 900
    try:
        engine = json.loads(run_command(["docker", "info", "--format",
            '{"os":{{json .OperatingSystem}},"architecture":{{json .Architecture}},'
            '"cpus":{{.NCPU}},"memory_bytes":{{.MemTotal}},"version":{{json .ServerVersion}}}'], deadline))
        fixtures = {}
        for service in ("target", "sandbox"):
            fixtures[service] = run_sql(compose, service, FIXTURE_SQL, deadline)[0]
            validate_fixture(fixtures[service])
        if fixtures["target"] != fixtures["sandbox"]:
            raise MeasurementError("Target and sandbox fixture/settings differ")
        report = {"status": "complete", "started_utc": started, "dataset": "workload-v1",
                  "metric": "EXPLAIN ANALYZE Execution Time (ms), TIMING OFF",
                  "percentile": "nearest-rank", "cache": "warm; separate result check before every EXPLAIN",
                  "clients": 1, "warmups_per_query_per_round": WARMUPS,
                  "samples_per_query_per_round": SAMPLES, "rounds": ROUNDS,
                  "command": ["python", "scripts/measure_baseline.py", "--output", str(args.output)],
                  "queries": QUERIES, "expected_results": EXPECTED, "docker_engine": engine,
                  "client": {"platform": platform.platform(), "python": platform.python_version(),
                             "logical_cpus": os.cpu_count()},
                  "model": None, "llm_tokens": 0, "services": {}}
        for service in ("target", "sandbox"):
            container = run_command(compose + ["ps", "-q", service], deadline).strip()
            resource = json.loads(run_command(["docker", "inspect", "--format",
                '{"image":{{json .Config.Image}},"image_id":{{json .Image}},'
                '"memory_bytes":{{.HostConfig.Memory}},"nano_cpus":{{.HostConfig.NanoCpus}}}', container], deadline))
            entry = {"before": fixtures[service], "container": resource, "rounds": []}
            report["services"][service] = entry
            for number in range(1, ROUNDS + 1):
                print(f"{service}: round {number}/{ROUNDS}", flush=True)
                entry["rounds"].append(measure_round(compose, service, number, deadline))
            entry["after"] = run_sql(compose, service, FIXTURE_SQL, deadline)[0]
            validate_fixture(entry["after"])
            if entry["before"] != entry["after"]:
                raise MeasurementError(f"{service}: fixture/settings changed during measurement")
        report["finished_utc"] = datetime.now(timezone.utc).isoformat()
        # Exclusive creation prevents overwriting evidence. Write only validated runs.
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, allow_nan=False)
            handle.write("\n")
        print(f"PASS: baseline saved to {args.output}")
    except (MeasurementError, ValueError, KeyError, IndexError, TypeError, OSError) as error:
        # Do not print database/native exception data, which might contain secrets.
        message = str(error) if isinstance(error, MeasurementError) else type(error).__name__
        print(f"FAIL: {message}; no valid baseline produced", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
