"""Opt-in in-turn provider retry: only safe failures, same request bytes, no tool re-runs, inside every budget.

Agents, tools and values are synthetic. No real model, key or network; waits are recorded, not slept.
"""

from dataclasses import fields, replace
import json
import socket

import pytest

from prosaic_runtime import ProsaicRuntime, RunPolicy, RuntimeConfig, TurnAdmissionError, TurnLimits
from prosaic_runtime import provider_retry
from support.conversation_server import ConversationFixture

PROVIDERS = ('openai-compatible', 'anthropic')


@pytest.fixture
def waits(monkeypatch):
    """Record each wait instead of sleeping; jitter at its maximum so backoff is exact."""
    recorded = []
    monkeypatch.setattr(provider_retry, 'sleep', recorded.append)
    monkeypatch.setattr(provider_retry, 'jitter', lambda: 1.0)
    return recorded


def retrying(fx, retries, **options):
    return ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools, provider_retries=retries, **options)


def turn(fx, rt, policy=None, **kwargs):
    return rt.turn(fx.agent, message='Where is the rice?', policy=policy or fx.policy, **kwargs)


def counted_tool(fx):
    effects = []
    fx.add_tool('lookup', lambda args: effects.append(args) or {'shelf': 'B2'})
    return effects


def calls(n):
    return [{'id': f'native-{n}', 'name': 'lookup', 'arguments': '{}'}]


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [429, 503, 529])
def test_a_retryable_status_is_re_sent_once_and_the_turn_succeeds(provider, status, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1))
        assert fx.raw_requests[0] == fx.raw_requests[1]  # The same request bytes, re-sent.
    assert result.result.exit_code == 0 and result.result.stdout == 'Shelf B2.' and result.failure is None
    assert (result.provider_retries_used, result.provider_retry_causes) == (1, ('httpStatus',))
    assert sum(waits) == pytest.approx(0.5)  # First backoff step: 0.5 s at full jitter.
    assert result.evidence.to_dict()['providerAttempts'] == 2


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [400, 401, 403, 408, 413, 500, 502, 504])
def test_an_unsafe_or_permanent_status_is_never_re_sent(provider, status, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert result.failure.provider_status == status and result.failure.retryable is False
    assert (result.provider_retries_used, result.provider_retry_causes, waits) == (0, (), [])


@pytest.mark.parametrize('provider', PROVIDERS)
def test_retry_after_shorter_than_the_deadline_is_honoured(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429, {'Retry-After': '3'})
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1))
    assert result.result.exit_code == 0 and sum(waits) == pytest.approx(3.0)
    assert max(waits) <= 0.25  # Waited in slices so cancellation is observed.


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('header', ['30', 'http-date'])
def test_retry_after_beyond_the_deadline_ends_the_turn_at_once(provider, header, waits):
    import email.utils
    import time
    value = email.utils.formatdate(time.time() + 30, usegmt=True) if header == 'http-date' else header
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429, {'Retry-After': value})
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3), policy=replace(fx.policy, timeout_s=10))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert waits == [] and result.provider_retries_used == 0
    assert result.failure.retryable is True and 25 <= result.failure.retry_after_s <= 30
    assert result.result.metadata['failure_reason'] == 'providerFailure'


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('header', ['99999999999', '1' + '0' * 40])
def test_a_retry_after_of_more_than_ten_digits_is_not_re_sent_early(provider, header, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429, {'Retry-After': header})
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert waits == [] and result.provider_retries_used == 0
    assert result.failure.retry_after_s == 86_400.0


@pytest.mark.parametrize('provider', PROVIDERS)
def test_backoff_that_would_overrun_the_deadline_is_not_attempted(provider, waits, monkeypatch):
    monkeypatch.setattr(provider_retry, 'MIN_ATTEMPT_S', 60.0)
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(503)
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3), policy=replace(fx.policy, timeout_s=30))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert waits == [] and result.failure.provider_status == 503


