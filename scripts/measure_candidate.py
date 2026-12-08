"""Fixed sandbox-only index experiment; never an application executor."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import measure_baseline as baseline


INDEX = "querypilot_experiment_history"
DEFINITION = (f"CREATE INDEX {INDEX} ON public.qp_history USING btree "
              "(aid, mtime DESC, hid DESC)")
GUARD = """
DO $$ BEGIN
 IF current_user <> 'sandbox_bootstrap' OR current_database() <> 'querypilot_workload'
 THEN RAISE EXCEPTION 'Sandbox identity required'; END IF;
END $$;
"""


def sandbox_sql(compose, service, sql, deadline):
    if service != "sandbox":
        raise baseline.MeasurementError("Only sandbox operations are permitted")
    connection = ('export PGPASSWORD="$POSTGRES_PASSWORD"; '
                  'exec psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 '
                  '-U "$POSTGRES_USER" -d "$POSTGRES_DB"')
    output = baseline.run_command(
        compose + ["exec", "-T", service, "sh", "-c", connection], deadline,
        "SET statement_timeout='10s'; SET lock_timeout='3s'; "
        "SET search_path=pg_catalog,public;\n" + GUARD + sql)
    return baseline.decode_documents(output)


def validate_state(fixture, original, indexed):
    expected = json.loads(json.dumps(original))
    if indexed:
        expected["indexes"] = sorted(original["indexes"] + [DEFINITION])
    actual = json.loads(json.dumps(fixture))
    actual["indexes"] = sorted(actual["indexes"])
    expected["indexes"] = sorted(expected["indexes"])
    if actual != expected:
        raise baseline.MeasurementError("Experiment fixture/schema/settings changed")


def write_probe(compose, deadline):
    # Each block times the same 100 updates/inserts, excluding rollback and client
    # overhead. All five batches start from logically unchanged rows.
    block = """
BEGIN;
DO $$ DECLARE started timestamptz; i integer; BEGIN
 started := clock_timestamp();
 FOR i IN 1..100 LOOP
  UPDATE public.qp_accounts SET abalance=abalance+1 WHERE aid=i;
  INSERT INTO public.qp_history(hid,aid,delta,mtime,filler)
  VALUES (300000+i,i,1,timestamp '2026-02-01',repeat('h',64));
 END LOOP;
 PERFORM set_config('querypilot.probe_ms',
   (extract(epoch FROM clock_timestamp()-started)*1000)::text,true);
END $$;
SELECT json_build_object('elapsed_ms',current_setting('querypilot.probe_ms')::float,
 'operations',200);
