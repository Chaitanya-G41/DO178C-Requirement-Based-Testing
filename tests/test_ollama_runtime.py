import io
import json
import unittest
from unittest.mock import patch
from agent1.ollama import OllamaClient
from agent1.core import Agent1Error


class RuntimeTests(unittest.TestCase):
    def test_local_endpoint_exact_host(self):
        for endpoint in ('http://127.0.0.1.evil:11435', 'http://localhost@remote:11435', 'https://example.com'):
            with self.assertRaises(Agent1Error):
                OllamaClient(endpoint)

    def test_request_limits_and_metadata(self):
        client = OllamaClient()
        class Response(io.BytesIO):
            pass
        payload = {'response': '{}', 'done': True, 'done_reason': 'stop', 'model': 'qwen3:14b', 'prompt_eval_count': 10}
        with patch.object(client.opener, 'open', return_value=Response(json.dumps(payload).encode())) as opened:
            raw, metadata = client.generate('qwen3:14b', 'short input', {})
        request = json.loads(opened.call_args.args[0].data)
        self.assertFalse(request['think'])
        self.assertEqual(0, request['keep_alive'])
        self.assertEqual(4096, request['options']['num_ctx'])
        self.assertEqual(1536, request['options']['num_predict'])
        self.assertEqual(10, metadata['prompt_eval_count'])

    def test_cloud_rejected(self):
        with self.assertRaises(Agent1Error):
            OllamaClient().generate('qwen:cloud', 'input', {})