@pytest.mark.parametrize('provider', PROVIDERS)
def test_the_allowance_bounds_the_retries_and_backoff_grows(provider, waits):
    with ConversationFixture(provider) as fx:
        for _ in range(3):
            fx.queue_http_failure(503)
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 2))
        assert len(fx.requests) == 3
        fx.responses.clear()
    assert result.failure.provider_status == 503 and result.failure.code == 'providerFailure'
    assert (result.provider_retries_used, result.provider_retry_causes) == (2, ('httpStatus', 'httpStatus'))
    assert sum(waits) == pytest.approx(0.5 + 1.0)


@pytest.mark.parametrize('provider', PROVIDERS)
def test_tools_never_run_again_across_a_provider_retry(provider, waits):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(1))
        fx.queue_http_failure(429, {'Retry-After': '1'})
        fx.queue_http_failure(503)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 3))
        assert len(fx.requests) == 4
        assert fx.raw_requests[1] == fx.raw_requests[2] == fx.raw_requests[3]
    assert effects == [{}]  # The side effect happened once, before the failures, and never again.
    assert result.result.exit_code == 0 and result.provider_retry_causes == ('httpStatus', 'httpStatus')
    evidence = result.evidence.to_dict()
    assert (evidence['providerAttempts'], evidence['toolAttempts'], len(evidence['toolOutcomes'])) == (4, 1, 1)
    roles = [m['role'] for m in result.completed_turn.to_dict()['messages']]
    assert roles == ['user', 'assistant', 'tool', 'assistant']


@pytest.mark.parametrize('provider', PROVIDERS)
def test_max_provider_requests_bounds_the_retries(provider, waits):
    with ConversationFixture(provider) as fx:
        for _ in range(3):
            fx.queue_http_failure(429)
        result = turn(fx, retrying(fx, 3), policy=replace(fx.policy, max_provider_requests=2))
        assert len(fx.requests) == 2
        fx.responses.clear()
    # The turn ends with the provider's failure, not with the budget.
    assert result.failure.code == 'providerFailure' and result.failure.provider_status == 429
    assert result.provider_retries_used == 1 and result.evidence.to_dict()['providerAttempts'] == 2


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_single_request_budget_leaves_no_room_for_a_retry(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(503)
        result = turn(fx, retrying(fx, 3), policy=replace(fx.policy, max_provider_requests=1))
        assert len(fx.requests) == 1
    assert result.failure.provider_status == 503 and result.provider_retries_used == 0 and waits == []


def _closed_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_refused_connection_is_re_sent_within_the_allowance(provider, waits):
    from prosaic_runtime import EndpointConfig
    with ConversationFixture(provider) as fx:
        endpoint = fx.runtime.config.profiles['local']
        config = RuntimeConfig({'local': EndpointConfig(f'http://127.0.0.1:{_closed_port()}/v1', 'fixture-model',
                                                        provider=provider, features=dict(endpoint.features))},
                               {}, 'local', frozenset())
        result = ProsaicRuntime(config, provider_retries=2).turn(fx.agent, message='Where?', policy=fx.policy)
    assert result.failure.cause == 'connectionRefused'
    assert result.provider_retry_causes == ('connectionRefused', 'connectionRefused')
    assert result.evidence.to_dict()['providerAttempts'] == 3


def test_cancellation_during_the_wait_ends_the_turn(monkeypatch):
    state = {'cancel': False}
    monkeypatch.setattr(provider_retry, 'sleep', lambda s: state.update(cancel=True))
    with ConversationFixture('openai-compatible') as fx:
        fx.queue_http_failure(429, {'Retry-After': '2'})
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 1), cancelled=lambda: state['cancel'])
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert result.failure.code == 'cancelled' and result.provider_retries_used == 0


@pytest.mark.parametrize('value', [-1, 4, True, 1.0, '1', None])
def test_the_allowance_is_an_integer_from_zero_to_three(value):
    with ConversationFixture('openai-compatible') as fx:
        with pytest.raises(ValueError, match='provider_retries'):
            ProsaicRuntime(fx.runtime.config, provider_retries=value)
    assert 'provider_retries' not in {field.name for field in fields(RuntimeConfig)}
    assert 'provider_retries' not in {field.name for field in fields(RunPolicy)}


