"""Local JSON-RPC/Streamable HTTP smoke with a fake bridge; never draws real cards.

The TestClient sends requests to the in-process ASGI app. It never contacts
Vercel, user accounts, or the production MCP service.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2] / 'integrations' / 'chatgpt-mcp'
sys.path.insert(0, str(ROOT))
import app as service  # noqa: E402


class FakeBridge:
    def __init__(self):
        self.calls = []

    def revalidate_source(self):
        return None

    def draw_tarot(self, count):
        self.calls.append(('tarot', count))
        return {'fixture_only': 'tarot', 'cards': [{'id': i} for i in range(count)]}

    def cast_meihua(self):
        self.calls.append(('meihua',))
        return {'fixture_only': 'meihua', 'hexagram': 'fixture'}

    def cast_liuyao(self):
        self.calls.append(('liuyao',))
        return {'fixture_only': 'liuyao', 'lines': [7, 8, 7, 8, 7, 8]}


class MCPTransportSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(service.app, base_url='http://localhost')
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def rpc(self, method, params=None, rpc_id=1):
        body = {'jsonrpc': '2.0', 'id': rpc_id, 'method': method}
        if params is not None:
            body['params'] = params
        result = self.client.post('/mcp', json=body, headers={
            'Accept': 'application/json, text/event-stream',
            'MCP-Protocol-Version': '2025-06-18',
        })
        self.assertEqual(result.status_code, 200, result.text[:500])
        payload = result.json()
        self.assertNotIn('error', payload)
        return payload['result']

    def extract_cast(self, result):
        """MCP Python SDK can return structured content or JSON text content."""
        candidates = [result.get('structuredContent')]
        candidates.extend(part.get('text') for part in result.get('content', []) if isinstance(part, dict))
        for candidate in candidates:
            if isinstance(candidate, str):
                try:
                    candidate = json.loads(candidate)
                except ValueError:
                    continue
            if isinstance(candidate, dict):
                if 'selected_method' in candidate or candidate.get('status') == 'existing_cast_preserved':
                    return candidate
                if isinstance(candidate.get('result'), dict):
                    nested = candidate['result']
                    if 'selected_method' in nested or nested.get('status') == 'existing_cast_preserved':
                        return nested
        self.fail('Missing structured cast result in MCP response')

    def test_catalog_exposes_compact_option(self):
        result = self.rpc('tools/list')
        tools = {t['name']: t for t in result['tools']}
        self.assertEqual(set(tools), {'runtime_status', 'get_routing_policy', 'policy_divination',
                                      'policy_plan_batch_chunks', 'policy_batch_divination',
                                      'derive_meihua', 'derive_liuyao', 'get_interpretation_policy'})
        self.assertIn('route_decision', tools['policy_divination']['inputSchema']['properties'])
        self.assertIn('question_id', tools['policy_divination']['inputSchema']['properties'])
        self.assertNotIn('question_summary', tools['policy_divination']['inputSchema']['properties'])
        self.assertIn('items', tools['policy_batch_divination']['inputSchema']['properties'])
        self.assertIn('chunk_size', tools['policy_plan_batch_chunks']['inputSchema']['properties'])
        self.assertIn('owner', tools['get_interpretation_policy']['inputSchema']['properties'])
        self.assertIn('expected_request_sha256',
                      tools['policy_batch_divination']['inputSchema']['properties'])

    def test_explicit_git_sync_admission_discovery_contract(self):
        catalog = {t['name']: t for t in self.rpc('tools/list')['tools']}
        for name, tool in catalog.items():
            with self.subTest(tool=name):
                self.assertTrue(tool['description'].startswith(
                    'Only when the user explicitly requests Git Sync MCP'))
                self.assertIn('authorizes this MCP', tool['description'])
        self.assertIn('Otherwise do not call or probe it',
                      catalog['get_routing_policy']['description'])
        self.assertIn('not admission', service.EXECUTION_SURFACE_NOTICE)
        self.assertIn('server cannot verify it', service.EXECUTION_SURFACE_NOTICE)
        routing = self.extract_policy(self.rpc(
            'tools/call', {'name': 'get_routing_policy', 'arguments': {}}))
        contract = routing['client_contract']
        admission = contract['execution_surface_admission']
        self.assertEqual(admission, service.runtime_status()['execution_surface_admission'])
        self.assertEqual(admission['version'], 'explicit-git-sync-v1')
        self.assertEqual(admission['authority'], 'client_user_intent')
        self.assertTrue(admission['reading_requires_explicit_git_sync'])
        self.assertTrue(admission['maintenance_or_test_requires_explicit_authorization'])
        self.assertFalse(admission['repository_reference_is_admission'])
        self.assertFalse(admission['tool_availability_is_admission'])
        self.assertFalse(admission['ordinary_mcp_probe_allowed'])
        self.assertFalse(admission['silent_fallback_allowed'])
        self.assertFalse(admission['server_verifies_user_intent'])
        self.assertEqual(admission['ordinary_route'], 'repository_native')
        self.assertIn('If not admitted, stop MCP use', routing['next_step'])
        self.assertEqual(set(contract['route_decision_schema']['required']), {
            'source_commit', 'policy_sha256', 'selected_method', 'judgment_function',
            'selection_basis', 'has_horizon', 'has_completion_rule'})
        self.assertFalse(contract['route_decision_schema']['additionalProperties'])
        self.assertEqual(set(catalog['policy_divination']['inputSchema']['properties']),
                         {'question_id', 'route_decision', 'tarot_count', 'include_policy_excerpts'})
        self.assertEqual(set(catalog['policy_plan_batch_chunks']['inputSchema']['properties']),
                         {'items', 'chunk_size'})
        self.assertEqual(set(catalog['policy_batch_divination']['inputSchema']['properties']),
                         {'items', 'expected_request_sha256'})

    def test_policy_first_read_then_http_cast_with_explicit_decision(self):
        owner = self.extract_policy(self.rpc(
            'tools/call', {'name': 'get_routing_policy', 'arguments': {}}))
        from policy_adapter import _bundle
        self.assertTrue(owner['complete'])
        self.assertEqual(owner['text'],
                         _bundle()['owners']['METHOD_ROUTING.md']['content'])
        decision = {
            'source_commit': owner['source_commit'],
            'policy_sha256': owner['policy_sha256'],
            'selected_method': 'meihua',
            'judgment_function': 'process_evolution',
            'selection_basis': 'policy_routing',
            'has_completion_rule': False,
            'has_horizon': False,
        }
        spy = FakeBridge()
        with patch.object(service, 'ENGINE', spy):
            result = self.extract_cast(self.rpc('tools/call', {
                'name': 'policy_divination',
                'arguments': {'question_id': 'q_0123456789abcdef',
                              'route_decision': decision,
                              'include_policy_excerpts': False}}))
        self.assertEqual(result['selected_method'], 'meihua')
        self.assertEqual(result['selected_tool'], 'policy_divination')
        self.assertEqual(result['status'], 'cast_completed')
        self.assertEqual(result['routing_source'], 'client_canonical_policy_read')
        self.assertEqual(spy.calls, [('meihua',)])
        decision['policy_sha256'] = '0' * 64
        with patch.object(service, 'ENGINE', spy):
            rejected = service.policy_divination(
                'q_0123456789abcdef', decision)
        self.assertEqual(rejected['status'], 'invalid_input')
        self.assertEqual(spy.calls, [('meihua',)])

    def test_policy_first_batch_instructions_and_hash_over_http(self):
        import copy
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_batch_cast import FakeBridge as ReceiptBridge

        owner = self.extract_policy(self.rpc(
            'tools/call', {'name': 'get_routing_policy', 'arguments': {}}))
        def choose(method, function):
            return {'source_commit': owner['source_commit'],
                    'policy_sha256': owner['policy_sha256'],
                    'selected_method': method, 'judgment_function': function,
                    'selection_basis': 'policy_routing',
                    'has_completion_rule': False, 'has_horizon': False}
        items = [
            {'question_id': 'q_0123456789abcdef',
             'route_decision': choose('tarot', 'psychology_comparison')},
            {'question_id': 'q_fedcba9876543210',
             'route_decision': choose('meihua', 'process_evolution')},
        ]
        spy = ReceiptBridge()
        def unpack(response):
            value = response.get('structuredContent')
            if value is None:
                value = next(x['text'] for x in response.get('content', [])
                             if isinstance(x, dict) and 'text' in x)
            if isinstance(value, str):
                value = json.loads(value)
            return value.get('result', value)

        with patch.object(service, 'ENGINE', spy):
            plan = unpack(self.rpc('tools/call', {
                'name': 'policy_plan_batch_chunks',
                'arguments': {'items': items, 'chunk_size': 2}}, 220))
            self.assertEqual(spy.calls, [])
            self.assertEqual(plan['routing_mode'], 'policy-first-v1')
            self.assertIn('Call policy_batch_divination', plan['instructions'])
            self.assertNotIn('Call batch_divination', plan['instructions'])
            chunk = plan['chunks'][0]
            result = unpack(self.rpc('tools/call', {
                'name': 'policy_batch_divination',
                'arguments': {'items': chunk['items'],
                              'expected_request_sha256': chunk['request_sha256']}}, 221))
            self.assertEqual(result['status'], 'batch_completed')
            self.assertEqual(result['request_sha256'], chunk['request_sha256'])
            self.assertEqual([r['label'] for r in result['receipts']], ['q_0123456789abcdef', 'q_fedcba9876543210'])
            self.assertIn('policy_batch_divination', result['next_step'])
            self.assertNotIn('subsequent batch_divination', result['next_step'])
            self.assertEqual(spy.calls, ['tarot', 'meihua'])

            tampered = copy.deepcopy(chunk['items'])
            tampered[0]['question_id'] = 'q_0011223344556677'
            denied = self.rpc('tools/call', {
                'name': 'policy_batch_divination',
                'arguments': {'items': tampered,
                              'expected_request_sha256': chunk['request_sha256']}}, 222)
            self.assertFalse(denied.get('isError', False), denied)
            refused = unpack(denied)
            self.assertEqual(refused['status'], 'invalid_input')
            self.assertEqual(refused['reason_code'], 'CHUNK_REQUEST_DIGEST_MISMATCH')
            self.assertEqual(refused['field'], 'expected_request_sha256')
            self.assertIs(refused['cast_executed'], False)
            self.assertEqual(spy.calls, ['tarot', 'meihua'])

    def test_runtime_status_advertises_web_plugin_policy_parity_version(self):
        response = self.rpc('tools/call', {
            'name': 'runtime_status', 'arguments': {}}, 11)
        candidates = [response.get('structuredContent')]
        candidates.extend(item.get('text') for item in response.get('content', [])
                          if isinstance(item, dict))
        status = next((obj for candidate in candidates
                       if (obj := json.loads(candidate) if isinstance(candidate, str) else candidate)
                       and isinstance(obj, dict) and 'interpretation_policy_version' in obj), None)
        self.assertIsNotNone(status)
        self.assertEqual(status['interpretation_policy_version'], 'canonical-owner-parity-v1')
        self.assertEqual(service.MCP_RUNTIME_VERSION, '1.6.3-surface-admission-rc')
        self.assertEqual(status['mcp_runtime_version'], service.MCP_RUNTIME_VERSION)
        capabilities = status['interpretation_policy_capabilities']
        self.assertEqual(capabilities['policy_read_tool'], 'get_interpretation_policy')
        self.assertTrue(capabilities['complete_method_owner_by_default'])
        self.assertTrue(capabilities['complete_output_contract_by_default'])
        self.assertTrue(capabilities['existing_cast_preserves_facts_and_method_policy'])
        self.assertEqual(capabilities['enabled_methods'], ['tarot', 'meihua', 'liuyao'])
        self.assertEqual(status['methods'], capabilities['enabled_methods'])
        routing = self.extract_policy(self.rpc('tools/call', {'name': 'get_routing_policy', 'arguments': {}}))
        self.assertEqual(set(status['methods']), set(routing['client_contract']['route_decision_schema']['properties']['selected_method']['enum']))
        catalog = {t['name']: t for t in self.rpc('tools/list')['tools']}
        self.assertIn('source_commit and policy_sha256', catalog['get_routing_policy']['description'])
        self.assertNotIn('source_commit and sha256', catalog['get_routing_policy']['description'])

    def extract_policy(self, result):
        """Read canonical owner response from MCP structured/text content."""
        candidates = [result.get('structuredContent')]
        candidates.extend(part.get('text') for part in result.get('content', [])
                          if isinstance(part, dict))
        for value in candidates:
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError:
                    continue
            if isinstance(value, dict):
                if 'owner' in value and 'text' in value:
                    return value
                if isinstance(value.get('result'), dict):
                    nested = value['result']
                    if 'owner' in nested and 'text' in nested:
                        return nested
        self.fail('Missing canonical interpretation policy in MCP response')

    def test_current_mcp_documentation_tool_inventory(self):
        root = Path(__file__).resolve().parents[2]
        readme = (root / 'README.md').read_text(encoding='utf-8')
        quickstart = readme.split('## ChatGPT Git Sync MCP｜獨立雲端介面', 1)[1].split('## 快速安裝／第一次使用', 1)[0]
        technical = (root / 'integrations/chatgpt-mcp/README.md').read_text(encoding='utf-8')
        current = technical.split('## Current Policy-first client contract', 1)[1].split('## Historical Git Sync MCP 1.4.2', 1)[0]
        operations = technical.split('## Failure-safe handling of lost batch responses', 1)[1]
        active = quickstart + current + operations
        catalog = {t['name'] for t in self.rpc('tools/list')['tools']}
        for name in catalog - {'runtime_status'}:
            self.assertIn(name, active)
        for retired in ('auto_divination', 'plan_batch_chunks', 'batch_divination',
                        'draw_tarot', 'cast_meihua', 'cast_liuyao'):
            self.assertNotIn(chr(96) + retired + chr(96), active)
            self.assertNotIn(chr(96) + retired + '(', active)
        self.assertIn('git-sync-mcp-v1.6.2', quickstart)

    def test_retired_stochastic_tools_are_unregistered_no_random_draw(self):
        """Direct tools/call to any retired name is denied, including stale clients."""
        retired = ("auto_divination", "plan_batch_chunks", "batch_divination",
                   "draw_tarot", "cast_meihua", "cast_liuyao")
        fake = FakeBridge()
        with patch.object(service, "ENGINE", fake):
            catalog = self.rpc("tools/list")
            names = {x["name"] for x in catalog["tools"]}
            self.assertEqual(names, {
                "runtime_status", "get_routing_policy", "policy_divination",
                "policy_plan_batch_chunks", "policy_batch_divination",
                "get_interpretation_policy", "derive_meihua", "derive_liuyao",
            })
            for name in retired:
                with self.subTest(name=name):
                    # A hidden-but-registered tool is NOT sufficient. A
                    # stale client must fail on tools/call before any draw.
                    arguments = {"question_summary": "anonymous intent"} if name == "auto_divination" else {}
                    response = self.rpc("tools/call", {
                        "name": name, "arguments": arguments})
                    self.assertTrue(response.get("isError", False), (name, response))
                    self.assertNotIn("cast_completed", str(response))
        self.assertEqual(fake.calls, [])

    def test_retired_tools_do_not_bypass_pinned_policy_even_with_valid_payload(self):
        """Prove batch and raw names do not draw even with legacy valid inputs."""
        fake = FakeBridge()
        from test_batch_cast import labeled
        valid_legacy = [
            ("auto_divination", {"question_summary": "comparison"}),
            ("batch_divination", {"items": [labeled("tarot", 0)]}),
            ("draw_tarot", {"count": 2}),
            ("cast_meihua", {}),
            ("cast_liuyao", {}),
        ]
        with patch.object(service, "ENGINE", fake):
            for name, args in valid_legacy:
                with self.subTest(name=name):
                    result = self.rpc("tools/call", {
                        "name": name, "arguments": args})
                    self.assertTrue(result.get("isError"), result)
            for name in ("derive_meihua", "derive_liuyao"):
                self.assertIn(name, {x["name"] for x in self.rpc("tools/list")["tools"]})
        self.assertEqual(fake.calls, [])

    def test_policy_integrity_failure_prevents_cast_over_http(self):
        from policy_adapter import _bundle
        pack = _bundle()
        fake = FakeBridge()
        decision = {
            "source_commit": pack["source_commit"],
            "policy_sha256": "0" * 64,
            "selected_method": "tarot",
            "judgment_function": "psychology_comparison",
            "selection_basis": "policy_routing",
            "has_completion_rule": False,
            "has_horizon": False,
        }
        with patch.object(service, "ENGINE", fake):
            response = self.rpc("tools/call", {
                "name": "policy_divination",
                "arguments": {"question_id": "q_0123456789abcdef",
                              "route_decision": decision},
            })
        self.assertFalse(response.get("isError", False), response)
        parts = [response.get("structuredContent")]
        parts.extend(p.get("text") for p in response.get("content", []) if isinstance(p, dict))
        values = [json.loads(x) if isinstance(x, str) else x for x in parts if x is not None]
        self.assertTrue(any(isinstance(x, dict) and x.get("status") == "invalid_input"
                            for x in values), response)
        self.assertEqual(fake.calls, [])

    def test_paginated_policy_over_transport_preserves_exact_hash_and_no_cast(self):
        import hashlib
        from policy_adapter import _bundle
        pack = _bundle()
        target = pack['owners']['LIUYAO.md']
        fake = FakeBridge()
        offset = 0
        chunks = []
        with patch.object(service, 'ENGINE', fake):
            for _ in range(12):
                response = self.rpc('tools/call', {
                    'name': 'get_interpretation_policy',
                    'arguments': {'method': 'liuyao', 'owner': 'LIUYAO.md',
                                  'offset': offset, 'max_chars': 1357}})
                self.assertFalse(response.get('isError', False))
                page = self.extract_policy(response)
                self.assertEqual(page['source_commit'], pack['source_commit'])
                self.assertEqual(page['sha256'], target['sha256'])
                self.assertEqual(page['offset'], offset)
                chunks.append(page['text'])
                if page['next_offset'] is None:
                    self.assertEqual(page['total_chars'], offset + len(page['text']))
                    break
                offset = page['next_offset']
            else:
                self.fail('Policy pagination did not terminate')
        self.assertEqual(''.join(chunks), target['content'])
        self.assertEqual(hashlib.sha256(''.join(chunks).encode('utf-8')).hexdigest(),
                         target['sha256'])
        self.assertEqual(fake.calls, [])

    def test_invalid_policy_owner_fails_at_mcp_boundary_without_cast(self):
        fake = FakeBridge()
        with patch.object(service, 'ENGINE', fake):
            for method, owner in (('tarot', 'ASTROLOGY.md'),
                                  ('liuyao', '../../README.md'),
                                  ('ziwei', 'LIUYAO.md'),
                                  ('tarot', 'LIUYAO.md'),
                                  ('meihua', 'TAROT.md'),
                                  ('liuyao', 'MEIHUA.md')):
                with self.subTest(method=method, owner=owner):
                    response = self.rpc('tools/call', {
                        'name': 'get_interpretation_policy',
                        'arguments': {'method': method, 'owner': owner}})
                    self.assertFalse(response.get('isError', False), response)
                    candidates = [response.get('structuredContent')]
                    candidates.extend(part.get('text') for part in response.get('content', [])
                                      if isinstance(part, dict))
                    obj = next((parsed for raw in candidates
                                if isinstance((parsed := json.loads(raw)
                                               if isinstance(raw, str) else raw), dict)
                                and parsed.get('status') == 'invalid_input'), None)
                    self.assertIsNotNone(obj, response)
                    self.assertEqual(obj['field'] in ('owner', 'method'), True)
                    self.assertIn('expected', obj)
                    self.assertIs(obj['cast_executed'], False)
        self.assertEqual(fake.calls, [])



if __name__ == '__main__':
    unittest.main(verbosity=2)
