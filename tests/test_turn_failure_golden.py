"""With every recovery option off, failing turns keep the request and result bytes of main 27dc764.

The pins were captured by ``PYTHONPATH=tests python -m support.turn_failure_golden`` on main 27dc764, before
any source change. The round cap's failure code is the one deliberate difference (``providerFailure`` became
``budgetExceeded``); it is normalised back before comparing, so every other byte must match.
"""

import pytest

from prosaic_runtime import ProsaicRuntime
from support.turn_failure_golden import observe
from support.untagged_golden import capture, load


PINS = {'anthropic/http_429': {'completed': False,
                        'evidence': '6a1a19f3ba4e32ee549f182622b991e79439862a4939b2bf4fbb32e4dba8ce82',
                        'requests': ['0007ee402ba54ae3d4a2eab663051ad8830fe628537eded0fb0bc6a088a294cb'],
                        'result': '3da0b5fa55a50932a322af7900be93fc9dae82cb13e766677a7af018438d2534'},
 'anthropic/round_cap': {'completed': False,
                         'evidence': 'c5ab0a600db0c52f0fe89af589674fed47332695b793e2f629cf8c9a3412a6de',
                         'requests': ['799fa58a3c9f6e78b1fbd6001681434b62ad29d16c77662703e7719a725d0f8e',
                                      '558d2df9cd1c57267b3a5f06a956325624047275544c2403d38ef70ac39294c3',
                                      'fd9e75580e56fed3a07e5e17b4a75f45f518ea664787156b007c6aefc44b74a5'],
                         'result': 'f3a779961e4f37aa2d361a6018b113e8d25050d6d5b6b359123e7b5928d20a88'},
 'anthropic/tool_then_503': {'completed': False,
                             'evidence': 'e9cd2924f206c74e658876363bb58e4a4f5b95a9c868f07b5f77a59e72c9d3aa',
                             'requests': ['799fa58a3c9f6e78b1fbd6001681434b62ad29d16c77662703e7719a725d0f8e',
                                          '558d2df9cd1c57267b3a5f06a956325624047275544c2403d38ef70ac39294c3'],
                             'result': 'ce2abfd10593df3a7bfe330c3ac965dfeaf0a5e030d4202cd29c2d9515066acd'},
 'openai-compatible/http_429': {'completed': False,
                                'evidence': '6a1a19f3ba4e32ee549f182622b991e79439862a4939b2bf4fbb32e4dba8ce82',
                                'requests': ['b90c846a0eef8ff28dd83537a5d47e5c7f91b83daf7829ffd6d1245ab1029c1d'],
                                'result': '6416b697553e3efd10004d7b470ae89e83733dc38062c04ef7aa78b52942be78'},
 'openai-compatible/round_cap': {'completed': False,
                                 'evidence': 'c5ab0a600db0c52f0fe89af589674fed47332695b793e2f629cf8c9a3412a6de',
                                 'requests': ['144791cf525843b758ca000b8b695f72a1cf53b0167af81f4259adece5dd8c8b',
                                              'b90199ad0ab66aa2c948e522c8d5e5fd272a75e8347e204976f8995a03948751',
                                              '82437b9d0cfb24c9dfbc96675dbf386f534a03959839415b44f3f9b91df8f9a8'],
                                 'result': 'd7d6a546d23e751027c83c77338c56aa23922f2f0caf8b67e847be49518fff04'},
 'openai-compatible/tool_then_503': {'completed': False,
                                     'evidence': 'e9cd2924f206c74e658876363bb58e4a4f5b95a9c868f07b5f77a59e72c9d3aa',
                                     'requests': ['144791cf525843b758ca000b8b695f72a1cf53b0167af81f4259adece5dd8c8b',
                                                  'b90199ad0ab66aa2c948e522c8d5e5fd272a75e8347e204976f8995a03948751'],
                                     'result': '19f5ebccfdd13506c64cf0919b37907d89d5e506ff8d71eb2c5493419a716ac3'}}



def all_off(fx):
    return ProsaicRuntime(fx.runtime.config, custom_tools=fx.tools, provider_retries=0, close_at_round_limit=False)


CONFIGURATIONS = {'default': lambda fx: fx.runtime, 'explicit-off': all_off}


@pytest.mark.parametrize('configuration', sorted(CONFIGURATIONS))
def test_failing_turns_keep_main_bytes_with_options_off(configuration):
    assert observe(CONFIGURATIONS[configuration], normalise_round_cap=True) == PINS


def test_untagged_golden_is_unchanged_with_options_off():
    golden = load()
    observed = capture(all_off)
    for name in golden:
        assert observed[name]['requests'] == golden[name]['requests'], f'{name}: request bytes changed'
        packet = observed[name]
        result = packet['result'] if 'result' in packet else packet['turn']['result']
        result['metadata'].pop('reasoning_effort_v1')  # Checked by test_rule_admission_golden.
        assert packet == golden[name], f'{name}: observable result changed'
