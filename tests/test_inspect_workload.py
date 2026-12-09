import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import inspect_workload as tool


class InspectTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'QUERYPILOT_INVESTIGATOR_PASSWORD': 'test-secret'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_fixed_target_and_byte_input(self):
        output = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login',
                  'columns': [{'name': 'aid'}], 'indexes': []}
        result = subprocess.CompletedProcess([], 0, json.dumps(output).encode(), b'')
        with patch.object(tool.subprocess, 'run', return_value=result) as run:
            self.assertEqual(tool.inspect_schema(), {**output, 'possibly_truncated': False})
        args, options = run.call_args
        self.assertIn('target', args[0])
        self.assertNotIn('test-secret', str(args[0]))
        self.assertTrue(options['input'].startswith(b'test-secret\n'))
        self.assertIn(b'BEGIN READ ONLY;', options['input'])
        self.assertNotIn(b'test-secret\r\n', options['input'])

    def test_timeout_is_bounded_by_remaining_budget(self):
        output = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login',
                  'columns': [{'name': 'aid'}], 'indexes': []}
        result = subprocess.CompletedProcess([], 0, json.dumps(output).encode(), b'')
        with patch.object(tool.subprocess, 'run', return_value=result) as run:
            tool.inspect_schema(timeout_seconds=2.5)
        self.assertEqual(run.call_args.kwargs['timeout'], 2.5)
        with patch.object(tool.subprocess, 'run') as run:
            with self.assertRaises(tool.InspectionError): tool.inspect_schema(timeout_seconds=0)
            run.assert_not_called()

    def test_invalid_output_and_identity(self):
        for output in (b'not json', b'{}', b'{"database":"other"}'):
            with patch.object(tool.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, output, b'')):
                with self.assertRaises(tool.InspectionError): tool.inspect_schema()

    def test_failures_do_not_expose_secret(self):
        for response in (subprocess.CompletedProcess([], 1, b'', b'test-secret'),
                         subprocess.TimeoutExpired('docker', 30)):
            with patch.object(tool.subprocess, 'run', side_effect=response if isinstance(response, Exception) else None,
                              return_value=response):
                with self.assertRaises(tool.InspectionError) as error: tool.inspect_schema()
                self.assertNotIn('test-secret', str(error.exception))

    def test_missing_or_multiline_password(self):
        for password in ('', 'a\nb'):
            with patch.dict(os.environ, {'QUERYPILOT_INVESTIGATOR_PASSWORD': password}):
                with self.assertRaises(tool.InspectionError): tool.inspect_schema()

    def test_cli_rejects_arguments(self):
        with patch.object(sys, 'argv', ['inspect_workload.py', 'SELECT 1']):
            self.assertEqual(tool.main(), 2)

    def test_stats_empty_and_valid(self):
        row = {'query_id': '-42', 'query_text': 'SELECT $1', 'text_truncated': False,
               'calls': 3, 'total_exec_ms': 5.0, 'mean_exec_ms': 1.5}
        for rows in ([], [row]):
            data = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login',
                    'statements': rows}
            with patch.object(tool.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, json.dumps(data).encode(), b'')) as run:
                self.assertEqual(tool.inspect_workload_stats(), data)
                self.assertIn(b'public.pg_stat_statements', run.call_args.kwargs['input'])
                self.assertIn(b'BEGIN READ ONLY;', run.call_args.kwargs['input'])

    def test_stats_rejects_bad_data(self):
        row = {'query_id': '42', 'query_text': 'SELECT 1', 'text_truncated': False,
               'calls': 1, 'total_exec_ms': 5, 'mean_exec_ms': 2}
        for rows in ([row] * 11, [{**row, 'query_text': 'x' * 513}],
                     [{**row, 'calls': True}], [{**row, 'mean_exec_ms': -1}],
                     [{**row, 'total_exec_ms': 1}, row], [{'query_id': '1'}]):
            with patch.object(tool, '_read_target', return_value={'statements': rows}):
                with self.assertRaises(tool.InspectionError): tool.inspect_workload_stats()

    def test_stats_sanitizes_command_failure(self):
        with patch.object(tool.subprocess, 'run', return_value=subprocess.CompletedProcess(
                [], 1, b'', b'test-secret')):
            with self.assertRaises(tool.InspectionError) as error: tool.inspect_workload_stats()
            self.assertNotIn('test-secret', str(error.exception))

    def test_plan_allowlist_and_fixed_queries(self):
        identity = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login'}
        plan = [{'Plan': {'Node Type': 'Seq Scan'}}]
        output = (json.dumps(identity) + '\n' + json.dumps(plan)).encode()
        for name in ('Q1', 'Q2', 'Q3'):
            with patch.object(tool.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, output, b'')) as run:
                self.assertEqual(tool.inspect_plan(name), {'query_name': name, 'plan': plan[0]})
                sent = run.call_args.kwargs['input']
                self.assertIn(tool.QUERIES[name].encode(), sent)
                self.assertIn(b'EXPLAIN (FORMAT JSON)', sent)
                self.assertNotIn(b'ANALYZE', sent)
                self.assertIn(b'BEGIN READ ONLY', sent)
        for name in ('Q4', 'SELECT 1', None):
            with patch.object(tool.subprocess, 'run') as run:
                with self.assertRaises(tool.InspectionError): tool.inspect_plan(name)
                run.assert_not_called()

    def test_plan_invalid_and_oversized(self):
        identity = {'database': 'querypilot_workload', 'user': 'querypilot_investigator_login'}
        for plan in ([], [{}], [{'Plan': {}}], 'x' * 66000):
            output = (json.dumps(identity) + '\n' + json.dumps(plan)).encode()
            with patch.object(tool.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, output, b'')):
                with self.assertRaises(tool.InspectionError): tool.inspect_plan('Q1')

    def test_plan_command_failure_is_sanitized(self):
        with patch.object(tool.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, b'', b'test-secret')):
            with self.assertRaises(tool.InspectionError) as error: tool.inspect_plan('Q1')
            self.assertNotIn('test-secret', str(error.exception))


if __name__ == '__main__':
    unittest.main()
