"""The tool-round cap of a conversation turn is a budget outcome, like the tool-call cap.

Agents, tools and values are synthetic. No real model, key or network.
"""

from dataclasses import replace

import pytest

from support.conversation_server import ConversationFixture

PROVIDERS = ('openai-compatible', 'anthropic')


def counted_tool(fx):
    effects = []
    fx.add_tool('lookup', lambda args: effects.append(args) or {'shelf': 'B2'})
    return effects


def calls(n):
    return [{'id': f'native-{n}', 'name': 'lookup', 'arguments': '{}'}]


def capped(fx, rounds=2, **changes):
    return replace(fx.policy, max_tool_rounds=rounds, **changes)


def run(fx, rt, policy, agent=None):
    return rt.turn(agent or fx.agent, message='Where is the rice?', policy=policy)


@pytest.mark.parametrize('provider', PROVIDERS)
def test_the_round_cap_is_a_budget_outcome(provider):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        for n in range(3):
            fx.queue_calls(calls(n))
        result = run(fx, fx.runtime, capped(fx))
        assert len(fx.requests) == 3
    assert effects == [{}, {}]  # The third round's call never ran.
    assert result.result.metadata['failure_reason'] == result.result.stderr == 'budgetExceeded'
    assert result.evidence.to_dict()['failureCode'] == 'budgetExceeded'
    failure = result.failure
    assert (failure.code, failure.cause, failure.transient, failure.retryable, failure.provider_status) == (
        'budgetExceeded', 'toolRoundLimit', False, False, None)


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_round_cap_turn_records_as_a_failed_user_message(provider):
    from prosaic_runtime import ConversationMessage
    with ConversationFixture(provider) as fx:
        counted_tool(fx)
        fx.queue_calls(calls(0))
        fx.queue_calls(calls(1))
        result = run(fx, fx.runtime, capped(fx, rounds=1))
    # A host stores the failed turn with its code; the closed vocabulary already admits it.
    message = ConversationMessage.from_dict({'role': 'user', 'content': [{'type': 'text', 'text': 'Where?'}],
                                             'turnStatus': 'failed', 'failureCode': result.failure.code})
    assert message.to_dict()['failureCode'] == 'budgetExceeded'


def test_run_keeps_its_round_limit_code(tmp_path):
    from prosaic_runtime import RunPolicy
    with ConversationFixture('openai-compatible') as fx:
        counted_tool(fx)
        fx.queue_calls(calls(0))
        fx.queue_calls(calls(1))
        result = fx.runtime.run(fx.agent, 'x', cwd=tmp_path, policy=RunPolicy(
            allowed_tools=frozenset(fx.tools), max_tool_rounds=1, max_provider_requests=4, max_tool_calls=4))
    assert result.metadata['provider_error_code'] == 'tool_round_limit' and 'failure_reason' not in result.metadata

