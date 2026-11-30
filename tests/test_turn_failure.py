"""Typed turn failures: the cause and retry table on every failing path, over real loopback HTTP.

Agents, tools and values are synthetic. No real model, key or network.
"""

from dataclasses import FrozenInstanceError, replace
import email.utils
import json
import time

import pytest

from prosaic_runtime import ProsaicRuntime, TurnFailure
from prosaic_runtime.turn_failure import CAUSES, classify, parse_retry_after
from support.conversation_server import ConversationFixture
from support.raw_http import RawServer, closed_port, endpoint_runtime

PROVIDERS = ('openai-compatible', 'anthropic')
# status -> (transient, retryable). Retryable only where the provider normally did not process the request.
STATUS_TABLE = {
    400: (False, False), 401: (False, False), 403: (False, False), 404: (False, False), 413: (False, False),
    422: (False, False), 408: (True, False), 425: (True, False), 429: (True, True), 500: (True, False),
    501: (False, False), 502: (True, False), 503: (True, True), 504: (True, False), 505: (False, False),
    522: (True, False), 529: (True, True),
}
TRANSIENT_5XX = (500, 502, 503, 504, 520, 521, 522, 523, 524, 529)
# Configuration errors the same request would hit again: never transient, so never retried forever.
PERMANENT_5XX = (501, 505, 506, 507, 508, 510, 511, 599)


def runtime(fx, **options):
    return ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools, **options)


def turn(fx, rt=None, policy=None, **kwargs):
    return (rt or fx.runtime).turn(fx.agent, message='Where is the rice?', policy=policy or fx.policy, **kwargs)


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', sorted(STATUS_TABLE))
def test_every_http_status_has_a_typed_failure(provider, status):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        result = turn(fx)
        assert len(fx.requests) == 1
    transient, retryable = STATUS_TABLE[status]
    assert result.failure == TurnFailure('providerFailure', 'httpStatus', status, None, transient, retryable, True)
    # The closed code and the persisted evidence are unchanged.
    assert result.result.metadata['failure_reason'] == 'providerFailure'
    assert result.evidence.to_dict()['failureCode'] == 'providerFailure'
    assert 'failure' not in json.dumps(result.evidence.to_dict()).replace('failureCode', '')


@pytest.mark.parametrize('status', TRANSIENT_5XX)
def test_transient_server_errors(status):
    failure = classify('providerFailure', {'provider_error_code': 'http_error', 'http_status': status})
    assert (failure.cause, failure.provider_status, failure.transient) == ('httpStatus', status, True)
    assert failure.retryable is (status in {503, 529})


@pytest.mark.parametrize('status', PERMANENT_5XX)
def test_permanent_server_errors_are_not_transient(status):
    failure = classify('providerFailure', {'provider_error_code': 'http_error', 'http_status': status})
    assert (failure.cause, failure.provider_status) == ('httpStatus', status)
    assert failure.transient is False and failure.retryable is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_successful_turn_has_no_failure(provider):
    with ConversationFixture(provider) as fx:
        fx.queue_text('Shelf B2.')
        result = turn(fx)
    assert result.result.exit_code == 0 and result.failure is None


def _http_date(offset_s):
    return email.utils.formatdate(time.time() + offset_s, usegmt=True)


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('header, expected', [
    ('30', 30.0), (' 7 ', 7.0), ('0', 0.0), ('soon', None), ('-5', None), ('1.5', None), ('99999999999', 86_400.0)])
def test_retry_after_delta_seconds_is_reported(provider, header, expected):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429, {'Retry-After': header})
        result = turn(fx)
    assert result.failure.retry_after_s == expected and result.failure.provider_status == 429


@pytest.mark.parametrize('provider', PROVIDERS)
def test_retry_after_http_date_is_reported_as_seconds(provider):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(503, {'Retry-After': _http_date(120)})
        fx.queue_http_failure(503, {'Retry-After': _http_date(-120)})
        later, past = turn(fx), turn(fx)
    assert 110 <= later.failure.retry_after_s <= 121
    assert past.failure.retry_after_s == 0.0  # A date in the past is clamped to zero.


def test_retry_after_parsing_is_bounded():
    now = 1_800_000_000.0
    assert parse_retry_after(email.utils.formatdate(now + 60, usegmt=True), now=now) == 60.0
    assert parse_retry_after('Thu, 01 Jan 2099 00:00:00 -0000', now=now) == 86_400.0  # Capped at one day.
    assert parse_retry_after('86401', now=now) == 86_400.0
    # delay-seconds has no upper bound: a longer value is a very long wait, never an absent header.
    assert parse_retry_after('99999999999', now=now) == 86_400.0
    assert parse_retry_after('1' + '0' * 5000, now=now) == 86_400.0
    assert parse_retry_after('000000000000030', now=now) == 30.0
    for value in (None, 30, '', 'Fri, 99 Foo', '1e3', '٣'):
        assert parse_retry_after(value, now=now) is None


