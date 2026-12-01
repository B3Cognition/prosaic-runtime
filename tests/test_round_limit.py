"""The tool-round cap: a budget outcome, like the tool-call cap, and an opt-in closing answer.

Agents, tools and values are synthetic. No real model, key or network.
"""

from dataclasses import fields, replace
import json

import pytest

from prosaic_runtime import ProsaicRuntime, RunPolicy, RuntimeConfig, TurnAdmissionError, TurnLimits, Verdict
from prosaic_runtime.round_limit import CLOSING, PLACEHOLDER
from support.conversation_server import ConversationFixture
from support.rules_support import Recorder, tagged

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
    assert result.closed_at_round_limit is False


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



@pytest.mark.parametrize('provider', PROVIDERS)
def test_run_and_turn_report_the_same_round_cap_each_in_its_own_code(tmp_path, provider):
    # Default options, the same runtime, cap and scripted replies: run() keeps its provider code, turn() reports
    # the budget outcome. Both pins sit together so a change to either is seen beside the other.
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        for n in range(4):
            fx.queue_calls(calls(n))
        ran = fx.runtime.run(fx.agent, 'Where is the rice?', cwd=tmp_path, policy=RunPolicy(
            allowed_tools=frozenset(fx.tools), max_tool_rounds=1, max_provider_requests=4, max_tool_calls=4))
        turned = run(fx, fx.runtime, capped(fx, rounds=1))
    assert effects == [{}, {}]  # One round each; the round over the cap never ran.
    assert ran.exit_code == 1 and ran.metadata['provider_error_code'] == 'tool_round_limit'
    assert 'failure_reason' not in ran.metadata
    assert turned.result.metadata['failure_reason'] == 'budgetExceeded'
    assert turned.evidence.to_dict()['failureCode'] == 'budgetExceeded'
    assert (turned.failure.code, turned.failure.cause) == ('budgetExceeded', 'toolRoundLimit')

def closing(fx, **options):
    return ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools, close_at_round_limit=True, **options)


def payload(fx, index):
    return json.loads(fx.raw_requests[index])


def text_of(message):
    content = message['content']
    return content if type(content) is str else ''.join(block.get('text', '') for block in content)


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_closing_answer_comes_from_one_tools_off_request(provider):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        for n in range(3):
            fx.queue_calls(calls(n))
        fx.queue_text('Rice is on shelf B2.')
        result = run(fx, closing(fx), capped(fx))
        assert len(fx.requests) == 4
        last, before = payload(fx, 3), payload(fx, 2)
    assert effects == [{}, {}]
    assert result.result.exit_code == 0 and result.result.stdout == 'Rice is on shelf B2.'
    assert result.failure is None and result.closed_at_round_limit is True
    # Tools stay declared so the history's tool calls remain valid; the choice turns them off.
    assert last['tools'] and last['tool_choice'] == ('none' if provider == 'openai-compatible' else {'type': 'none'})
    assert before['tool_choice'] == ('auto' if provider == 'openai-compatible' else {'type': 'auto'})
    tail = [m for m in last['messages'] if m['role'] != 'system'][-2:]
    assert [m['role'] for m in tail] == ['assistant', 'user']
    assert text_of(tail[0]) == PLACEHOLDER and text_of(tail[1]) == CLOSING
    # The refused round and the host messages stay out of history.
    history = json.dumps(result.completed_turn.to_dict())
    assert PLACEHOLDER not in history and CLOSING not in history
    roles = [m['role'] for m in result.completed_turn.to_dict()['messages']]
    assert roles == ['user', 'assistant', 'tool', 'assistant', 'tool', 'assistant']
    assert result.evidence.to_dict()['providerAttempts'] == 4


@pytest.mark.parametrize('provider', PROVIDERS)
def test_no_closing_request_without_room_in_the_request_budget(provider):
    with ConversationFixture(provider) as fx:
        counted_tool(fx)
        for n in range(3):
            fx.queue_calls(calls(n))
        result = run(fx, closing(fx), capped(fx, max_provider_requests=3))
        assert len(fx.requests) == 3
    assert result.failure.cause == 'toolRoundLimit' and result.closed_at_round_limit is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_tool_request_on_the_closing_request_ends_at_the_cap(provider):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        for n in range(4):
            fx.queue_calls(calls(n))
        result = run(fx, closing(fx), capped(fx))
        assert len(fx.requests) == 4
    assert effects == [{}, {}]
    assert result.failure.code == 'budgetExceeded' and result.failure.cause == 'toolRoundLimit'
    assert result.closed_at_round_limit is True