ROLLBACK;
"""
    records = sandbox_sql(compose, "sandbox", block * 5, deadline)
    if len(records) != 5 or any(not math.isfinite(r["elapsed_ms"]) or
                                r["elapsed_ms"] <= 0 for r in records):
        raise baseline.MeasurementError("Invalid write measurements")
    measured = records[1:]
    return {"warmups": records[:1], "batches": measured,
            "operations_per_second": 800000 / sum(r["elapsed_ms"] for r in measured)}


def compare(pairs):
    results = []
    for pair in pairs:
        unchanged, candidate = pair["unchanged"], pair["indexed"]
        a, b = unchanged["reads"]["summary"], candidate["reads"]["summary"]
        values = [a["Q1"]["p50_ms"], b["Q1"]["p50_ms"]]
        values += [s[q]["p95_ms"] for s in (a, b) for q in ("Q2", "Q3")]
        values += [e["writes"]["operations_per_second"] for e in (unchanged, candidate)]
        if any(not math.isfinite(v) or v <= 0 for v in values):
            raise baseline.MeasurementError("Positive finite comparison measurements required")
        improvement = 1 - b["Q1"]["p50_ms"] / a["Q1"]["p50_ms"]
        protected = {q: b[q]["p95_ms"] / a[q]["p95_ms"] - 1 for q in ("Q2", "Q3")}
        write_ratio = (candidate["writes"]["operations_per_second"] /
                       unchanged["writes"]["operations_per_second"])
        results.append({"pair": pair["pair"], "q1_p50_improvement": improvement,
                        "protected_p95_regression": protected,
                        "write_throughput_ratio": write_ratio,
                        "accepted": improvement >= .20 and
                        all(v <= .10 for v in protected.values()) and write_ratio >= .90})
    return {"pairs": results, "accepted": all(r["accepted"] for r in results)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("Output must be a new file in an existing directory")
    compose = ["docker", "compose", "-f", str(baseline.ROOT / "compose.yaml"),
               "--env-file", str(baseline.ROOT / ".env")]
    deadline = time.monotonic() + 900
    report = {"status": "incomplete", "started_utc": datetime.now(timezone.utc).isoformat(),
              "candidate": DEFINITION, "dataset": "workload-v1", "model": None,
              "llm_tokens": 0, "client": platform.platform(), "pairs": [],
              "metric": "EXPLAIN ANALYZE Execution Time (ms), TIMING OFF",
              "cache": "warm; result check before every EXPLAIN; physical state not reset",
              "clients": 1, "warmups_per_query": baseline.WARMUPS,
              "samples_per_query": baseline.SAMPLES,
              "write_metric": "200 update/insert operations per timed rollback batch; excludes commit",
              "thresholds": {"q1_p50_improvement_min": .20,
                             "protected_p95_regression_max": .10,
                             "write_throughput_ratio_min": .90}}
    original = None
    cleanup_needed = False
    try:
        sandbox_sql(compose, "sandbox", "SELECT json_build_object('identity_ok',true);", deadline)
        original = baseline.run_sql(compose, "sandbox", baseline.FIXTURE_SQL, deadline)[0]
        baseline.validate_fixture(original)
        # Refuse collisions anywhere in public, including non-index relations.
        collision = sandbox_sql(compose, "sandbox",
            f"SELECT to_json(to_regclass('public.{INDEX}') IS NOT NULL);", deadline)
        if collision != [False]:
            raise baseline.MeasurementError("Experiment relation already exists")
        report["before"] = original
        container = baseline.run_command(compose + ["ps", "-q", "sandbox"], deadline).strip()
        report["container"] = json.loads(baseline.run_command(
            ["docker", "inspect", "--format",
             '{"image_id":{{json .Image}},"memory_bytes":{{.HostConfig.Memory}},'
             '"nano_cpus":{{.HostConfig.NanoCpus}}}', container], deadline))
        for number in range(1, 4):
            pair = {"pair": number}
            report["pairs"].append(pair)
            for indexed in ([False, True] if number % 2 else [True, False]):
                name = "indexed" if indexed else "unchanged"
                print(f"pair {number}/3: {name}", flush=True)
                if indexed:
                    # Mark before dispatch: a timed-out client may have committed DDL.
                    cleanup_needed = True
                    sandbox_sql(compose, "sandbox", DEFINITION + ";", deadline)
                state = baseline.run_sql(compose, "sandbox", baseline.FIXTURE_SQL, deadline)[0]
                validate_state(state, original, indexed)
                entry = {"reads": baseline.measure_round(compose, "sandbox", number, deadline),
                         "writes": write_probe(compose, deadline)}
                pair[name] = entry
                if indexed:
                    entry["index_bytes"] = sandbox_sql(compose, "sandbox",
                        f"SELECT to_json(pg_relation_size('public.{INDEX}'));", deadline)[0]
                state = baseline.run_sql(compose, "sandbox", baseline.FIXTURE_SQL, deadline)[0]
                validate_state(state, original, indexed)
                if indexed:
                    sandbox_sql(compose, "sandbox", f"DROP INDEX public.{INDEX};", deadline)
                    cleanup_needed = False
        report["comparison"] = compare(report["pairs"])
        report["status"] = "complete"
    except (baseline.MeasurementError, OSError, ValueError, KeyError, TypeError, IndexError) as error:
        report["error"] = str(error) if isinstance(error, baseline.MeasurementError) else type(error).__name__
    finally:
        if cleanup_needed:
            try:
                # Separate cleanup budget remains available after measurement timeout.
                sandbox_sql(compose, "sandbox", f"DROP INDEX IF EXISTS public.{INDEX};",
                            time.monotonic() + 60)
            except (baseline.MeasurementError, ValueError, OSError):
                report["cleanup_error"] = "Index cleanup failed; manual sandbox inspection required"
                report["status"] = "incomplete"
        if original is not None:
            try:
                report["after"] = baseline.run_sql(compose, "sandbox", baseline.FIXTURE_SQL,
                                                   time.monotonic() + 60)[0]
                validate_state(report["after"], original, False)
                report["restored"] = True
            except (baseline.MeasurementError, ValueError, KeyError, TypeError, IndexError, OSError):
                report["restored"] = False
                report["status"] = "incomplete"
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
    print(f"{report['status']}: {args.output}; SHA256 {digest}")
    return 0 if report["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