@pytest.mark.parametrize('provider', PROVIDERS)
def test_retry_after_reaches_run_metadata(provider):
    from tempfile import TemporaryDirectory
    from prosaic_runtime import RunPolicy
    with ConversationFixture(provider) as fx, TemporaryDirectory() as cwd:
        fx.queue_http_failure(429, {'Retry-After': '12'})
        result = fx.runtime.run(fx.agent, 'x', cwd=cwd, policy=RunPolicy(max_provider_requests=1, max_tool_calls=1))
    assert result.metadata['http_status'] == 429
    assert result.metadata['raw_response_headers']['retry-after'] == '12'
    assert 'x-private-request' not in result.metadata['raw_response_headers']


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_refused_connection_is_retryable(provider):
    with ConversationFixture(provider) as fx:
        rt = endpoint_runtime(fx, f'http://127.0.0.1:{closed_port()}/v1')
        result = turn(fx, rt)
    assert result.failure == TurnFailure('providerFailure', 'connectionRefused', None, None, True, True, True)
    assert result.evidence.to_dict()['providerAttempts'] == 1


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_reset_after_sending_is_transient_but_not_retryable(provider):
    with ConversationFixture(provider) as fx, RawServer([None]) as server:
        result = turn(fx, endpoint_runtime(fx, server.url))
        assert len(server.requests) == 1
    failure = result.failure
    assert (failure.code, failure.cause, failure.transient, failure.retryable) == (
        'providerFailure', 'connection', True, False)


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_garbled_reply_is_transient_but_not_retryable(provider):
    with ConversationFixture(provider) as fx:
        fx.responses.append((200, 'application/json', b'{"choices": [garbled'))
        result = turn(fx, fx.runtime)
        assert len(fx.requests) == 1
    failure = result.failure
    assert (failure.cause, failure.transient, failure.retryable, failure.provider_status) == (
        'malformedReply', True, False, None)
    assert failure.code == result.result.metadata['failure_reason']


def test_an_interrupted_stream_after_text_is_not_before_output():
    with ConversationFixture('openai-compatible') as fx:
        fx.streaming = True
        chunk = {'choices': [{'index': 0, 'delta': {'content': 'Shelf'}, 'finish_reason': None}]}
        fx.responses.append((200, 'text/event-stream', f'data: {json.dumps(chunk)}\n\n'.encode()))
        events = []
        result = turn(fx, fx.runtime, on_event=events.append)
        assert len(fx.requests) == 1
    assert any(e['event'] == 'text_delta' for e in events)
    failure = result.failure
    assert (failure.code, failure.cause, failure.transient, failure.retryable, failure.before_output) == (
        'incompleteGeneration', 'connection', True, False, False)


def test_a_length_stop_is_an_incomplete_generation():
    with ConversationFixture('openai-compatible') as fx:
        fx.queue({'choices': [{'message': {'role': 'assistant', 'content': 'Shel'}, 'finish_reason': 'length'}],
                  'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}})
        result = turn(fx)
    assert (result.failure.code, result.failure.cause, result.failure.transient) == (
        'incompleteGeneration', 'incompleteGeneration', False)


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_provider_read_timeout_is_transient_but_not_retryable(provider):
    with ConversationFixture(provider) as fx:
        fx.responses.append(lambda request: (time.sleep(3), (200, 'application/json', b'{}'))[1])
        policy = replace(fx.policy, timeout_s=1)
        result = turn(fx, fx.runtime, policy=policy)
    failure = result.failure
    assert (failure.code, failure.cause, failure.transient, failure.retryable) == ('timeout', 'timeout', True, False)


def test_failure_is_frozen_and_validated():
    failure = TurnFailure('providerFailure', 'httpStatus', 429, 1.0, True, True, True)
    with pytest.raises(FrozenInstanceError):
        failure.code = 'timeout'
    for args in [('notACode', 'other'), ('providerFailure', 'notACause'),
                 ('providerFailure', 'httpStatus', 99), ('providerFailure', 'httpStatus', True),
                 ('providerFailure', 'httpStatus', 429, -1.0), ('providerFailure', 'httpStatus', 429, 1),
                 ('providerFailure', 'other', None, None, False, True), ('providerFailure', 'other', None, None, 1)]:
        with pytest.raises(ValueError):
            TurnFailure(*args)


def test_classification_table_for_non_http_codes():
    expectations = {
        ('timeout', None): ('timeout', True), ('cancelled', None): ('cancelled', False),
        ('budgetExceeded', 'tool_call_limit'): ('toolCallLimit', False),
        ('budgetExceeded', 'tool_round_limit'): ('toolRoundLimit', False),
        ('budgetExceeded', 'provider_request_limit'): ('budget', False),
        ('ruleViolation', None): ('rule', False), ('citationViolation', None): ('rule', False),
        ('invalidToolRequest', None): ('toolRequest', False), ('toolEffectUncertain', None): ('tool', False),
        ('contextLimit', None): ('limit', False), ('outputLimit', None): ('limit', False),
        ('accountingFailure', None): ('other', False), ('providerFailure', None): ('other', False),
    }
    for (code, reason), (cause, transient) in expectations.items():
        failure = classify(code, {'failure_reason': reason} if reason else {})
        assert (failure.cause, failure.transient, failure.retryable) == (cause, transient, False), code
    refused = classify('providerFailure', {'provider_error_code': 'url_error'}, refused_before_send=True)
    assert (refused.cause, refused.retryable) == ('connectionRefused', True)
    other = classify('providerFailure', {'provider_error_code': 'url_error'})
    assert (other.cause, other.transient, other.retryable) == ('connection', True, False)
    assert {classify(code, {}).cause for code in ('providerFailure', 'timeout')} <= CAUSES