@pytest.mark.parametrize('provider', PROVIDERS)
def test_bound_rules_check_the_closing_answer(provider):
    body = '- Quote shelf marks exactly. <!-- enforce: shelf_check(stage=final, on_violation=retry) -->\n'
    guard = Recorder('shelf_check', [Verdict(False), Verdict(True)])
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        for n in range(3):
            fx.queue_calls(calls(n))
        fx.queue_text('Shelf b2.')
        fx.queue_text('Shelf B2.')
        rt = closing(fx, guards=[guard.guard])
        result = run(fx, rt, capped(fx), agent=tagged(body, tools=fx.tools))
        assert len(fx.requests) == 5
        retried = payload(fx, 4)
    assert effects == [{}, {}]
    assert result.result.stdout == 'Shelf B2.' and result.closed_at_round_limit is True
    assert result.rules_retried == ('subagents/shelf-keeper.md:1:shelf_check',)
    assert retried['tool_choice'] == ('none' if provider == 'openai-compatible' else {'type': 'none'})


@pytest.mark.parametrize('value', [1, 'true', None])
def test_the_switch_is_a_boolean_constructor_argument_not_configuration(value):
    with ConversationFixture('openai-compatible') as fx:
        with pytest.raises(ValueError, match='close_at_round_limit'):
            ProsaicRuntime(fx.runtime.config, close_at_round_limit=value)
    assert 'close_at_round_limit' not in {field.name for field in fields(RuntimeConfig)}
    assert 'close_at_round_limit' not in {field.name for field in fields(RunPolicy)}


def test_the_switch_is_part_of_turn_identity_only_when_on():
    with ConversationFixture('openai-compatible') as fx:
        off = ProsaicRuntime(fx.runtime.config, close_at_round_limit=False).prepare_turn(
            fx.agent, message='Hi', policy=fx.policy)
        default = fx.runtime.prepare_turn(fx.agent, message='Hi', policy=fx.policy)
        on = closing(fx).prepare_turn(fx.agent, message='Hi', policy=fx.policy)
        assert off._encoded == default._encoded and b'closeAtRoundLimit' not in off._encoded
        assert json.loads(on._encoded)['closeAtRoundLimit'] is True
        with pytest.raises(TurnAdmissionError) as refused:
            fx.runtime.turn(on)
        assert refused.value.code == 'bindingMismatch'


def test_a_frozen_turn_keeps_the_switch_and_restores_only_under_it():
    with ConversationFixture('openai-compatible') as fx:
        rt = closing(fx)
        prepared = rt.prepare_turn(fx.agent, message='Current', input_data={'selected': 'x'},
                                   input_profile='pack-v1', policy=fx.policy)
        frozen = prepared.export_frozen_input()
        assert frozen.to_dict()['bindings']['closeAtRoundLimit'] is True
        assert rt.restore_turn(fx.agent, frozen_input=frozen, policy=fx.policy,
                               limits=TurnLimits())._encoded == prepared._encoded
        with pytest.raises(TurnAdmissionError):
            fx.runtime.restore_turn(fx.agent, frozen_input=frozen, policy=fx.policy, limits=TurnLimits())


def malformed(n):
    return [{'id': f'native-{n}', 'name': 'lookup', 'arguments': '{"shelf": "x"}'}]  # The schema admits no field.


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_malformed_call_past_the_cap_gets_the_closing_answer(provider):
    # The round past the cap never runs, so its arguments are not checked before the closing answer.
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(0))
        fx.queue_calls(malformed(1))
        fx.queue_text('Rice is on shelf B2.')
        result = run(fx, closing(fx), capped(fx, rounds=1))
        assert len(fx.requests) == 3
        last = payload(fx, 2)
    assert effects == [{}]
    assert result.failure is None and result.closed_at_round_limit is True
    assert result.result.stdout == 'Rice is on shelf B2.'
    assert last['tool_choice'] == ('none' if provider == 'openai-compatible' else {'type': 'none'})
    assert text_of([m for m in last['messages'] if m['role'] != 'system'][-1]) == CLOSING
    assert '"shelf": "x"' not in json.dumps(result.completed_turn.to_dict())


