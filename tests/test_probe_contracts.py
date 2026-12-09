"""Compare synthetic outputs with inspection contracts without a database."""
import copy
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
import inspect_workload as actual
from probe_investigation import synthetic_tools


class ProbeContractTests(unittest.TestCase):
    def setUp(self):
        self.trace = []
        self.tools = synthetic_tools(self.trace)

    def test_schema_contract_and_actual_consumer(self):
        data = self.tools['inspect_schema']()
        self.assertEqual(set(data), {'database', 'user', 'columns', 'indexes', 'possibly_truncated'})
        self.assertIs(type(data['database']), str)
        self.assertIs(type(data['user']), str)
        self.assertIs(type(data['possibly_truncated']), bool)
        for column in data['columns']:
            self.assertEqual(set(column), {'table_name', 'name', 'data_type', 'not_null'})
            for key in ('table_name', 'name', 'data_type'): self.assertIs(type(column[key]), str)
            self.assertIs(type(column['not_null']), bool)
        for index in data['indexes']:
            self.assertEqual(set(index), {'table_name', 'name', 'definition'})
            for value in index.values(): self.assertIs(type(value), str)
        # Supply what the actual SQL returns, then let the real consumer add its flag.
        sql_result = copy.deepcopy(data)
        del sql_result['possibly_truncated']
        with patch.object(actual, '_read_target', return_value=sql_result):
            self.assertEqual(actual.inspect_schema(), data)

    def test_stats_contract_and_actual_consumer(self):
        data = self.tools['inspect_workload_stats']()
        self.assertEqual(set(data), {'database', 'user', 'statements'})
        self.assertIs(type(data['database']), str)
        self.assertIs(type(data['user']), str)
        for row in data['statements']:
            self.assertEqual(set(row), {'query_id', 'query_text', 'text_truncated', 'calls',
                                        'total_exec_ms', 'mean_exec_ms'})
            for key in ('query_id', 'query_text'): self.assertIs(type(row[key]), str)
            self.assertIs(type(row['text_truncated']), bool)
            self.assertIs(type(row['calls']), int)
            for key in ('total_exec_ms', 'mean_exec_ms'): self.assertIn(type(row[key]), (int, float))
            self.assertEqual(row['total_exec_ms'], row['calls'] * row['mean_exec_ms'])
        with patch.object(actual, '_read_target', return_value=copy.deepcopy(data)):
            self.assertEqual(actual.inspect_workload_stats(), data)

    def test_plan_contract_and_actual_consumer(self):
        for name in ('Q1', 'Q2', 'Q3'):
            data = self.tools['inspect_plan'](name)
            self.assertEqual(set(data), {'query_name', 'plan'})
            self.assertEqual(data['query_name'], name)
            self.assertIs(type(data['plan']), dict)
            self.assertIs(type(data['plan']['Plan']), dict)
            self.assertIs(type(data['plan']['Plan']['Node Type']), str)
            identity = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login'}
            with patch.object(actual, '_read_target', return_value=(identity, [copy.deepcopy(data['plan'])])):
                self.assertEqual(actual.inspect_plan(name), data)
        with self.assertRaises(ValueError): self.tools['inspect_plan']('Q4')

    def test_shared_fixture_semantics_and_trace(self):
        schema = self.tools['inspect_schema']()
        stats = self.tools['inspect_workload_stats']()
        q1 = self.tools['inspect_plan']('Q1')
        q2 = self.tools['inspect_plan']('Q2')
        q3 = self.tools['inspect_plan']('Q3')
        columns = {(c['table_name'], c['name']) for c in schema['columns']}
        self.assertIn(('qp_history', 'aid'), columns)
        self.assertIn(('qp_accounts', 'bid'), columns)
        self.assertIn('public.qp_history', stats['statements'][0]['query_text'])
        self.assertIn('ORDER BY mtime DESC, hid DESC', stats['statements'][0]['query_text'])
        scan = q1['plan']['Plan']['Plans'][0]['Plans'][0]
        self.assertEqual((scan['Node Type'], scan['Relation Name'], scan['Filter']),
                         ('Seq Scan', 'qp_history', '(aid = 42)'))
        index = q2['plan']['Plan']['Index Name']
        self.assertIn(index, {i['name'] for i in schema['indexes'] if i['table_name'] == 'qp_accounts'})
        self.assertEqual(q3['plan']['Plan']['Plans'][0]['Relation Name'], 'qp_accounts')
        self.assertEqual([entry['tool'] for entry in self.trace],
                         ['inspect_schema', 'inspect_workload_stats', 'inspect_plan', 'inspect_plan', 'inspect_plan'])


if __name__ == '__main__':
    unittest.main()
