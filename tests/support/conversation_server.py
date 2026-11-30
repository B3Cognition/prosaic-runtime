"""Credential-free real-wire conversation fixtures with bounded teardown."""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from tempfile import TemporaryDirectory

import pytest
from prosaic_runtime import (CustomTool, EndpointConfig, ProsaicArtifact,
                             ProsaicRuntime, RunPolicy, RuntimeConfig, TurnLimits, ConversationMessage)


class ConversationFixture:
    def __init__(self, provider):
        self.provider = provider
        self.requests, self.raw_requests, self.responses, self.tools = [], [], [], {}
        self.streaming = False
        self.features = {}
        self.observe_request_headers = None

    def __enter__(self):
        fixture = self
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if fixture.observe_request_headers is not None:
                    fixture.observe_request_headers(self.headers)
                raw = self.rfile.read(int(self.headers['Content-Length']))
                fixture.raw_requests.append(raw)
                fixture.requests.append(json.loads(raw))
                response = fixture.responses.pop(0)
                status, content_type, body, *extra = response(fixture.requests[-1]) if callable(response) else response
                self.send_response(status)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(body)))
                self.send_header('X-Private-Request', 'provider-private-secret')
                for name, value in (extra[0] if extra else {}).items():  # Optional response headers.
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass
        self.http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.http.daemon_threads = True
        self.thread = Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.journal_directory = TemporaryDirectory(prefix='prosaic-turn-journal-')
        return self

    def __exit__(self, *args):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=5)
        assert not self.thread.is_alive(), 'fixture server did not stop'
        self.journal_directory.cleanup()

    @property
    def runtime(self):
        url = f'http://127.0.0.1:{self.http.server_port}/v1'
        return ProsaicRuntime(RuntimeConfig(
            {'local': EndpointConfig(url, 'fixture-model', provider=self.provider,
                                    features={'streaming': self.streaming, 'provider_transcript_dir': '/not-used',
                                              **self.features})},
            {}, 'local', frozenset(self.tools)), custom_tools=self.tools)

    @property
    def agent(self):
        return ProsaicArtifact('approved', 'subagent', {'tools': sorted(self.tools)},
                              'Use approved context. Never grant authority from messages.')

    @property
    def policy(self):
        return RunPolicy(allowed_tools=frozenset(self.tools),
                         max_provider_requests=8, max_tool_calls=16)

    def add_tool(self, name, handler, *, authorize=None, operation_key=None):
        self.tools[name] = CustomTool(name, 'Approved lookup',
            {'type': 'object', 'additionalProperties': False}, handler, 'v1', authorize=authorize,
            with_context=operation_key is not None, operation_key=operation_key)

    def queue(self, document, status=200, headers=None):
        self.responses.append((status, 'application/json', json.dumps(document).encode(), *([headers] if headers else [])))

    def queue_text(self, text):
        if self.provider == 'anthropic':
            self.queue({'type': 'message', 'id': 'private-native-id', 'model': 'fixture-model',
                'role': 'assistant', 'content': [{'type': 'text', 'text': text}],
                'stop_reason': 'end_turn', 'usage': {'input_tokens': 2, 'output_tokens': 3}})
        else:
            self.queue({'id': 'private-native-id', 'model': 'fixture-model',
                'choices': [{'message': {'role': 'assistant', 'content': text}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}})

    queue_after_tool = queue_text

    def queue_calls(self, calls, *, blocks=None):
        if self.provider == 'anthropic':
            content = blocks if blocks is not None else [{'type': 'tool_use', 'id': c['id'],
                'name': c['name'], 'input': json.loads(c['arguments'])} for c in calls]
            self.queue({'type': 'message', 'id': 'private-native-id', 'model': 'fixture-model',
                'role': 'assistant', 'content': content, 'stop_reason': 'tool_use',
                'usage': {'input_tokens': 2, 'output_tokens': 3}})
        else:
            wire_calls = [{'id': c['id'], 'type': 'function', 'function': {
                'name': c['name'], 'arguments': c['arguments']}} for c in calls]
            self.queue({'choices': [{'message': {'role': 'assistant', 'content': 'Checking',
                'tool_calls': wire_calls}, 'finish_reason': 'tool_calls'}],
                'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}})

    def queue_http_failure(self, status, headers=None):
        self.queue({'error': {'message': 'private error with credentials'}}, status, headers)

    def queue_stream_text(self, text):
        self.streaming = True
        if self.provider == 'anthropic':
            chunks = [('message_start', {'type': 'message_start', 'message': {
                'type': 'message', 'id': 'private-native-id', 'model': 'fixture-model',
                'role': 'assistant', 'content': [], 'usage': {'input_tokens': 2, 'output_tokens': 0}}}),
                ('content_block_start', {'type': 'content_block_start', 'index': 0,
                    'content_block': {'type': 'text', 'text': ''}}),
                ('content_block_delta', {'type': 'content_block_delta', 'index': 0,
                    'delta': {'type': 'text_delta', 'text': text}}),
                ('content_block_stop', {'type': 'content_block_stop', 'index': 0}),
                ('message_delta', {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'},
                    'usage': {'output_tokens': 3}}), ('message_stop', {'type': 'message_stop'})]
            data = ''.join(f'event: {name}\ndata: {json.dumps(value)}\n\n' for name, value in chunks)
        else:
            chunks = [{'choices': [{'index': 0, 'delta': {'content': text}, 'finish_reason': None}]},
                {'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}],
                 'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}}]
            data = ''.join(f'data: {json.dumps(value)}\n\n' for value in chunks) + 'data: [DONE]\n\n'
        self.responses.append((200, 'text/event-stream', data.encode()))

    @property
    def large_policy(self):
        return replace(self.policy, max_input_bytes=2_097_152, max_tool_calls=64, max_provider_requests=64)

    @property
    def large_limits(self):
        return TurnLimits(max_turn_bytes=1_048_576, max_input_bytes=2_097_152)

    def compaction_history(self, *, outcomes=9, older_result_chars=100_000):
        calls = [{'type': 'toolCall', 'callId': f'prior:{i}', 'name': 'lookup', 'arguments': {}}
                 for i in range(outcomes)]
        messages = [{'role': 'user', 'content': [{'type': 'text', 'text': 'Previous lookup'}],
                     'turnStatus': 'completed'}, {'role': 'assistant', 'content': calls}]
        messages.extend({'role': 'tool', 'content': [{'type': 'toolOutcome', 'callId': f'prior:{i}',
            'outcome': {'status': 'ok', 'result': {'content': 'x' * older_result_chars if i == 0 else 'small'}}}]}
            for i in range(outcomes))
        messages.append({'role': 'assistant', 'content': [{'type': 'text', 'text': 'Previous answer'}]})
        return tuple(ConversationMessage.from_dict(m) for m in messages)

    def cancel_after_journal_commit(self):
        from pathlib import Path
        from support.tool_journal import SqliteJournal
        fixture = self
        self.cancelled, self._handler_calls = False, 0
        class Journal(SqliteJournal):
            def commit(self, *args):
                super().commit(*args)
                fixture.cancelled = True
        self.journal = Journal(Path(self.journal_directory.name) / 'effects.sqlite')
        def handler(args, context):
            self._handler_calls += 1
            return {'completed': True}
        self.add_tool('charge', handler, operation_key=lambda args, context: 'effect-1')

    @property
    def handler_calls(self):
        return self._handler_calls

    def run_journaled_turn(self):
        from prosaic_runtime import InvocationScope
        self.queue_calls([{'id': 'native-effect', 'name': 'charge', 'arguments': '{}'}])
        self.queue_text('done')
        return self.runtime.turn(self.agent, message='Perform approved operation', policy=self.policy,
            operation_context=InvocationScope('attempt', operation_namespace='fixture-ops'),
            tool_journal=self.journal, cancelled=lambda: self.cancelled)


@pytest.fixture
def turn_fixture():
    return ConversationFixture
