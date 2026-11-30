"""Opt-in closing answer at the tool-round cap (``ProsaicRuntime(..., close_at_round_limit=True)``).

When the model asks for a tool round beyond ``max_tool_rounds`` and the request budget has room, the turn
sends one more request with tools turned off that asks for an answer from the tool results already gathered.
The refused round never runs. As for the malformed-call correction, it is replaced on the wire by a fixed
assistant marker before a fixed user message, so roles keep strict alternation, and neither enters the
completed turn. Tools stay declared, so the history's tool calls remain valid; ``tool_choice`` is ``"none"``.
"""

# A bracketed host marker, fixed text: unlike a sentence, weak models rarely echo it into an answer.
PLACEHOLDER = '[host: tool round limit reached; the requested tools did not run]'
CLOSING = (
    'The host has ended the tool phase: the tool round limit was reached, so your last tool request did not '
    'run. Answer now using only the tool results already provided. Do not request any more tools.'
)


class RoundLimitClosing:
    """At most one closing request per turn; it never adds a provider request beyond the policy."""

    def __init__(self):
        self.sent = False  # Reported as TurnResult.closed_at_round_limit.

    def take(self, backend):
        """Return the messages to append, or None when the turn ends at the cap as without the option."""
        if self.sent or not backend.provider_request_available():
            return None
        self.sent = True
        return [{'role': 'assistant', 'content': PLACEHOLDER}, {'role': 'user', 'content': CLOSING}]


def apply(payload, features):
    """Turn tools off on a closing request (and on a rule retry of its answer)."""
    if not payload.get('tools'):
        return
    payload['tool_choice'] = 'none'
    from .openai_compatible import _feature_enabled, _omlx_tool_envelope
    if _omlx_tool_envelope(features):
        # The envelope grammar only admits a tool call; the answer keeps its ordinary output controls.
        payload.pop('structured_outputs', None)
        if _feature_enabled(features, 'json_mode', default=False):
            payload['response_format'] = {'type': 'json_object'}
