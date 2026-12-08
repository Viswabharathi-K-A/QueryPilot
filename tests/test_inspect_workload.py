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


if __name__ == '__main__':
    unittest.main()
