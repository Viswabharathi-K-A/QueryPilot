"""Connect the bounded investigation loop to filtered fixture inspectors.

This module does not start a probe on its own. Call run_probe with a model;
the self-tests below use mocked inspectors and never contact a database or API.
"""

import json
import unittest
from unittest.mock import patch

import real_investigation_tools as filtered
from investigate import investigate


def run_probe(model):
    """Run a bounded investigation with the fixture's filtered read-only tools."""
    tools = {
        'inspect_schema': filtered.inspect_schema,
        'inspect_workload_stats': filtered.inspect_workload_stats,
        'inspect_plan': filtered.inspect_plan,
    }
    return investigate(model, tools, max_turns=4, max_tool_calls=3, timeout_seconds=60)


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
            def next_step(self, history):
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
        inspect_plan.assert_called_once_with('Q1')

    def test_invalid_call_never_reaches_inspector(self):
        class Model:
            def next_step(self, history):
                return {'type': 'tool_call', 'name': 'inspect_plan',
                        'arguments': {'query_name': 'DROP TABLE x'}}

        with patch.object(filtered.inspect_workload, 'inspect_plan') as inspector:
            result = run_probe(Model())
        self.assertEqual(result['status'], 'tool_error')
        inspector.assert_not_called()

    def test_filter_failure_stops_run_without_exposing_details(self):
        class Model:
            def next_step(self, history):
                return {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}

        with patch.object(filtered.inspect_workload, 'inspect_schema',
                          return_value={'possibly_truncated': True, 'secret': 'private'}):
            result = run_probe(Model())
        self.assertEqual(result['status'], 'tool_error')
        self.assertNotIn('private', json.dumps(result))


if __name__ == '__main__':
    unittest.main(verbosity=2)
