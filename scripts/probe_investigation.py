"""One bounded live investigation using invented data and no database access."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import time
import unittest

from investigate import investigate
from openai_investigator import OpenAIInvestigator


def synthetic_tools(trace):
    def schema(*, timeout_seconds=30):
        columns = [
            ('qp_accounts', 'aid', 'integer'), ('qp_accounts', 'bid', 'integer'),
            ('qp_accounts', 'abalance', 'integer'), ('qp_accounts', 'filler', 'text'),
            ('qp_history', 'hid', 'integer'), ('qp_history', 'aid', 'integer'),
            ('qp_history', 'delta', 'integer'), ('qp_history', 'mtime', 'timestamp without time zone'),
            ('qp_history', 'filler', 'text'),
        ]
        result = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login',
                  'columns': [{'table_name': table, 'name': name, 'data_type': kind, 'not_null': True}
                              for table, name, kind in columns],
                  'indexes': [{'table_name': 'qp_accounts', 'name': 'qp_accounts_pkey',
                               'definition': 'CREATE UNIQUE INDEX qp_accounts_pkey ON public.qp_accounts USING btree (aid)'},
                              {'table_name': 'qp_history', 'name': 'qp_history_pkey',
                               'definition': 'CREATE UNIQUE INDEX qp_history_pkey ON public.qp_history USING btree (hid)'}],
                  'possibly_truncated': False}
        trace.append({'tool': 'inspect_schema', 'arguments': {}, 'result': result})
        return result

    def stats(*, timeout_seconds=30):
        result = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login',
                  'statements': [{'query_id': '1234567890123456789',
                                  'query_text': 'SELECT hid, delta, mtime FROM public.qp_history WHERE aid = $1 ORDER BY mtime DESC, hid DESC LIMIT $2',
                                  'text_truncated': False, 'calls': 500,
                                  'total_exec_ms': 60000.0, 'mean_exec_ms': 120.0}]}
        trace.append({'tool': 'inspect_workload_stats', 'arguments': {}, 'result': result})
        return result

    def plan(query_name, *, timeout_seconds=30):
        if query_name not in ('Q1', 'Q2', 'Q3'):
            raise ValueError('Unknown fixture query')
        plans = {
            'Q1': {'Node Type': 'Limit', 'Plan Rows': 10, 'Plans': [
                {'Node Type': 'Sort', 'Plan Rows': 3, 'Sort Key': ['mtime DESC', 'hid DESC'],
                 'Plans': [{'Node Type': 'Seq Scan', 'Relation Name': 'qp_history',
                            'Alias': 'qp_history', 'Plan Rows': 3, 'Filter': '(aid = 42)'}]}]},
            'Q2': {'Node Type': 'Index Scan', 'Relation Name': 'qp_accounts',
                   'Alias': 'qp_accounts', 'Index Name': 'qp_accounts_pkey', 'Plan Rows': 1,
                   'Index Cond': '(aid = 42)'},
            'Q3': {'Node Type': 'Aggregate', 'Plan Rows': 1, 'Plans': [
                {'Node Type': 'Seq Scan', 'Relation Name': 'qp_accounts',
                 'Alias': 'qp_accounts', 'Plan Rows': 10000, 'Filter': '(bid = 3)'}]},
        }
        result = {'query_name': query_name, 'plan': {'Plan': plans[query_name]}}
        trace.append({'tool': 'inspect_plan', 'arguments': {'query_name': query_name}, 'result': result})
        return result

    return {'inspect_schema': schema, 'inspect_workload_stats': stats, 'inspect_plan': plan}


def run_probe(model):
    trace = []
    started = time.monotonic()
    outcome = investigate(model, synthetic_tools(trace), max_turns=12, max_tool_calls=10, timeout_seconds=120)
    return {'recorded_utc': datetime.now(timezone.utc).isoformat(), 'model': model.model,
            'synthetic_only': True, 'outcome': outcome, 'tool_trace': trace,
            'elapsed_seconds': round(time.monotonic() - started, 3), 'requests': model.requests,
            'reported_input_tokens': model.input_tokens, 'reported_output_tokens': model.output_tokens,
            'estimated_cost_usd': model.estimated_cost_usd,
            'cost_note': 'Estimate from reported completed responses at uncached standard rates; '
                         'failed or incomplete requests may have unreported usage.',
            'estimated_max_usd': model.estimated_max_usd}


def write_probe(path, model_factory=OpenAIInvestigator):
    # Reserve the evidence path before making any request; never overwrite evidence.
    with path.open('x', encoding='utf-8') as destination:
        destination.write('{"status":"incomplete"}\n')
        destination.flush()
        report = run_probe(model_factory())
        destination.seek(0)
        json.dump(report, destination, indent=2)
        destination.write('\n')
        destination.truncate()
    return report


class OfflineTests(unittest.TestCase):
    def test_synthetic_tools(self):
        trace = []
        tools = synthetic_tools(trace)
        self.assertEqual(tools['inspect_plan']('Q1')['query_name'], 'Q1')
        self.assertEqual(tools['inspect_workload_stats']()['statements'][0]['calls'], 500)
        self.assertEqual(len(tools['inspect_schema']()['columns']), 9)
        self.assertEqual(len(trace), 3)

    def test_evidence_and_refusal_to_overwrite(self):
        class Fake:
            model = 'synthetic'; requests = 0; input_tokens = 0; output_tokens = 0
            estimated_cost_usd = 0; estimated_max_usd = 0
            def next_step(self, history, **budget):
                return {'type': 'finish', 'conclusion': 'Synthetic outcome.'}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'result.json'
            report = write_probe(path, Fake)
            self.assertEqual(report['outcome']['status'], 'finished')
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), report)
            with self.assertRaises(FileExistsError): write_probe(path, Fake)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.self_test:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(OfflineTests))
        return 0 if result.wasSuccessful() else 1
    if args.output is None:
        parser.error('--output is required for the live probe')
    try:
        report = write_probe(args.output)
    except (OSError, ValueError) as exc:
        print('Probe could not write evidence:', type(exc).__name__)
        return 1
    print(json.dumps(report, indent=2))
    return 0 if report['outcome']['status'] == 'finished' else 1


if __name__ == '__main__':
    raise SystemExit(main())
