"""The answer branch: under a constrained correction an optional tool keeps the offer to answer without it."""

import json

import pytest

from prosaic_runtime import constrained_correction as cc
from support.constrained_fixtures import VALID, WIRES, Tools, calls, constraint, runtime, scripted, text
from support.conversation_server import ConversationFixture
from test_constrained_correction import TOOLS, plan, turn as provider_turn

MESSAGE = 'Report the synthetic gauge reading.'
KEY = 'tool_request_correction_constraint'
BAD_FIND = ('find_station', '{"query":"North Pier"}')


def policy(fx, requests=3):
    from dataclasses import replace

    return replace(fx.policy, max_provider_requests=requests, max_tool_calls=1)


def failure(turn):
    return turn.evidence.to_dict()['failureCode']


def test_a_required_first_tool_gets_no_answer_branch_for_either_issue():
    for issue, tool in (('argumentsSchema', 'read_gauge'), ('toolNotGranted', None)):
        result = plan(issue, tool, required_tool='read_gauge')
        assert 'anyOf' not in result.schema and result.record['answerBranch'] is False


def test_an_answer_reply_becomes_the_text_answer_with_no_call():
    candidate = provider_turn(json.dumps({'answer': 'No gauge fits; the level is unknown.'}))
    assert cc.accept(candidate, plan(), [])
    assert candidate.text == 'No gauge fits; the level is unknown.'
    assert candidate.tool_calls == [] and candidate.finish_reason == 'stop'


def test_an_answer_reply_is_refused_when_the_tool_is_required():
    candidate = provider_turn(json.dumps({'answer': 'Skipping the read.'}))
    assert not cc.accept(candidate, plan(required_tool='find_station'), [])
    assert candidate.tool_calls == [] and candidate.text == json.dumps({'answer': 'Skipping the read.'})


@pytest.mark.parametrize('content', ['{"answer": 7}', '{"answer": "x", "tool": "find_station"}', '{}'])
def test_a_malformed_answer_is_refused(content):
    assert not cc.accept(provider_turn(content), plan(), [])


def test_a_schema_valid_resend_may_name_another_granted_tool():
    # Intended: for toolNotGranted the constraint admits any granted tool; authorisation decides whether it runs.
    candidate = provider_turn(json.dumps({'tool': 'read_gauge', 'arguments': VALID['read_gauge']}))
    assert cc.accept(candidate, plan('toolNotGranted', None), [])
    assert candidate.tool_calls[0]['function']['name'] == 'read_gauge'


def test_a_tool_without_parameters_falls_back_instead_of_raising():
    tools = [{'type': 'function', 'function': {'name': 'probe', 'description': 'd'}}]
    assert plan(tool='probe', tools=tools).record['fallback'] == 'unsupported'
    assert plan('toolNotGranted', None, tools=[*TOOLS, *tools]).record['scope'] == 'name'


# On the wire.


@pytest.mark.parametrize('wire', WIRES)
def test_an_optional_tool_answered_in_text_under_a_constrained_correction_succeeds_without_a_read(wire):
    with ConversationFixture('openai-compatible') as fx:
        tools = Tools(fx)
        fx.responses.extend(
            [calls(('first', *BAD_FIND)), text('{"answer": "I cannot find that station."}'), text('unused')]
        )
        turn = runtime(fx, wire).turn(fx.agent, message=MESSAGE, policy=policy(fx))
        assert len(fx.requests) == 2
        branches = constraint(fx.requests[1])['anyOf']
    assert turn.result.exit_code == 0 and turn.result.stdout == 'I cannot find that station.'
    assert tools.reads == [] and tools.authorized == []
    assert branches[-1]['properties'] == {'answer': {'type': 'string'}}
    assert turn.result.metadata[KEY]['answerBranch'] is True
    # Only the answer text enters history, never the JSON envelope around it.
    completed = turn.completed_turn.to_dict()
    texts = [
        block['text']
        for message in completed['messages']
        if message['role'] == 'assistant'
        for block in message['content']
        if block['type'] == 'text'
    ]
    assert texts == ['I cannot find that station.']
    assert '{"answer' not in json.dumps(completed, ensure_ascii=False).replace('\\"', '"')


@pytest.mark.parametrize('wire', WIRES)
def test_an_optional_answer_preserves_json_mode(wire):
    answer = {'station': None, 'status': 'unknown', 'note': 'Žádná data'}

    def correction(request):
        answer_type = constraint(request)['anyOf'][-1]['properties']['answer']['type']
        return text(json.dumps({'answer': answer if answer_type == 'object' else 'No data.'}))

    with ConversationFixture('openai-compatible') as fx:
        tools = Tools(fx)
        fx.responses.extend([calls(('first', *BAD_FIND)), correction])
        turn = runtime(fx, wire, json_mode=True).turn(fx.agent, message=MESSAGE, policy=policy(fx))
        assert len(fx.requests) == 2
    assert turn.result.exit_code == 0
    assert json.loads(turn.result.stdout) == answer
    assert tools.reads == tools.authorized == []


@pytest.mark.parametrize('answer', ['No data.', ['No data.']])
def test_json_mode_refuses_non_object_answers(answer):
    candidate = provider_turn(json.dumps({'answer': answer}))
    assert not cc.accept(candidate, plan(json_mode=True), [])


