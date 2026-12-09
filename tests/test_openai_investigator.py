import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from investigate import investigate
from openai_investigator import AdapterError, OpenAIInvestigator, read_api_key


def response(output, status='completed', usage=None):
    return io.BytesIO(json.dumps({'status': status, 'output': output,
                                  'usage': usage if usage is not None else
                                  {'input_tokens': 100, 'output_tokens': 10}}).encode())


def call(name, args, call_id):
    return {'type': 'function_call', 'name': name, 'arguments': json.dumps(args), 'call_id': call_id}


class AdapterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.env_file = Path(directory.name) / '.env'
        self.env_file.write_text('OPENAI_API_KEY=test-secret\n', encoding='utf-8')
        env_path = patch('openai_investigator.ENV_FILE', self.env_file)
        env_path.start()
        self.addCleanup(env_path.stop)

    def test_key_from_file_ignores_environment_and_accepts_quotes(self):
        self.env_file.write_text('# comment\nOTHER=value\nOPENAI_API_KEY="file-key"\n', encoding='utf-8')
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'session-key'}):
            self.assertEqual(read_api_key(), 'file-key')
            with patch('urllib.request.urlopen', return_value=response([{'type': 'message', 'content':
                    [{'type': 'output_text', 'text': 'Done.'}]}])) as urlopen:
                OpenAIInvestigator().next_step([])
            self.assertEqual(urlopen.call_args.args[0].get_header('Authorization'), 'Bearer file-key')

    def test_missing_duplicate_and_invalid_keys_fail_without_fallback(self):
        for content in ('OTHER=value\n', 'OPENAI_API_KEY=\n',
                        'OPENAI_API_KEY=one\nOPENAI_API_KEY=two\n',
                        'OPENAI_API_KEY=bad value\n', 'OPENAI_API_KEY="unclosed\n'):
            self.env_file.write_text(content, encoding='utf-8')
            with patch.dict(os.environ, {'OPENAI_API_KEY': 'session-key'}):
                with self.assertRaises(AdapterError):
                    read_api_key()
        self.env_file.unlink()
        with self.assertRaises(AdapterError):
            read_api_key()

    def test_loop_continuation_and_usage(self):
        outputs = [response([{'type': 'reasoning', 'id': 'r1'}, call('inspect_plan', {'query_name': 'Q1'}, 'c1')]),
                   response([call('inspect_schema', {}, 'c2')]),
                   response([{'type': 'message', 'content': [{'type': 'output_text', 'text': 'Done.'}]}])]
        model = OpenAIInvestigator()
        with patch('urllib.request.urlopen', side_effect=outputs) as urlopen:
            result = investigate(model, {'inspect_plan': lambda name, **kw: {'query': name},
                                         'inspect_schema': lambda **kw: {'indexes': []}})
        self.assertEqual(result['status'], 'finished')
        self.assertEqual(result['tool_calls'], 2)
        self.assertEqual((model.input_tokens, model.output_tokens), (300, 30))
        self.assertAlmostEqual(model.estimated_cost_usd, .0009)
        second = json.loads(urlopen.call_args_list[1].args[0].data)
        self.assertIn({'type': 'reasoning', 'id': 'r1'}, second['input'])
        self.assertEqual(second['input'][-2]['call_id'], 'c1')
        self.assertEqual(json.loads(second['input'][-2]['output']), {'query': 'Q1'})
        self.assertIn('Remaining tool calls: 9', second['input'][-1]['content'])
        self.assertEqual(second['max_output_tokens'], 1024)

    def test_invalid_responses(self):
        bad = [response([], status='incomplete'), response([], usage={}),
               response([call('inspect_schema', {}, 'a'), call('inspect_schema', {}, 'b')]),
               response([{'type': 'function_call', 'name': 'inspect_plan', 'arguments': 'bad', 'call_id': 'x'}]),
               response([])]
        for value in bad:
            with patch('urllib.request.urlopen', return_value=value):
                with self.assertRaises(AdapterError): OpenAIInvestigator().next_step([])

    def test_timeout_and_limits(self):
        with patch('urllib.request.urlopen', side_effect=TimeoutError('test-secret')):
            with self.assertRaises(AdapterError) as exc: OpenAIInvestigator().next_step([])
            self.assertNotIn('test-secret', str(exc.exception))
        with self.assertRaises(AdapterError): OpenAIInvestigator(model='unknown')
        with self.assertRaises(AdapterError): OpenAIInvestigator(max_requests=13)
        adapter = OpenAIInvestigator(max_requests=1)
        with patch('urllib.request.urlopen', return_value=response([call('inspect_schema', {}, 'c')])):
            adapter.next_step([])
        with self.assertRaises(AdapterError): adapter.next_step([{'name': 'inspect_schema', 'arguments': {}, 'result': {}}])

    def test_finalization_disables_tools_and_bounds_timeout(self):
        output = response([{'type': 'message', 'content': [{'type': 'output_text',
                            'text': 'Insufficient evidence for an index.'}]}])
        with patch('urllib.request.urlopen', return_value=output) as urlopen:
            result = OpenAIInvestigator().next_step([], remaining_tool_calls=0, finalizing=True, timeout_seconds=2)
        body = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(body['tools'], [])
        self.assertIn('insufficient evidence', body['input'][-1]['content'])
        self.assertEqual(urlopen.call_args.kwargs['timeout'], 2)
        self.assertIn('Insufficient evidence', result['conclusion'])
        with patch('urllib.request.urlopen', return_value=response([call('inspect_schema', {}, 'c')])):
            with self.assertRaises(AdapterError):
                OpenAIInvestigator().next_step([], remaining_tool_calls=0, finalizing=True)

    def test_mismatched_result_and_oversized_request(self):
        adapter = OpenAIInvestigator()
        with patch('urllib.request.urlopen', return_value=response([call('inspect_schema', {}, 'c')])):
            adapter.next_step([])
        with self.assertRaises(AdapterError): adapter.next_step([{'name': 'inspect_plan', 'arguments': {}, 'result': {}}])
        with self.assertRaises(AdapterError): adapter.next_step([{'name': 'inspect_schema', 'arguments': {}, 'result': 'x' * 20000}])


if __name__ == '__main__':
    unittest.main()
