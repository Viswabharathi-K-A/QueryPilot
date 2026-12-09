"""Connect the bounded investigation loop to filtered fixture inspectors.

Without arguments this runs offline self-tests. A live run requires --output.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import real_investigation_tools as filtered
from investigate import investigate
from openai_investigator import AdapterError, OpenAIInvestigator, read_api_key


def run_probe(model, trace=None):
    """Run a bounded investigation with the fixture's filtered read-only tools."""
    tools = {
        'inspect_schema': filtered.inspect_schema,
        'inspect_workload_stats': filtered.inspect_workload_stats,
        'inspect_plan': filtered.inspect_plan,
    }
    if trace is not None:
        def record(name, operation):
            def invoke(*args, timeout_seconds):
                result = operation(*args, timeout_seconds=timeout_seconds)
                arguments = {'query_name': args[0]} if args else {}
                trace.append({'tool': name, 'arguments': arguments, 'result': result})
                return result
            return invoke
        tools = {name: record(name, operation) for name, operation in tools.items()}
    return investigate(model, tools, max_turns=12, max_tool_calls=10, timeout_seconds=120)


def write_probe(path, model_factory=OpenAIInvestigator):
    """Reserve evidence before a request; retain an incomplete marker on failure."""
    with path.open('x', encoding='utf-8') as destination:
        destination.write('{"status":"incomplete"}\n')
        destination.flush()
        model = model_factory()
        trace = []
        started = time.monotonic()
        outcome = run_probe(model, trace)
        report = {'recorded_utc': datetime.now(timezone.utc).isoformat(),
                  'model': model.model, 'outcome': outcome, 'tool_trace': trace,
                  'elapsed_seconds': round(time.monotonic() - started, 3),
                  'requests': model.requests, 'reported_input_tokens': model.input_tokens,
                  'reported_output_tokens': model.output_tokens,
                  'estimated_cost_usd': model.estimated_cost_usd,
                  'estimated_max_usd': model.estimated_max_usd,
                  'cost_note': 'Estimate from completed responses; failed requests may have unreported usage.'}
        destination.seek(0)
        json.dump(report, destination, indent=2, allow_nan=False)
        destination.write('\n')
        destination.truncate()
    return report


class OfflineTests(unittest.TestCase):
    def test_selected_tools_return_filtered_results_to_model(self):
        from probe_investigation import synthetic_tools

        fixtures = synthetic_tools([])
        schema = fixtures['inspect_schema']()
        stats = fixtures['inspect_workload_stats']()
        plan = fixtures['inspect_plan']('Q1')
        schema['comments'] = 'untrusted secret'
        stats['statements'][0]['query_text'] = 'untrusted secret'
        plan['plan']['Plan']['Filter'] = 'untrusted secret'

        class Model:
            def next_step(self, history, **budget):
                calls = [('inspect_schema', {}), ('inspect_workload_stats', {}),
                         ('inspect_plan', {'query_name': 'Q1'})]
                if len(history) < len(calls):
                    name, arguments = calls[len(history)]
                    return {'type': 'tool_call', 'name': name, 'arguments': arguments}
                self.history = history
                return {'type': 'finish', 'conclusion': 'Inspected fixture.'}

        model = Model()
        with patch.object(filtered.inspect_workload, 'inspect_schema', return_value=schema), \
             patch.object(filtered.inspect_workload, 'inspect_workload_stats', return_value=stats), \
             patch.object(filtered.inspect_workload, 'inspect_plan', return_value=plan) as inspect_plan:
            result = run_probe(model)
        self.assertEqual(result['status'], 'finished')
        self.assertEqual(result['tool_calls'], 3)
        self.assertEqual([item['name'] for item in model.history],
                         ['inspect_schema', 'inspect_workload_stats', 'inspect_plan'])
        self.assertNotIn('untrusted secret', json.dumps(model.history))
        self.assertEqual(model.history[1]['result']['query_identity'], 'not_mapped')
        self.assertEqual(model.history[2]['result']['plan']['node_type'], 'Limit')
        self.assertEqual(inspect_plan.call_args.args, ('Q1',))
        self.assertGreater(inspect_plan.call_args.kwargs['timeout_seconds'], 0)

    def test_invalid_call_never_reaches_inspector(self):
        class Model:
            def next_step(self, history, **budget):
                return {'type': 'tool_call', 'name': 'inspect_plan',
                        'arguments': {'query_name': 'DROP TABLE x'}}

        with patch.object(filtered.inspect_workload, 'inspect_plan') as inspector:
            result = run_probe(Model())
        self.assertEqual(result['status'], 'tool_error')
        inspector.assert_not_called()

    def test_filter_failure_stops_run_without_exposing_details(self):
        class Model:
            def next_step(self, history, **budget):
                return {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}

        with patch.object(filtered.inspect_workload, 'inspect_schema',
                          return_value={'possibly_truncated': True, 'secret': 'private'}):
            result = run_probe(Model())
        self.assertEqual(result['status'], 'tool_error')
        self.assertNotIn('private', json.dumps(result))

    def test_evidence_and_overwrite_refusal(self):
        class Fake:
            model = 'fake'; requests = 0; input_tokens = 0; output_tokens = 0
            estimated_cost_usd = 0; estimated_max_usd = 0
            def next_step(self, history, **budget):
                return {'type': 'finish', 'conclusion': 'No change proposed.'}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'evidence.json'
            report = write_probe(path, Fake)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), report)
            self.assertEqual(report['outcome']['status'], 'finished')
            with self.assertRaises(FileExistsError):
                write_probe(path, Fake)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), report)

    def test_initialization_failure_leaves_incomplete_marker(self):
        def fail():
            raise ValueError('private detail')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'evidence.json'
            with self.assertRaises(ValueError):
                write_probe(path, fail)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'status': 'incomplete'})

    def test_trace_contains_only_filtered_results(self):
        from probe_investigation import synthetic_tools
        raw = synthetic_tools([])['inspect_schema']()
        raw['comments'] = 'private detail'
        class Model:
            def next_step(self, history, **budget):
                return ({'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
                        if not history else {'type': 'finish', 'conclusion': 'Done.'})
        trace = []
        with patch.object(filtered.inspect_workload, 'inspect_schema', return_value=raw):
            result = run_probe(Model(), trace)
        self.assertEqual(result['status'], 'finished')
        self.assertEqual(trace[0]['tool'], 'inspect_schema')
        self.assertNotIn('private detail', json.dumps(trace))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='new evidence file for one live run')
    args = parser.parse_args()
    if args.output is None:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(OfflineTests))
        return 0 if result.wasSuccessful() else 1
    try:
        read_api_key()
    except AdapterError:
        print('OPENAI_API_KEY is unavailable or invalid in project .env; no request made.')
        return 1
    try:
        report = write_probe(args.output)
    except (OSError, ValueError) as exc:
        print('Probe could not create evidence:', type(exc).__name__)
        return 1
    print(json.dumps(report, indent=2))
    return 0 if report['outcome']['status'] == 'finished' else 1


if __name__ == '__main__':
    raise SystemExit(main())