@pytest.mark.parametrize('wire', WIRES)
def test_json_mode_preserves_the_provider_object_text(wire):
    answer = r'{"reading": 0.078901234567890123456789, "value":"\ud800"}'
    with ConversationFixture('openai-compatible') as fx:
        Tools(fx)
        fx.responses.extend([calls(('first', *BAD_FIND)), text('{ "answer" : ' + answer + ' }')])
        turn = runtime(fx, wire, json_mode=True).turn(fx.agent, message=MESSAGE, policy=policy(fx))
    assert turn.result.exit_code == 0
    assert turn.result.stdout == answer


@pytest.mark.parametrize('wire', WIRES)
def test_a_required_first_tool_answered_in_text_fails_as_an_unhonoured_choice(wire):
    from dataclasses import replace

    with ConversationFixture('openai-compatible') as fx:
        tools = Tools(fx)
        fx.responses.extend([calls(('first', *BAD_FIND)), text('{"answer": "Skipping it."}'), text('unused')])
        turn = runtime(fx, wire).turn(
            fx.agent, message=MESSAGE, policy=replace(policy(fx), initial_tool='find_station')
        )
        assert 'anyOf' not in constraint(fx.requests[1])
    assert failure(turn) == 'providerFailure' and tools.reads == []
    assert turn.result.metadata[KEY]['answerBranch'] is False


@pytest.mark.parametrize('wire', WIRES)
def test_an_authorised_read_of_another_granted_tool_runs_as_the_constraint_allows(wire):
    with ConversationFixture('openai-compatible') as fx:
        tools = Tools(fx)
        scripted(
            fx,
            ('read_gauges', '{}'),
            {'tool': 'find_station', 'arguments': VALID['find_station']},
            answer='Station ST-104.',
        )
        turn = runtime(fx, wire).turn(fx.agent, message=MESSAGE, policy=policy(fx))
    assert turn.result.exit_code == 0 and tools.reads == [('find_station', VALID['find_station'])]


@pytest.mark.parametrize('status', [400, 422, 500])
@pytest.mark.parametrize('wire', WIRES)
def test_a_server_that_rejects_the_schema_fails_the_turn_after_two_requests_with_no_read(wire, status):
    with ConversationFixture('openai-compatible') as fx:
        tools = Tools(fx)
        fx.responses.append(calls(('first', *BAD_FIND)))
        fx.queue_http_failure(status)
        fx.queue_text('unused')
        turn = runtime(fx, wire).turn(fx.agent, message=MESSAGE, policy=policy(fx))
        assert len(fx.requests) == 2
    assert failure(turn) == 'providerFailure' and tools.reads == []
    assert turn.evidence.to_dict()['providerAttempts'] == 2
    assert turn.result.metadata[KEY]['wire'] == wire


# An empty answer ends exactly like an ordinary empty text reply with the setting off.


def empty_answer_turn(wire, *, guard=None, agent_body=None):
    """The correction reply is an empty answer: {"answer": ""} when constrained, empty text when off."""
    from support.rules_support import tagged

    with ConversationFixture('openai-compatible') as fx:
        tools = Tools(fx)
        fx.responses.extend([calls(('first', *BAD_FIND)), text('{"answer": ""}' if wire else ''), text('unused')])
        agent = fx.agent if agent_body is None else tagged(agent_body, tools=fx.tools)
        guards = () if guard is None else [guard.guard]
        turn = runtime(fx, wire, guards=guards).turn(agent, message=MESSAGE, policy=policy(fx))
        requests = len(fx.requests)
    return turn, tools, requests


def ending(turn):
    return turn.result.exit_code, turn.result.stdout, failure(turn)


@pytest.mark.parametrize('wire', WIRES)
def test_an_empty_answer_ends_exactly_like_an_ordinary_empty_text_reply(wire):
    constrained, constrained_tools, constrained_requests = empty_answer_turn(wire)
    ordinary, ordinary_tools, ordinary_requests = empty_answer_turn(None)
    assert ending(constrained) == ending(ordinary)
    assert constrained_requests == ordinary_requests == 2
    assert constrained_tools.reads == ordinary_tools.reads == []
    assert constrained_tools.authorized == ordinary_tools.authorized == []
    assert constrained.result.metadata[KEY]['answerBranch'] is True and KEY not in ordinary.result.metadata


@pytest.mark.parametrize('wire', WIRES)
def test_a_final_answer_guard_sees_both_empty_answers_the_same_way(wire):
    from prosaic_runtime import Verdict
    from support.rules_support import recorder

    rule = '- Never answer empty. <!-- enforce: answer_check(stage=final, on_violation=fail) -->\n'
    seen = {}
    for arm in (wire, None):
        guard = recorder('answer_check', Verdict(True))
        turn, tools, _ = empty_answer_turn(arm, guard=guard, agent_body=rule)
        seen[arm] = (ending(turn), [(stage, context.draft) for stage, context in guard.calls], tools.reads)
    assert seen[wire] == seen[None]
    assert seen[wire][1] == [('final', '')]  # The guard ran, on the same empty draft, in both arms.
