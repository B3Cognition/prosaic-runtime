"""Typed turn failures: what failed, whether trying later may help, and whether a re-send is safe.

``TurnResult.failure`` refines the closed ``failureCode`` with a ``cause`` and two separate answers:

- ``transient``: the same turn may succeed if tried again later (a rate limit, an overloaded or failing
  server, a dropped connection, a garbled reply, a timeout).
- ``retryable``: Runtime may re-send the failed provider request by itself. True only when the provider
  normally did not process it: HTTP 429, 503 or 529, or a connection refused or a host name that did not
  resolve, before any request byte was sent. A gateway or load balancer can return 503 after its upstream
  started the request, so a re-send may be billed twice; a re-send never re-runs a tool. A 500, 502 or 504, a
  reset after sending, a read timeout or a garbled reply may follow a request the provider completed, so they
  are transient but not retryable.

``retryable`` is about re-sending the one failed provider request, not about re-running a whole turn: tools
from earlier rounds of the turn may already have run. A host that retries a whole turn must check
``TurnEvidence.toolAttempts`` and whether its tools are idempotent first.

Neither field is persisted: ``TurnEvidence`` and its closed ``failureCode`` set are unchanged.
"""
from dataclasses import dataclass
import email.utils
import math
import re
import time

from .conversation import FAILURE_CODES

CAUSES = frozenset({
    'httpStatus', 'connectionRefused', 'connection', 'malformedReply', 'incompleteGeneration',
    'toolRoundLimit', 'toolCallLimit', 'timeout', 'cancelled', 'budget', 'rule', 'toolRequest',
    'tool', 'limit', 'other',
})
# The provider normally did not process the request (rate limited, unavailable, overloaded). A gateway 503
# may follow a request its upstream started; re-sending it re-sends one request and never re-runs a tool.
RETRYABLE_STATUSES = frozenset({429, 503, 529})
# Worth trying again later, but the provider may have processed the request: a timeout, an internal or
# gateway error, and the common edge-proxy origin errors (520 to 524). Other 5xx (501, 505 to 511, ...)
# are configuration errors that the same request would hit again, so they are not transient.
TRANSIENT_STATUSES = frozenset({408, 425, 429, 500, 502, 504, 520, 521, 522, 523, 524})
RETRY_AFTER_CEILING_S = 86_400.0

_CODE_CAUSES = {
    'timeout': 'timeout', 'cancelled': 'cancelled', 'ruleViolation': 'rule', 'citationViolation': 'rule',
    'contextLimit': 'limit', 'inputLimit': 'limit', 'outputLimit': 'limit',
    'toolEffectUncertain': 'tool', 'toolJournalFailure': 'tool', 'toolFailure': 'tool',
    'invalidToolResult': 'tool', 'evidenceUseDenied': 'tool',
}
_BUDGET_CAUSES = {'tool_round_limit': 'toolRoundLimit', 'tool_call_limit': 'toolCallLimit'}


@dataclass(frozen=True)
class TurnFailure:
    """Why a turn failed. ``code`` equals ``failureCode``; the other fields are not persisted."""
    code: str
    cause: str
    provider_status: int | None = None
    retry_after_s: float | None = None
    transient: bool = False
    retryable: bool = False
    before_output: bool = True

    def __post_init__(self):
        if self.code not in FAILURE_CODES or self.cause not in CAUSES:
            raise ValueError('invalid turn failure')
        if self.provider_status is not None and (type(self.provider_status) is not int
                                                 or not 100 <= self.provider_status <= 599):
            raise ValueError('invalid provider status')
        if self.retry_after_s is not None and (type(self.retry_after_s) is not float
                                               or not 0 <= self.retry_after_s <= RETRY_AFTER_CEILING_S):
            raise ValueError('invalid retry delay')
        if any(type(getattr(self, name)) is not bool for name in ('transient', 'retryable', 'before_output')):
            raise ValueError('invalid turn failure flag')
        if self.retryable and not self.transient:
            raise ValueError('a retryable failure is transient')


def parse_retry_after(value, *, now=None):
    """Seconds from a Retry-After value (delta-seconds or HTTP-date), clamped to 0..one day; else None."""
    if type(value) is not str:
        return None
    text = value.strip()
    if re.fullmatch(r'[0-9]+', text):
        # delay-seconds has no upper bound (RFC 9110): a longer value is a very long wait, not an absent
        # one, so it takes the ceiling. The length check keeps int() off arbitrarily long digit strings.
        digits = text.lstrip('0') or '0'
        seconds = RETRY_AFTER_CEILING_S if len(digits) > 10 else float(int(digits))
    else:
        try:
            moment = email.utils.parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError, OverflowError):
            return None
        if moment is None:
            return None
        if moment.tzinfo is None:  # '-0000': RFC 5322 for an unknown zone; HTTP-dates are GMT.
            import datetime
            moment = moment.replace(tzinfo=datetime.timezone.utc)
        seconds = moment.timestamp() - (time.time() if now is None else now)
    if not math.isfinite(seconds):
        return None
    return min(max(0.0, float(seconds)), RETRY_AFTER_CEILING_S)


def classify(code, metadata, *, refused_before_send=False, malformed_reply=False, before_output=True, now=None):
    """Return the TurnFailure for a failed turn's code and its unfiltered result metadata."""
    reason = metadata.get('failure_reason') or metadata.get('provider_error_code')
    provider_code = metadata.get('provider_error_code')
    status = metadata.get('http_status')
    status = status if provider_code == 'http_error' and type(status) is int and 100 <= status <= 599 else None
    headers = metadata.get('raw_response_headers')
    retry_after = parse_retry_after(headers.get('retry-after'), now=now) if type(headers) is dict else None
    transient = retryable = False
    if code == 'providerFailure':
        if status is not None:
            cause = 'httpStatus'
            retryable = status in RETRYABLE_STATUSES
            transient = retryable or status in TRANSIENT_STATUSES
        elif provider_code == 'url_error' and refused_before_send:
            cause, transient, retryable = 'connectionRefused', True, True
        elif provider_code in {'url_error', 'os_error'}:
            cause, transient = 'connection', True
        else:
            cause = 'other'
    elif code == 'budgetExceeded':
        cause = _BUDGET_CAUSES.get(reason, 'budget')
    elif code == 'invalidToolRequest':
        if malformed_reply or provider_code in {'malformed_response', 'malformed_sse'}:
            cause, transient = 'malformedReply', True
        else:
            cause = 'toolRequest'
    elif code == 'incompleteGeneration':
        if metadata.get('stream_terminal_observed') is False:
            cause, transient = 'connection', True  # The stream ended before its terminal event.
        else:
            cause = 'incompleteGeneration'  # The same output budget would truncate again.
    else:
        cause = _CODE_CAUSES.get(code, 'other')
        transient = cause == 'timeout'
    return TurnFailure(code, cause, status, retry_after, transient, retryable, before_output)
