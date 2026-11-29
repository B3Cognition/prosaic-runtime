# Runtime 0.9.31

Runtime can constrain the single correction request for a malformed tool call
on a nonstreaming OpenAI-compatible endpoint. Enable
`correct_malformed_tool_calls` and choose `json_schema` or `omlx_grammar` with
`features.constrained_tool_correction`. The corrected call goes through the
usual argument, authorization and budget checks.

Runtime uses ordinary correction when a projected schema could reject valid
tool arguments. An optional tool can be skipped with a text answer, or with
a JSON object in `json_mode`. Correction diagnostics fit within the available
metadata budget after usage, accounting and request records.

See [configuration and supported cases](conversations.md#constrained-tool-request-correction)
and [PR #53](https://github.com/B3Cognition/prosaic-runtime/pull/53).
