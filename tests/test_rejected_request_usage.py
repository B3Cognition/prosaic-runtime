"""A rejected request that provider_retries re-sends counts as zero reported tokens when it is never billed (#59).

Agents, tools and values are synthetic. No real model, key or network; waits are recorded, not slept.
"""

from dataclasses import replace

import pytest

from prosaic_runtime import EndpointConfig, ExecutionBudget, ProsaicRuntime, RuntimeConfig
from support.conversation_server import ConversationFixture
from test_provider_retry import PROVIDERS, _closed_port, calls, counted_tool, retrying, turn, waits  # noqa: F401

CAP = 10_000


def capped(fx):
    return replace(fx.policy, max_reported_tokens=CAP)


def usage_complete(result):
    return result.evidence.to_dict()['usageComplete']


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [429, 529])
@pytest.mark.parametrize('cap', [False, True])
def test_a_re_sent_unbilled_rejection_counts_as_zero_with_or_without_a_cap(provider, status, cap, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1), capped(fx) if cap else None)
        assert len(fx.requests) == 2
    assert result.result.exit_code == 0 and result.failure is None
    assert (result.provider_retries_used, result.provider_retry_causes) == (1, ('httpStatus',))
    assert usage_complete(result) is True and result.evidence.to_dict()['providerAttempts'] == 2
    assert result.result.token_usage is not None and result.result.token_usage > 0


@pytest.mark.parametrize('provider', PROVIDERS)
def test_rejection_after_a_tool_round_is_re_sent_under_a_cap_without_running_the_tool_again(provider, waits):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(1))
        fx.queue_http_failure(429)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1), replace(capped(fx), allowed_tools=frozenset({'lookup'})))
    assert result.result.exit_code == 0 and len(effects) == 1
    assert usage_complete(result) is True and result.evidence.to_dict()['providerAttempts'] == 3


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_refused_connection_is_re_sent_under_a_cap_and_the_last_attempt_stays_unknown(provider, waits):
    with ConversationFixture(provider) as fx:
        endpoint = fx.runtime.config.profiles['local']
        config = RuntimeConfig({'local': EndpointConfig(f'http://127.0.0.1:{_closed_port()}/v1', 'fixture-model',
                                                        provider=provider, features=dict(endpoint.features))},
                               {}, 'local', frozenset())
        result = ProsaicRuntime(config, provider_retries=1).turn(fx.agent, message='Where?', policy=capped(fx))
    # The first refusal is re-sent and counts as zero; the second is not re-sent, so its usage stays unknown.
    assert result.provider_retry_causes == ('connectionRefused',)
    assert result.evidence.to_dict()['providerAttempts'] == 2
    assert usage_complete(result) is False and result.failure.code == 'budgetExceeded'


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [429, 503])
def test_retries_off_keep_unknown_usage_and_the_http_detail_under_a_cap(provider, status, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status, {'Retry-After': '7'})
        result = turn(fx, ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools), capped(fx))
    failure = result.failure
    assert (failure.code, failure.cause, failure.provider_status, failure.retry_after_s) == (
        'budgetExceeded', 'budget', status, 7.0)
    assert usage_complete(result) is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_retries_off_a_shared_budget_still_stops_the_next_turn(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(503)
        fx.queue_text('unused')
        shared = ExecutionBudget(timeout_s=30, max_provider_requests=10, max_tool_calls=10, max_reported_tokens=CAP)
        runtime = ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools)
        with shared.activate():
            first = turn(fx, runtime)
            second = turn(fx, runtime)
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert first.failure.code == second.failure.code == 'budgetExceeded'
    assert shared.usage_complete is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_shared_budget_admits_a_re_sent_429_and_the_next_turn(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429)
        fx.queue_text('Shelf B2.')
        fx.queue_text('Shelf C4.')
        shared = ExecutionBudget(timeout_s=30, max_provider_requests=10, max_tool_calls=10, max_reported_tokens=CAP)
        runtime = retrying(fx, 1)
        with shared.activate():
            first = turn(fx, runtime)
            second = turn(fx, runtime)
    assert first.result.exit_code == second.result.exit_code == 0
    assert first.provider_retries_used == 1 and shared.usage_complete is True


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [400, 401, 500, 502, 503, 504])
def test_a_billed_or_permanent_failure_is_not_re_sent_under_a_cap(provider, status, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3), capped(fx))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert (result.failure.code, result.failure.cause, result.failure.provider_status) == (
        'budgetExceeded', 'budget', status)
    assert usage_complete(result) is False and result.provider_retries_used == 0


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_503_without_a_cap_is_re_sent_as_before_with_unknown_usage(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(503)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1))
    assert result.result.exit_code == 0 and result.provider_retries_used == 1
    assert usage_complete(result) is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_retries_off_without_a_cap_nothing_changes(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429)
        result = turn(fx, ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools))
    assert (result.failure.code, result.failure.cause, result.failure.provider_status) == (
        'providerFailure', 'httpStatus', 429)
    assert usage_complete(result) is False


def test_the_capability_is_advertised():
    assert 'provider_retry_unbilled_usage_v1' in ProsaicRuntime.capabilities