def test_the_allowance_is_part_of_turn_identity_only_when_on():
    with ConversationFixture('openai-compatible') as fx:
        off = ProsaicRuntime(fx.runtime.config, provider_retries=0).prepare_turn(fx.agent, message='Hi', policy=fx.policy)
        default = fx.runtime.prepare_turn(fx.agent, message='Hi', policy=fx.policy)
        on = retrying(fx, 2).prepare_turn(fx.agent, message='Hi', policy=fx.policy)
        assert off._encoded == default._encoded and b'providerRetries' not in off._encoded
        assert json.loads(on._encoded)['providerRetries'] == 2 and on.context_identity != off.context_identity
        with pytest.raises(TurnAdmissionError) as refused:
            fx.runtime.turn(on)
        assert refused.value.code == 'bindingMismatch' and fx.requests == []


def test_a_frozen_turn_keeps_the_allowance_and_restores_only_under_it(waits):
    with ConversationFixture('openai-compatible') as fx:
        rt = retrying(fx, 1)
        prepared = rt.prepare_turn(fx.agent, message='Current', input_data={'selected': 'x'},
                                   input_profile='pack-v1', policy=fx.policy)
        frozen = prepared.export_frozen_input()
        assert frozen.to_dict()['bindings']['providerRetries'] == 1
        restored = rt.restore_turn(fx.agent, frozen_input=frozen, policy=fx.policy, limits=TurnLimits())
        assert restored._encoded == prepared._encoded
        with pytest.raises(TurnAdmissionError):
            fx.runtime.restore_turn(fx.agent, frozen_input=frozen, policy=fx.policy, limits=TurnLimits())
        fx.queue_http_failure(503)
        fx.queue_text('Shelf B2.')
        result = rt.turn(restored)
    assert result.result.exit_code == 0 and result.provider_retries_used == 1


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_reset_after_sending_is_never_re_sent(provider, waits):
    from support.raw_http import RawServer, endpoint_runtime
    with ConversationFixture(provider) as fx, RawServer([None, None]) as server:
        result = turn(fx, endpoint_runtime(fx, server.url, provider_retries=3))
        assert len(server.requests) == 1
    assert (result.failure.cause, result.failure.retryable) == ('connection', False)
    assert result.provider_retries_used == 0 and waits == []


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_garbled_reply_is_never_re_sent(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.responses.append((200, 'application/json', b'{"choices": [garbled'))
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert result.failure.cause == 'malformedReply' and result.provider_retries_used == 0 and waits == []


def test_an_interrupted_stream_is_never_re_sent(waits):
    with ConversationFixture('openai-compatible') as fx:
        fx.streaming = True
        chunk = {'choices': [{'index': 0, 'delta': {'content': 'Shelf'}, 'finish_reason': None}]}
        fx.responses.append((200, 'text/event-stream', f'data: {json.dumps(chunk)}\n\n'.encode()))
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert result.failure.cause == 'connection' and result.provider_retries_used == 0 and waits == []


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_read_timeout_is_never_re_sent(provider, waits):
    import time
    with ConversationFixture(provider) as fx:
        fx.responses.append(lambda request: (time.sleep(3), (200, 'application/json', b'{}'))[1])
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3), policy=replace(fx.policy, timeout_s=1))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert result.failure.code == 'timeout' and result.provider_retries_used == 0 and waits == []


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_retryable_failure_after_streamed_text_is_never_re_sent(provider, waits, monkeypatch):
    """before_output is required: here a 429 is classified after text from the same request reached the host."""
    from prosaic_runtime.turn_capture import TurnCapture
    monkeypatch.setattr(TurnCapture, 'before_output', property(lambda self: False))
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429)
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert result.failure.retryable is True and result.failure.before_output is False
    assert result.provider_retries_used == 0 and waits == []


def test_a_success_reports_no_retries():
    with ConversationFixture('openai-compatible') as fx:
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 3))
    assert (result.failure, result.provider_retries_used, result.provider_retry_causes) == (None, 0, ())
