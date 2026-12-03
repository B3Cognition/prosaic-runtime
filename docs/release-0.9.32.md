# Runtime 0.9.32

The wheel includes the [conversation guide](conversations.md), release notes,
and [runnable examples](../examples/README.md). Run
`python -m pip show --files b3-prosaic-runtime` to locate them. The source
distribution includes the test sources and fixtures.

Failed OpenAI-compatible and Anthropic conversation turns expose a typed
`TurnResult.failure`. With default settings, a turn that hits
`max_tool_rounds` now reports `budgetExceeded` with cause `toolRoundLimit`.
Update turn-level handlers that used `providerFailure` to identify this cap.

Hosts can opt into bounded provider-request retries before output and a
tool-free closing answer at the tool-round cap. See
[retry and round-limit behavior](conversations.md#what-to-retry-and-who-retries-it)
for the conditions and receipt fields.

Native cleanup tolerates a brief Darwin signal denial when an agent process is
already exiting. The PostgreSQL recorder remains separately versioned at 0.3.0.
