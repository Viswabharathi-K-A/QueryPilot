import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
from investigate import InvestigationError, dispatch, investigate


class ScriptedModel:
    def __init__(self, steps):
        self.steps = iter(steps)
        self.seen = []

    def next_step(self, history, **budget):
        self.seen.append(history)
        self.budget = budget
        return next(self.steps)


class InvestigationTests(unittest.TestCase):
    def test_multistep_with_changed_conclusion(self):
        class Model:
            def next_step(self, history, **budget):
                if not history:
                    return {'type': 'tool_call', 'name': 'inspect_plan', 'arguments': {'query_name': 'Q1'}}
                if len(history) == 1:
                    return {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
                return {'type': 'finish', 'conclusion': 'Existing index changes the initial hypothesis.'}
        order = []
        def plan(name, **budget):
            order.append(('plan', name))
            return {'scan': 'sequential'}
        def schema(**budget):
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
        def fail(**budget): raise RuntimeError('secret')
        for fn in (fail, lambda **budget: {'data': 'x' * 17000}):
            model = ScriptedModel([{'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}])
            result = investigate(model, {'inspect_schema': fn})
            self.assertEqual(result['status'], 'tool_error')
            self.assertNotIn('secret', str(result))

    def test_limits(self):
        call = {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
        self.assertEqual(investigate(ScriptedModel([call]), {}, max_tool_calls=0)['status'], 'finalization_error')
        self.assertEqual(investigate(ScriptedModel([call]), {'inspect_schema': lambda **kw: {}}, max_turns=1)['status'], 'finalization_error')
        ticks = iter([0, 0, 121, 121])
        self.assertEqual(investigate(ScriptedModel([call]), {}, clock=lambda: next(ticks))['status'], 'time_limit')

    def test_budget_exhaustion_reserves_final_turn_and_disables_tool(self):
        call = {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
        class Model:
            def __init__(self): self.budgets = []
            def next_step(self, history, **budget):
                self.budgets.append(budget)
                return call if not history else {'type': 'finish', 'conclusion': 'Insufficient evidence to recommend an index.'}
        model = Model()
        called = []
        outcome = investigate(model, {'inspect_schema': lambda **kw: called.append(1) or {}},
                              max_turns=3, max_tool_calls=1)
        self.assertEqual(outcome['status'], 'finished')
        self.assertIn('Insufficient evidence', outcome['conclusion'])
        self.assertEqual(len(called), 1)
        self.assertEqual([b['remaining_tool_calls'] for b in model.budgets], [1, 0])
        self.assertTrue(model.budgets[-1]['finalizing'])
        self.assertEqual(investigate(ScriptedModel([call, call]),
                         {'inspect_schema': lambda **kw: called.append(1) or {}},
                         max_turns=3, max_tool_calls=1)['status'], 'finalization_error')
        self.assertEqual(len(called), 2)

    def test_last_turn_finalizes_even_with_calls_remaining(self):
        model = ScriptedModel([{'type': 'finish', 'conclusion': 'Insufficient evidence.'}])
        self.assertEqual(investigate(model, {}, max_turns=1)['status'], 'finished')
        self.assertTrue(model.budget['finalizing'])

    def test_ten_calls_then_finalization_with_twelve_turn_budget(self):
        class Model:
            def __init__(self): self.seen = []
            def next_step(self, history, **budget):
                self.seen.append(budget)
                if budget['finalizing']:
                    return {'type': 'finish', 'conclusion': 'Insufficient evidence.'}
                return {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
        model = Model()
        result = investigate(model, {'inspect_schema': lambda **kw: {}})
        self.assertEqual((result['status'], result['turns'], result['tool_calls']), ('finished', 11, 10))
        self.assertEqual([b['remaining_tool_calls'] for b in model.seen], list(range(10, -1, -1)))
        self.assertTrue(model.seen[-1]['finalizing'])

    def test_deadline_after_model_failure_and_during_tool(self):
        class Clock:
            value = 0
            def __call__(self): return self.value
        clock = Clock()
        class Model:
            def next_step(self, history, **budget):
                clock.value = 121
                raise TimeoutError()
        self.assertEqual(investigate(Model(), {}, clock=clock)['status'], 'time_limit')
        clock.value = 0
        def timeout(**budget):
            clock.value = 121
            raise TimeoutError()
        call = {'type': 'tool_call', 'name': 'inspect_schema', 'arguments': {}}
        self.assertEqual(investigate(ScriptedModel([call]), {'inspect_schema': timeout}, clock=clock)['status'], 'time_limit')

    def test_invalid_step_and_model_error(self):
        self.assertEqual(investigate(ScriptedModel([{'type': 'finish', 'conclusion': ''}]), {})['status'], 'invalid_step')
        self.assertEqual(investigate(ScriptedModel([]), {})['status'], 'model_error')


if __name__ == '__main__':
    unittest.main()
