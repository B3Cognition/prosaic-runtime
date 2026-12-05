"""Opt-in re-send of one failed provider request inside a conversation turn.

With ``ProsaicRuntime(..., provider_retries=n)`` (0 to 3, default 0) a turn re-sends the exact request
that failed, at most ``n`` times per turn, only when the failure is ``retryable`` (the provider normally
did not process it) and came before that request delivered any output. Tool results already in the turn
are kept and no tool runs again: the re-sent request carries the same bytes. Each attempt is an ordinary
provider request under ``max_provider_requests``, the token budget and the turn deadline.
"""
import random
import time

MAX_PROVIDER_RETRIES = 3
# Rejections the provider never bills. A re-sent one counts as zero reported tokens instead of unknown usage.
# 503 is retryable but not listed: a gateway can return it after its upstream started, and billed, the request.
UNBILLED_STATUSES = frozenset({429, 529})
BACKOFF_BASE_S = 0.5
BACKOFF_CAP_S = 8.0
# A re-send starts only if, after the wait, at least this much of the deadline remains for the attempt.
MIN_ATTEMPT_S = 1.0
_SLICE_S = 0.25  # Cancellation is checked between slices of the wait.

# Module seams so tests run without real waiting; Runtime reads them at each use.
sleep = time.sleep
clock = time.monotonic
jitter = random.random


def backoff_s(retry_index):
    """Jittered exponential backoff for the retry with this zero-based index: 50-100% of 0.5 s * 2^i, at most 8 s."""
    return min(BACKOFF_CAP_S, BACKOFF_BASE_S * 2 ** retry_index) * (0.5 + 0.5 * jitter())


class ProviderRetry:
    """Per-turn allowance; records the cause of each re-send that was dispatched (never bodies or headers).

    ``take`` decides on a re-send and leaves its cause ``pending``; the backend commits it when the re-sent request
    is dispatched and abandons it when anything (cancellation, the deadline, an allowance) stops it first.
    """

    def __init__(self, allowance):
        self.allowance = allowance
        self.causes = ()
        self.pending = None

    def commit(self):
        if self.pending is not None:
            self.causes += (self.pending,)
            self.pending = None

    def abandon(self):
        self.pending = None

    @property
    def used(self):
        return len(self.causes)

    def take(self, backend, result, deadline, *, before_output):
        """Wait and return True when ``result`` (a failed request) is re-sent; False ends the turn as before."""
        if self.used >= self.allowance:
            return False
        from .turn_capture import failure_code
        from .turn_failure import classify
        failure = classify(failure_code(result), result.metadata,
                           refused_before_send=getattr(backend, '_refused_before_send', False),
                           malformed_reply=getattr(backend, '_malformed_reply', False),
                           before_output=before_output)
        if not (failure.retryable and failure.before_output):
            return False
        wait = max(failure.retry_after_s or 0.0, backoff_s(self.used))
        if clock() + wait + MIN_ATTEMPT_S > min(deadline, backend.deadline):
            return False  # It would not fit: the turn ends with this failure and its retry_after_s.
        if not backend.provider_request_available():
            return False
        from .events import check_cancelled
        remaining = wait
        while remaining > 0:
            check_cancelled()
            step = min(remaining, _SLICE_S)
            sleep(step)
            remaining -= step
        check_cancelled()
        self.pending = failure.cause
        return True
