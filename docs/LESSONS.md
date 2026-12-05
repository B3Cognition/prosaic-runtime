# Lessons

## Provider retries never ran under a token cap (issue #59)

- What: with `provider_retries` and `max_reported_tokens` both set, an HTTP 429 ended the turn as `budgetExceeded`
  after one request, so no re-send happened. Harness workflows always set a token cap, so the feature never reached
  them.
- Root cause: every failed attempt under a budget was recorded with unknown usage, and unknown usage fails closed
  under a token cap. That check ran before the retry decision.
- First fix and review: counting every retryable rejection as zero changed default turns. With retries off, a 503
  under a shared `ExecutionBudget` no longer stopped the next turn. A gateway 503 that may have been billed escaped
  the cap. The same traffic also gave different evidence with and without a cap.
- Prevention:
  - Change usage accounting only where the new path needs it: here, an attempt that is actually re-sent.
  - Count a known zero only for failures that are never billed (429, 529, refused before sending).
  - Make the rule independent of whether a cap is set.
  - Test the retries-off path, the shared `ExecutionBudget` and the uncapped evidence, not just the new path under
    one kind of cap.
- Second review: the zero was recorded when the attempt failed, before Runtime decided whether to re-send. A 429
  whose re-send never ran (request allowance spent, `Retry-After` beyond the deadline, cancellation) still counted
  as zero with complete usage, so the next turn proceeded under the same shared budget. The adapters also dropped
  usage reported on an error response, so a 300-token rejection under a 100-token cap counted as zero. Fix: hold
  the rejection's usage until the re-send is dispatched, count the retry cause only then, and count any usage the
  error response reports. Prevention: tie accounting that assumes a follow-up action to that action actually
  starting, and never replace reported evidence with an assumed value.
- The same review noted that an acceptance criterion of #59 was still open: under a cap with retries off, a 429
  ended as `budgetExceeded` rather than `providerFailure` / `httpStatus`. The unknown-usage check replaced the
  failure code even though the provider's rejection had already ended the request. Fix: for a conversation turn,
  keep the HTTP failure and let the recorded unknown usage stop what follows. Prevention: check every acceptance
  criterion of the issue against the final change, and track any that are deferred explicitly.

## TOON tool results skipped evidence delivery checks (PR #42 review)

- What: with `tool_result_format: toon`, sent tool results were missing from evidence delivery tickets. Use was
  not authorized again before dispatch, delivery receipts were empty and valid required citations failed.
- Root cause: the request encoder turned tool results into TOON before `EvidenceRegistryV1.prepare_delivery`
  scanned the final request, and the scanner only recognised JSON strings.
- Prevention: anything that changes how data is written in the provider request must be checked against every
  reader of the final request bytes (evidence delivery, citations, size limits, conformance). New request formats
  need a deny-after-staging test, a receipt test and a citation test on both providers, with JSON as the control.

## Evidence scanner rejected TOON-looking user text (PR #42 follow-up review)

- What: with the TOON library installed and evidence bindings on, a user message that decoded as deeply nested
  TOON made the turn fail with `observationFailure` before any provider request, even on the default JSON profile.
- Root cause: `prepare_delivery` tried to decode every request string as TOON, not just tool results, and the
  decoded value went to `digest`, whose bounded encoder raises `ValueError` past 64 levels of nesting.
- Prevention: only interpret text in the places a format is written (tool messages and `tool_result` blocks).
  Treat a value past the digest bounds as a non-match, since every staged projection fits them. Readers of the
  final request must never fail the request over content they don't own.

## Closing answer at the round cap missed malformed calls and over-reported (PR #57 review)

- What: with `close_at_round_limit=True`, an extra tool call with invalid arguments ended the turn as
  `invalidToolRequest` instead of getting the closing answer. And when the input limit refused the closing
  request before it was sent, `closed_at_round_limit` was still `True`.
- Root cause: argument validation ran before the round-cap check, although the round over the cap never runs.
  The flag was set when the closing messages were queued, not when a request was dispatched.
- Prevention: decide whether a call can run before checking it, so a call that never runs can't pick the
  outcome. Report that a request was sent from the dispatch point (where attempts are counted), never from the
  step that plans it. Test each such flag with a request refused between planning and dispatch.

## Any list length supported any small count with numbers=all (PR #56 review)

- What: with `value_in_tool_output(numbers="all")`, a whole number in the answer passed whenever some list at any
  depth had that many items. `3 orders were placed` passed against two orders because one order had three tags,
  and `0 errors` passed from any empty list.
- Root cause: list lengths were pooled with the result's numbers, with no link to what the list held or to what
  the answer was counting.
- Prevention: a derived source (a length, a size, a computed figure) must be tied to the claim it supports. A list
  length now supports a number only when the word right after the number names the list's key (or any word for a
  tool result that is itself a list). Test new evidence sources with a decoy of the same value in an unrelated place.

## Three hidden figures with numbers=all (PR #56 maintainer review)

- What: with `value_in_tool_output(numbers="all")`, three invented figures passed.
  - A tool result `"0.81%"` supported `81%`, and `"81%"` supported `81 orders`.
  - With only `{"price": 1.20}`, the draft `1.20 EUR` with `9 items` on the next line passed.
  - A fenced code block closed by a longer fence (three backticks to open, four to close) hid every figure after it.
    So did a line starting with three backticks whose info string held a backtick (```` ```x``` ````).
- Root cause:
  - Percentage strings went into the same pool as plain numbers, so the unit was lost.
  - The mask covered every marker candidate the scanners found, including the `EUR` + `9` candidate the marked
    path had already dropped, so `9` was checked by neither path.
  - The fence pattern closed only on a fence of exactly the opener's length. Otherwise it ran to the end.
- Prevention:
  - Keep a source's unit with its value: a percentage string supports only a percentage.
  - When one path skips spans because another path checks them, skip exactly the spans that the other path
    actually checked. Don't skip everything its scanners matched.
  - Exemptions that follow a syntax (Markdown fences) follow its spec, with a regression test for each closing
    rule. Test every exemption with an unsupported figure after it.