@pytest.mark.parametrize('provider', PROVIDERS)
@pytest.mark.parametrize('setup', ['option off', 'no room for a closing request'])
def test_a_malformed_call_past_the_cap_stays_invalid_when_no_closing_request_is_sent(provider, setup):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(0))
        fx.queue_calls(malformed(1))
        if setup == 'option off':
            result = run(fx, fx.runtime, capped(fx, rounds=1))
        else:
            result = run(fx, closing(fx), capped(fx, rounds=1, max_provider_requests=2))
        assert len(fx.requests) == 2
    assert effects == [{}]
    assert result.failure.code == 'invalidToolRequest' and result.closed_at_round_limit is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_the_closing_answer_comes_before_a_correction_of_a_call_that_cannot_run(provider):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(0))
        fx.queue_calls(malformed(1))
        fx.queue_text('Rice is on shelf B2.')
        result = run(fx, closing(fx, correct_malformed_tool_calls=True), capped(fx, rounds=1))
        assert len(fx.requests) == 3
        last = payload(fx, 2)
    assert effects == [{}]
    assert result.failure is None and result.closed_at_round_limit is True
    assert result.tool_request_corrections == ()
    assert text_of([m for m in last['messages'] if m['role'] != 'system'][-1]) == CLOSING


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_malformed_tool_request_on_the_closing_request_ends_at_the_cap(provider):
    with ConversationFixture(provider) as fx:
        effects = counted_tool(fx)
        fx.queue_calls(calls(0))
        fx.queue_calls(calls(1))
        fx.queue_calls(malformed(2))
        result = run(fx, closing(fx, correct_malformed_tool_calls=True), capped(fx, rounds=1))
        assert len(fx.requests) == 3
    assert effects == [{}]
    assert (result.failure.code, result.failure.cause) == ('budgetExceeded', 'toolRoundLimit')
    assert result.closed_at_round_limit is True and result.tool_request_corrections == ()


def two_rounds_then_answer(fx):
    counted_tool(fx)
    fx.queue_calls(calls(0))
    fx.queue_calls(calls(1))


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_closing_payload_refused_before_dispatch_is_not_reported(provider):
    with ConversationFixture(provider) as fx:
        two_rounds_then_answer(fx)
        fx.queue_text('Rice is on shelf B2.')
        run(fx, closing(fx), capped(fx, rounds=1))
        refused_size = len(fx.raw_requests[1]) + 40  # Admits the second request, not the closing one.
        assert len(fx.raw_requests[2]) > refused_size
    with ConversationFixture(provider) as fx:
        two_rounds_then_answer(fx)
        result = run(fx, closing(fx), capped(fx, rounds=1, max_input_bytes=refused_size))
        assert len(fx.requests) == 2
    assert result.failure.code == 'contextLimit'
    assert result.closed_at_round_limit is False


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_dispatched_closing_request_that_fails_is_still_reported(provider):
    # The flag says a closing request reached the provider, not that it produced the answer.
    with ConversationFixture(provider) as fx:
        two_rounds_then_answer(fx)
        fx.queue_http_failure(401)
        result = run(fx, closing(fx), capped(fx, rounds=1))
        assert len(fx.requests) == 3
    assert result.failure.provider_status == 401 and result.failure.code != 'budgetExceeded'
    assert result.closed_at_round_limit is True


@pytest.mark.parametrize('provider', PROVIDERS)
def test_a_retried_closing_request_is_reported_once_answered(provider):
    with ConversationFixture(provider) as fx:
        two_rounds_then_answer(fx)
        fx.queue_http_failure(503)
        fx.queue_text('Rice is on shelf B2.')
        result = run(fx, closing(fx, provider_retries=1), capped(fx, rounds=1))
        assert len(fx.requests) == 4
        assert payload(fx, 2) == payload(fx, 3)  # The same closing request, re-sent.
    assert result.failure is None and result.result.stdout == 'Rice is on shelf B2.'
    assert result.closed_at_round_limit is True and result.provider_retries_used == 1
