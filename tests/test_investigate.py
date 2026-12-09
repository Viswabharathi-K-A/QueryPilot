import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
from investigate import InvestigationError, dispatch, investigate


class ScriptedModel:
    def __init__(self, steps):
        self.steps = iter(steps)
        self.seen = []

    def next_step(self, history):
        self.seen.append(history)
        return next(self.steps)


class InvestigationTests(unittest.TestCase):
    def test_multistep_with_changed_conclusion(self):
        class Model:
            def next_step(self, history):
                if not history:
                    return {'type': 'tool_call', 'name': 'inspect_plan', 'arguments': {'query_name': 'Q1'}}
                if len(history) == 1:
                    return {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
                return {'type': 'finish', 'conclusion': 'Existing index changes the initial hypothesis.'}
        order = []
        def plan(name):
            order.append(('plan', name))
            return {'scan': 'sequential'}
        def schema():
            order.append(('schema',))
            return {'index': 'existing'}
        result = investigate(Model(), {'inspect_plan': plan, 'inspect_schema': schema})
        self.assertEqual(result['status'], 'finished')
        self.assertEqual(result['tool_calls'], 2)
        self.assertEqual(order, [('plan', 'Q1'), ('schema',)])
        self.assertIn('changes', result['conclusion'])

    def test_invalid_tools_and_sql_never_run(self):
        tools = {'inspect_plan': lambda name: self.fail('must not run')}
        for name, args in [('execute_sql', {'sql': 'DROP TABLE x'}),
                           ('inspect_plan', {'query_name': 'SELECT 1'}),
                           ('inspect_plan', {'query_name': 'Q1', 'sql': 'DROP TABLE x'}),
                           ('inspect_schema', {'sql': 'SELECT 1'})]:
            with self.assertRaises(InvestigationError): dispatch(name, args, tools)

    def test_tool_failure_and_oversized_output(self):
        def fail(): raise RuntimeError('secret')
        for fn in (fail, lambda: {'data': 'x' * 17000}):
            model = ScriptedModel([{'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}])
            result = investigate(model, {'inspect_schema': fn})
            self.assertEqual(result['status'], 'tool_error')
            self.assertNotIn('secret', str(result))

    def test_limits(self):
        call = {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
        self.assertEqual(investigate(ScriptedModel([call]), {}, max_tool_calls=0)['status'], 'tool_limit')
        self.assertEqual(investigate(ScriptedModel([call]), {'inspect_schema': lambda: {}}, max_turns=1)['status'], 'turn_limit')
        ticks = iter([0, 0, 61])
        self.assertEqual(investigate(ScriptedModel([call]), {}, clock=lambda: next(ticks))['status'], 'time_limit')

    def test_invalid_step_and_model_error(self):
        self.assertEqual(investigate(ScriptedModel([{'type': 'finish', 'conclusion': ''}]), {})['status'], 'invalid_step')
        self.assertEqual(investigate(ScriptedModel([]), {})['status'], 'model_error')


if __name__ == '__main__':
    unittest.main()
