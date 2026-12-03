"""Digests of failing turns with every recovery option off, pinned against the pre-feature main branch.

The pins in test_turn_failure_golden.py were captured at main 27dc764 before any source change. Run
``PYTHONPATH=tests python -m support.turn_failure_golden`` to print them. Agents, tools and values are synthetic.
"""

from dataclasses import asdict, replace
import json

from prosaic_runtime import InvocationScope
from support.constrained_golden import digest
from support.conversation_server import ConversationFixture

PROVIDERS = ('openai-compatible', 'anthropic')


def _tool(fx):
    fx.add_tool('lookup', lambda args: {'shelf': 'B2'})


def _calls(n):
    return [{'id': f'native-{n}', 'name': 'lookup', 'arguments': '{}'}]


def scenario_http_429(fx):
    fx.queue_http_failure(429, {'Retry-After': '30'})
    return fx.policy


def scenario_tool_then_503(fx):
    _tool(fx)
    fx.queue_calls(_calls(1))
    fx.queue_http_failure(503, {'Retry-After': '1'})
    return fx.policy


def scenario_round_cap(fx):
    _tool(fx)
    for n in range(3):
        fx.queue_calls(_calls(n))
    return replace(fx.policy, max_tool_rounds=2)


SCENARIOS = {name.removeprefix('scenario_'): fn for name, fn in dict(globals()).items() if name.startswith('scenario_')}


def observe(runtime_factory=lambda fx: fx.runtime, normalise_round_cap=False):
    """Run every scenario on both providers; return digests of request bytes and the turn result."""
    record = {}
    for provider in PROVIDERS:
        for name, scenario in SCENARIOS.items():
            with ConversationFixture(provider) as fx:
                policy = scenario(fx)
                turn = runtime_factory(fx).turn(fx.agent, message='Where is the rice?', policy=policy,
                                                operation_context=InvocationScope(f'golden-{name}'))
                assert not fx.responses, f'{provider}/{name} left queued responses'
                ids = {}
                result = asdict(turn.result)
                evidence = turn.evidence.to_dict()
                if normalise_round_cap and name == 'round_cap':
                    # The round cap deliberately reads as budgetExceeded since this change; main said providerFailure.
                    assert (result['stderr'], evidence['failureCode']) == ('budgetExceeded', 'budgetExceeded')
                    assert result['metadata']['failure_reason'] == 'budgetExceeded'
                    result['stderr'] = evidence['failureCode'] = result['metadata']['failure_reason'] = 'providerFailure'
                record[f'{provider}/{name}'] = {
                    'requests': [digest(raw, ids) for raw in fx.raw_requests],
                    'result': digest(result, ids),
                    'evidence': digest(evidence, ids),
                    'completed': turn.completed_turn is not None,
                }
    return record


if __name__ == '__main__':
    print(json.dumps(observe(), indent=1, sort_keys=True))
