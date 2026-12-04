"""A request the provider rejected without processing it counts as zero reported usage (issue #59).

Agents, tools and values are synthetic. No real model, key or network; waits are recorded, not slept.
"""

from dataclasses import replace

import pytest

from prosaic_runtime import EndpointConfig, ProsaicRuntime, RuntimeConfig
from support.conversation_server import ConversationFixture
from test_provider_retry import PROVIDERS, _closed_port, calls, counted_tool, retrying, turn, waits  # noqa: F401

BUDGET = 10_000


def budgeted(fx):
    return replace(fx.policy, max_reported_tokens=BUDGET)


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [429, 503, 529])
def test_a_budgeted_turn_re_sends_a_rejected_request_and_keeps_usage_complete(provider, status, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1), budgeted(fx))
        assert len(fx.requests) == 2
    assert result.result.exit_code == 0 and result.failure is None
    assert (result.provider_retries_used, result.provider_retry_causes) == (1, ('httpStatus',))
    evidence = result.evidence.to_dict()
    assert evidence['usageComplete'] is True and evidence['providerAttempts'] == 2
    assert result.result.token_usage is not None and result.result.token_usage > 0


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_budgeted_turn_without_retries_keeps_the_typed_http_failure(provider, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429)
        result = turn(fx, ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools), budgeted(fx))
    failure = result.failure
    assert (failure.code, failure.cause, failure.provider_status, failure.retryable) == (
        'providerFailure', 'httpStatus', 429, True)
    assert result.evidence.to_dict()['usageComplete'] is True and result.result.token_usage == 0


@pytest.mark.parametrize('provider', PROVIDERS)
def test_rejection_after_a_tool_round_keeps_earlier_usage_and_runs_no_tool_again(provider, waits):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(1))
        fx.queue_http_failure(429)
        fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, 1), replace(budgeted(fx), allowed_tools=frozenset({'lookup'})))
    assert result.result.exit_code == 0 and len(effects) == 1
    evidence = result.evidence.to_dict()
    assert evidence['usageComplete'] is True and evidence['providerAttempts'] == 3


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_refused_connection_counts_as_zero_usage_under_a_budget(provider, waits):
    with ConversationFixture(provider) as fx:
        endpoint = fx.runtime.config.profiles['local']
        config = RuntimeConfig({'local': EndpointConfig(f'http://127.0.0.1:{_closed_port()}/v1', 'fixture-model',
                                                        provider=provider, features=dict(endpoint.features))},
                               {}, 'local', frozenset())
        result = ProsaicRuntime(config, provider_retries=1).turn(fx.agent, message='Where?', policy=budgeted(fx))
    assert (result.failure.code, result.failure.cause) == ('providerFailure', 'connectionRefused')
    assert result.provider_retry_causes == ('connectionRefused',)
    assert result.evidence.to_dict()['usageComplete'] is True


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('status', [400, 401, 500, 502, 504])
def test_other_failures_still_fail_closed_under_a_budget(provider, status, waits):
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(status)
        fx.queue_text('unused')
        result = turn(fx, retrying(fx, 3), budgeted(fx))
        assert len(fx.requests) == 1
        fx.responses.clear()
    assert (result.failure.code, result.failure.cause) == ('budgetExceeded', 'budget')
    assert result.evidence.to_dict()['usageComplete'] is False and result.provider_retries_used == 0


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('retries', [0, 1])
def test_without_a_token_cap_nothing_changes(provider, retries, waits):
    """Unknown usage ends no uncapped turn, so its stored evidence stays as before: usage incomplete."""
    with ConversationFixture(provider) as fx:
        fx.queue_http_failure(429)
        if retries:
            fx.queue_text('Shelf B2.')
        result = turn(fx, retrying(fx, retries))
    assert result.evidence.to_dict()['usageComplete'] is False
    if retries:
        assert result.failure is None and result.provider_retries_used == 1
    else:
        assert (result.failure.code, result.failure.cause, result.failure.provider_status) == (
            'providerFailure', 'httpStatus', 429)
