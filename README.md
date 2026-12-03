# Prosaic Runtime

Runtime **0.9.32** bundles documentation and examples and adds
[typed conversation turn failures and opt-in recovery controls](docs/release-0.9.32.md).

Runtime **0.9.31** adds [opt-in constrained correction for malformed tool calls](docs/release-0.9.31.md).

Runtime **0.9.29** adds [opt-in TOON tool-result encoding](docs/release-0.9.29.md).

Runtime **0.9.28** [repairs guarded tool recovery](docs/release-0.9.28.md).

Runtime **0.9.27** [requires CLI sandboxing by default](docs/release-0.9.27.md).
Runtime **0.9.26** adds [constrained Nemotron lookup correction](docs/release-0.9.26.md).

Runtime 0.9.23 added [bounded sub-agents](docs/release-0.9.23.md) for role-aware API turns.

Runtime **0.9.22** adds an [optional MCP client](docs/release-0.9.22.md) for host-approved read tools over Streamable HTTP.

Runtime **0.9.21** adds [opt-in parallel read tools](docs/parallel-tools.md) for API runs and turns. See [release notes](docs/release-0.9.21.md).

Runtime **0.9.20** adds opt-in safe tool events and checked citations. See [release notes](docs/release-0.9.20.md) and [the contract](docs/tool-events-citations.md).

Runtime **0.9.19** supplies [profiled context inputs](docs/context-packs.md) for
Harness context packs: separate model and private validation views, bounded
evidence fitting, and frozen turn restoration. Harness **0.9.13** owns named
agent defaults and workflow-node overrides. Pack-free callers preserve existing
payloads and identities. See [0.9.19 release notes](docs/release-0.9.19.md) and
[compatible SDK versions](docs/releases.md).

Runtime **0.9.18** reports the reasoning-effort controls and format actually sent in `Result.metadata['reasoning_effort_v1']`, including defaults, omission, retries and native CLI attempts. Requested/default annotations remain separate; sent does not prove provider compliance. Input identities are unchanged. See the [contract](docs/sent-reasoning-effort.md) and [release notes](docs/release-0.9.18.md).

Runtime **0.9.17** adds bounded trusted-host `ExecutionContext(request_metadata={'run': 'benchmark-42', 'variant': 'baseline'})` labels. Recorder `prepare(intent)` sees the frozen labels before dispatch; they never enter provider prompts, bodies or headers. Empty labels preserve legacy accounting bytes. Existing Harness 0.9.12 retains saved labels across resume, and recorder 0.3.0 uses its existing schema. See [the context and migration contract](docs/accounting.md#request-metadata-v1) and [0.9.17 release notes](docs/release-0.9.17.md).

[Lab0.9.11](https://github.com/B3Cognition/prosaic-integration-lab/releases/tag/v0.9.11)
qualifies the complete Core0.5.0/Runtime0.9.18/Harness0.9.12 train and supplies a
[copyable sent-effort host](https://github.com/B3Cognition/prosaic-integration-lab/blob/v0.9.11/docs/sent-reasoning-effort.md).
Its release page carries publication and public-consumer evidence; earlier
manifests remain unchanged and partial mixtures are not qualified.

Runtime **0.9.16** adds host-supplied per-invocation HTTP headers for OpenAI-compatible
calls, including `x-tokenproxy-no-cache: 1`, without changing prompt/artifact identity.
See [headers and compatibility](docs/release-0.9.16.md) and the
[Cerebro follow-up requests](docs/cerebro-requests.md).

Runtime 0.9.15 fixed suffix fees (`1.20 EUR`, `1.20 euros`, `120 cents`)
and advanced the value guard to `value-in-tool-output-v2`. Explicitly readmit
affected bindings when upgrading from 0.9.14. Headers in 0.9.16 introduce no
further guard-version or identity change. [Rule admission](docs/rules-admission.md)
applies to conversation turns. Harness 0.9.12 now uses those public turn hooks
for workflow-step enforcement tags with declared fresh accepted earlier outputs.
See the [Harness contract](https://github.com/B3Cognition/prosaic-harness/blob/v0.9.12/docs/workflow-rules.md)
and [Lab V2 blueprint](https://github.com/B3Cognition/prosaic-integration-lab/blob/v0.9.9/docs/workflow-enforcement.md).
This bridge requires no new Runtime version or changed Runtime release bytes.


Runtime supports Prosaic **0.5.0**, including its native output contracts.
Providers consume canonical inspection, so Claude Code, Codex and
OpenAI-compatible execution retain their existing behavior. Core output layouts
do not change provider selection or runtime permissions.

Runtime **0.9.12** adds canonical `effort: none` and native Gemma thinking
controls alongside [live Qwen/Gemma verification](docs/live-reasoning-2026-11-02.md).
Use the [local thinking examples](examples/LOCAL_REASONING.md) for the same
Markdown field across tiered and binary models.

The Integration Lab provides [reasoning-effort blueprints and control tests](https://github.com/B3Cognition/prosaic-integration-lab/blob/main/docs/reasoning-effort.md)
for installed SDKs, with separate credential-free fixtures and bounded live runs.

[Host-owned terminal completion](docs/terminal-completion.md) lets explicitly
authorized native tools return a verified inline artifact without a final model
acknowledgement call. Harness applies durable receipt and result validation.

Runtime **0.9.10** maps Markdown `effort` to native OpenAI-compatible, Claude
Code and Codex controls, with automatic model capabilities. See the
[DeepSeek V4, Qwen 3.8 and Nemotron examples](examples/REASONING.md).

Runtime **0.9.8** adds the opt-in [unified pool extension](docs/unified-pools.md), selecting Claude Code,
Codex CLI and local/API profiles with independent native/API permissions, explicit
deadlines and attempt/request/tool budgets. Switching is allowed only before
work starts; partial text or tool work requires recovery. Start with the
[complete CLI example](examples/README.md#unified-claude-codex-and-local-pool-runtime-098).

The opt-in [native execution extension](docs/native-execution.md) runs canonical
agents through Claude Code or Codex CLI using named profiles and shared
capacity-aware pools. Native permissions and sessions remain vendor-owned;
existing direct API execution and Harness contracts stay unchanged.

Runtime is distributed as `b3-prosaic-runtime` and requires
`b3-prosaic>=0.5.0,<0.6` from the package index. Python imports (`prosaic_runtime`)
and the `prosaic-runtime` CLI remain unchanged. The separately installed recorder
is `b3-prosaic-runtime-postgres` **0.3.0**, selecting Runtime 0.9.x.
Install the release with `python -m pip install 'b3-prosaic-runtime==0.9.22'`.

### Opt-in final-answer phase

Runtime includes an operator-controlled endpoint feature for bounded lookup
workflows:

```yaml
features:
  finalize_after_tool_rounds: 1
```

After that many tool rounds, the next OpenAI-compatible or native Anthropic
request contains no tool declarations and receives trusted final-answer
guidance. A provider that still requests a tool fails with
`tool_finalization_not_honored` before another handler runs. Existing provider,
tool, token and time budgets still apply; allow capacity for the final request.
Cancellation or exhausted budgets can stop before that request. Missing usage
remains unknown. This setting does not assert that the evidence is sufficient
or that the final answer is correct.

The value must be an integer from one through the invocation's effective
`max_tool_rounds`. Omit it to retain existing multi-round and no-progress
behavior. Agent prose and model output cannot set this host configuration.
This feature is included in the published Runtime 0.9.12 package.

For an oMLX endpoint serving Qwen JSON tool envelopes, the host can also set
`omlx_tool_call_envelope: true`. This requires an explicit
`finalize_after_tool_rounds` and requests oMLX's `structured_outputs.regex`
constraint while tools are offered. It forces a tool envelope rather than an
ordinary answer during that phase; the final request removes this constraint.
`json_mode` applies to the final answer and is suppressed during the tool phase.
Native Anthropic rejects this vendor-specific setting before dispatch. Other
servers may reject or ignore it; this is not a portable OpenAI protocol option.
The constraint covers the envelope, not argument correctness or task quality.
Runtime still validates native tool names, arguments, permissions and budgets.
Assistant text is never converted to a tool call by this setting.

For the tested oMLX Nemotron profile, `omlx_nemotron_tool_correction: true`
constrains one correction of a malformed empty-argument lookup. See
[profile setup and request limits](docs/conversations.md#constrained-nemotron-lookup-correction).

The optional [stateless conversation API](docs/conversations.md) uses complete,
bounded portable history through `prepare_turn()` and `turn()`. It requires no
workspace for ordinary callbacks or tool-free turns. Durable sessions and human
approval belong to Harness or the host; no graph framework is required.

Runtime exports pure execution-artifact and native registry validation for host
workflow admission and reuses Core's canonical in-memory artifact validation.

Version **0.7.0** adds bounded native Anthropic text, streaming and tools, alongside
OpenAI-compatible execution. The separate `prosaic-runtime-postgres` **0.1.1**
recorder validates real schema and runtime grants without DDL. Release assets include both packages;
install the Runtime wheel before the adapter wheel. Accounting stays opt-in.

Optional customer usage metering is described in [Accounting](docs/accounting.md).
Existing callers need no IDs or database; durable tracking uses a separately installed
PostgreSQL recorder and does not enable customer charges.

Runtime also offers optional [bounded observation](docs/telemetry.md) through
`run(observer=..., operation_context=InvocationScope(...))` and the `observer_v1`
capability. Ordinary observer exceptions leave execution results unchanged.
The existing `on_event` callback remains a critical evidence hook. Operation
scope supplies opaque host correlation without enabling accounting.

Installation and CI do not require Node.js or npm.

Version 0.5.3 retains trusted macOS framework Python startup probes using their
declared sandbox working directory and pins the updated permission documentation.

See the [prompt-injection audit and remaining isolation gaps](docs/security.md)
before granting tools access to sensitive workspaces.

Version 0.5.0 adds [custom CLI tools, discovery and offline preflight](docs/cli-tools.md),
with a complete runnable CLI and an optional Understanding adapter.

Version 0.5.0 also adds [host-registered custom tools](examples/README.md#host-registered-custom-tools):
validated Python callbacks with native function calling. Register only trusted
callbacks, which run in the authenticated Runtime process with host permissions.

## Tool permissions and CLI isolation

Runtime **0.9.27** requires CLI isolation by default. Runtime **0.5.2**
introduced `cli_sandbox_v1` with explicit opt-in. Start with the
[sandboxed CLI walkthrough](examples/README.md#sandboxed-cli-tools-runtime-052)
and its [complete configuration](examples/cli-tools-sandboxed.yml).

Markdown requests capabilities; it does not grant host authority:

| Layer | Example | Who owns it? |
| --- | --- | --- |
| Agent Markdown | `tools: [analyze_spec]` | Agent author declares what is needed |
| Runtime YAML | `allowed_tools: [analyze_spec]` | Operator allows the tool |
| Invocation | `--allow-tool analyze_spec --read-root evidence` | Host grants this call's tool and readable inputs |
| CLI OS boundary | `cli_sandbox: {mode: required}` in Runtime YAML | Operator requires isolation; prose cannot disable it |

All three tool declarations/grants must intersect. Merely installing a CLI or
adding it to frontmatter grants nothing. For custom CLIs, the operator also
reviews the executable and explicitly trusts its YAML manifest directory via
`tool_directories`; never automatically trust model-generated manifests.

Required mode confines CLI tools and their version probes to read-only evidence,
trusted dependencies and private writable HOME/scratch. Host IP network access
(including loopback) is blocked; model inference/auth stays in the parent.
Linux requires `/usr/bin/bwrap` >= 0.12.0 and working user namespaces; macOS
requires `/usr/bin/sandbox-exec`. Unavailable enforcement fails closed before
inference. There is no automatic unrestricted fallback.

This setting does **not** isolate builtin file tools, trusted Python callbacks,
validators, or native Codex/Claude providers. Builtin file tools still enforce
their own path grants. CLI workspace writes and external-service access are not
supported in required mode, even if builtin write paths are granted. Do not
grant HOME, `/`, or directories containing host Unix sockets as dependency/input
roots. See [the full setup and limitations](docs/cli-tools.md).

## Overview

Version 0.3.0 harness support: `tool_completed` events for successful `read_file`
now include `read_receipts` with path, SHA-256 of the bytes actually read, offset,
lines_read and line_count. Events contain no file text or raw tool arguments.
`RunPolicy(initial_tool="read_file", ...)` requests that granted function on the
first turn only; prose, runtime and host grants must all allow it. This cannot
elevate permissions or guarantee an endpoint honors tool choice. Consumers must
still validate the observed events. Defaults remain unchanged.

Execute neutral Prosaic commands and agents on OpenAI-compatible Chat Completions
or native Anthropic Messages endpoints. A Python library and CLI for small,
bounded tasks with streaming, tool calls, explicit filesystem permissions, and
structured results.

Version 0.4.0 hardening: explicit `initial_tool` selections now reject omitted,
substituted or additional first-turn tool calls before executing any of them.
Failure is `tool_choice_not_honored`, with reported token usage retained and no
automatic retry. This does not prove successful tool execution or correct tool
arguments; consumers must still validate receipts. Stream deltas are provisional
until the final result succeeds. Version 0.4.0 also adds opt-in acquisition prose
and the bounded execution fixes described below.

## Documentation and examples for your installed version

Wheels include the README, changelog, guides, and examples under `share/doc/b3-prosaic-runtime/`
in the installation prefix. Run `python -m pip show --files b3-prosaic-runtime` to locate
them from the package's installation record. Copy the `examples/` directory to a writable
location before editing configurations or running examples.

The source distribution for the same version also includes the test sources and their
fixtures. Use the version reported by `pip show` in place of `VERSION`.

```sh
python -m pip download --no-deps --no-binary=:all: 'b3-prosaic-runtime==VERSION'
```

See the [GitHub releases](https://github.com/B3Cognition/prosaic-runtime/releases) for tagged source and release notes.

## First run: from installation to an answer

Follow these steps in order in one terminal. Commands below target macOS, Linux,
or Windows through WSL, using Bash or Zsh. You need an existing OpenAI-compatible
Chat Completions endpoint or an Anthropic API account: this runtime does **not**
install or host a model. The walkthrough below uses OpenAI-compatible endpoints;
see [native Anthropic setup](#native-anthropic-messages) for Claude.
Local and hosted endpoints both work; hosted calls may incur provider charges.

### 1. Check prerequisites

Install Python 3.11 or newer (with pip and venv), then check:

```sh
python3 --version
```

### 2. Install

Start in a new working directory. Install Runtime in a virtual environment and
copy the examples from the wheel into that directory.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install b3-prosaic-runtime
prefix=$(python -c 'import sysconfig; print(sysconfig.get_path("data"))')
cp -R "$prefix/share/doc/b3-prosaic-runtime/examples" ./examples
```

The package installs compatible `b3-prosaic` 0.5.x into the same environment.

Install the optional recorder with
`python -m pip install 'b3-prosaic-runtime-postgres==0.3.0'`. Never add renamed
packages to an environment containing legacy `prosaic`, `prosaic-runtime` or
`prosaic-runtime-postgres`: they share import paths. Preserve old environments
for historical reconstruction. PyPI's unrelated `prosaic` is not a dependency.
Before publication, install only the explicit candidate wheels from an audited
wheelhouse with `--no-index --find-links /path/to/qualified-wheelhouse`.

Confirm both commands are available:

```sh
prosaic --help
prosaic-runtime --help
```

For future terminals, enter the checkout and run `source .venv/bin/activate`
again. The Python package installs Prosaic, PyYAML and jsonschema automatically.

### 3. Open the ready-made examples

```sh
cd examples
```

Stay in this directory for the remaining commands. The checkout already contains:

```text
examples/
  .prosaic/subagents/summarizer.md   # prose without tools
  .prosaic/subagents/reviewer.md     # prose requesting read tools
  evidence/pilot.md                 # sample input for the reviewer
  prosaic-runtime.yaml              # no-tool endpoint configuration
  with-tools.yml                   # read-tool endpoint configuration
```

There are no files to create before the first run. The neutral Markdown prose
uses YAML frontmatter; runtime configuration uses YAML too.

### 4. Configure your endpoint and credentials

Open `prosaic-runtime.yaml` and `with-tools.yml` in your editor. In **both** files,
replace `base_url` and `model` with values supplied by your endpoint operator.
Keep the different `allowed_tools` values: `[]` for the first example and
`[read_file]` for the second.

The no-tool file looks like this:

```yaml
default_profile: small
allowed_tools: []
limits:
  timeout_s: 180
  max_tool_rounds: 8

routes:
  fast: small

profiles:
  small:
    base_url: http://127.0.0.1:8000/v1
    model: your-model
    api_key_env: LOCAL_LLM_API_KEY
    max_tokens: 2048
    features:
      streaming: true
      stream_options: true
```

The localhost URL and `your-model` are placeholders. Start your local model server
separately, or use your hosted endpoint's URL. Supply the API base (often ending
in `/v1`), **not** the full `/chat/completions` URL: the runtime appends that path.
Use the endpoint's exact model identifier. The tool example additionally needs
function-calling support.

If your endpoint requires a Bearer API key, enter it without putting it in shell
history or a configuration file:

```sh
export LOCAL_LLM_API_KEY="$(python -c 'import getpass; print(getpass.getpass("Endpoint API key: "))')"
```

For an unauthenticated local endpoint, leave that variable unset:

```sh
unset LOCAL_LLM_API_KEY
```

Run only the credential command appropriate for your endpoint. Do not commit
credentials. If the endpoint rejects usage streaming, set `stream_options: false`;
if it does not stream, set `streaming: false`. If it rejects `reasoning_effort`,
remove `effort: low` from `.prosaic/subagents/summarizer.md`.

For an OpenAI-compatible Chat Completions endpoint that requires the newer
completion-token parameter, select the wire name explicitly in the operator profile:

```yaml
profiles:
  sol:
    base_url: https://api.openai.com/v1
    model: gpt-6-sol
    api_key_env: OPENAI_API_KEY
    temperature: 0.2
    max_tokens: 2048
    features:
      completion_token_parameter: max_completion_tokens
      reasoning_effort: none
      streaming: true
      stream_options: true
```

`max_tokens` remains Runtime's semantic generation cap; the endpoint feature changes
only its wire name. The default remains `max_tokens`. The only accepted wire names
are `max_tokens` and `max_completion_tokens`, for `openai-compatible` endpoints.
The selection is operator-owned and cannot be changed by agent/prompt metadata.
It participates in the existing profile/configuration identity through `features`;
unchanged profiles retain their prior identity. Context output reservations and
strict token-budget admission apply to the selected wire bound, including tools
and streaming. Do not put raw output limits in `features`.

`temperature: null` omits that optional wire setting. API reasoning controls accept
`none`, `low`, `medium`, `high`, `xhigh` and `max`; endpoint support must be qualified.
This does not expand Prosaic's canonical agent `effort` values. GPT-6 Sol's Chat
Completions tool calling requires `reasoning_effort: none`; reasoning-enabled tool
workflows need a Responses transport, which this adapter does not implement.
See the [official model contract](https://developers.openai.com/api/docs/models/gpt-6-sol).
Model IDs are opaque operator values, not inferred capability switches.

Check setup before making a model request:

```sh
prosaic-runtime doctor --output text
```

This checks configuration, the Prosaic CLI, configured credentials and authenticated
model discovery. It does **not** run inference. A server without a `/models` route
produces a warning; authentication and connectivity failures produce a failed check.
Model discovery alone does not prove completion or tool support.

### 5. Run prose without tools

```sh
prosaic-runtime subagents/summarizer.md \
  --arguments 'S1: The pilot processed 120 requests. S2: Three requests timed out. S3: The cause has not been established.' \
  > summary.json
```

Check the result and print the answer:

```sh
python -c 'import json; r=json.load(open("summary.json")); print(r["stdout"]); print("exit_code:", r["exit_code"]); assert r["exit_code"] == 0, r["stderr"]'
```

An illustrative answer is:

```text
The pilot processed 120 requests (S1). Three requests timed out (S2).
The cause has not been established (S3).
exit_code: 0
```

Wording varies by model. `summary.json` contains a result object with
`event: "result"`, `exit_code`, `stdout`, `stderr`, usage, and metadata. No tool is offered
to this agent. Execution success does not establish factual correctness—compare
the answer against the supplied input.

### 6. Run prose with a read-only tool

```sh
prosaic-runtime subagents/reviewer.md \
  --config with-tools.yml \
  --arguments 'Review evidence/pilot.md. What do we know, and what remains unknown?' \
  --allow-tool read_file \
  --read-root ./evidence \
  > review.json
python -c 'import json; r=json.load(open("review.json")); print(r["stdout"]); print("exit_code:", r["exit_code"]); assert r["exit_code"] == 0, r["stderr"]'
```

Expect a read of `evidence/pilot.md`, followed by **Observed**, **Unknown**, and
**Next check** sections. Findings should cite that path and source IDs: 120 requests,
three timeouts, correctness not evaluated, timeout cause unknown, and no comparison
against another endpoint. A suggested next check is collecting server logs, not
claiming a diagnosis.

The tool must be requested by prose, allowed in configuration, **and** granted by
the invocation. Reads are limited to `evidence/`; this example cannot write files,
execute shell commands, or spawn agents.

### 7. Watch streaming events

```sh
prosaic-runtime subagents/reviewer.md \
  --config with-tools.yml \
  --arguments 'Review evidence/pilot.md.' \
  --allow-tool read_file \
  --read-root ./evidence \
  --events
```

This prints one JSON object per line: events followed by a final `result` object.
It is JSONL, not a single JSON document. Look for `text_delta` events when the
endpoint streams text, tool progress, and the final result's `exit_code: 0`.
Intermediate events are diagnostic; the final result is authoritative.

Without `--events`, status and a five-second elapsed-time heartbeat go to **stderr**,
including while the model is reasoning silently. They do not contaminate JSON or
text on stdout. Use `--quiet` to suppress progress; errors remain visible.

### 8. Run the repeatable live smoke test

```sh
prosaic-runtime smoke --live --config with-tools.yml
```

`--live` is required: this deliberately makes model requests and may incur charges.
The installed package includes the same neutral summarizer/reviewer prose and sample
evidence, so this works without the repository's examples directory when you supply
a configuration path. It uses `default_profile`, or the profile selected with
`--profile NAME`, for both probes.

The test creates a temporary directory with synthetic evidence and grants only
`read_file` within that directory for the reviewer. It never reads your project
files. This fixed test grant is independent of your configuration's `allowed_tools`;
`--live` opts into these two narrowly scoped probes, not general agent permissions.
Timeout and round limits still apply to each probe separately.

The JSON report separates `completion`, observed `streaming`, and `tool_execution`
for each example. Exit 0 requires both completions and an actual successful file read;
a model merely claiming it read the file is not enough. Streaming is reported separately
and is not required for success, because non-streaming endpoints are supported.
This is a capability smoke test, not a model-quality benchmark.

For a larger demonstration, see the [four-tier launch dossier example](examples/README.md#four-tier-launch-dossier-demo):
four neutral Markdown subagents, a synthetic 5,100-word dossier, YAML model-tier
routing, scoped read-only tools, and a runnable program with text or JSONL output.
Its documented live results distinguish successful execution from answer quality.

For a single no-tool inference check instead:

```sh
prosaic-runtime doctor --inference --timeout 180
```

Inference is never a fallback for a failed default doctor check: only the explicit
`--inference` flag enables that request.

For a canonical capability report, run
`prosaic-runtime conformance --config runtime.yml --profile small`. Its default
produces explicit unexecuted evidence with no Runtime construction or probes.
`--live` opts into a finite shared allowance for seven synthetic provider/tool
checks. Fixture results remain `fixture_passed` and cannot qualify a live model.
See [deterministic conformance](docs/conformance.md) for replay, profile/origin
binding, measured assertions, canonical serialization, and execution bounds.

### Troubleshooting

| Symptom | Check or fix |
| --- | --- |
| `python3` missing | Install the prerequisites from step 1; on some Linux systems, Python venv is a separate OS package. |
| `prosaic-runtime` not found | Activate `.venv` from the checkout root and rerun `python -m pip install .`. |
| `prosaic` not found | Activate `.venv` and repeat the pinned Python Prosaic installation in step 2. |
| No configuration or artifact found | Run from `examples/`; otherwise pass `--config` and `--source` explicitly. |
| YAML error | Use spaces for indentation and preserve the nested structure shown above. |
| Connection refused or timeout | Start the local endpoint or check its host, port, connectivity, and availability. |
| HTTP 401/403 | Check the API key, its permissions, and `api_key_env`; do not print the key in logs. |
| HTTP 404 or model error | Check the API base path and exact model ID; do not include `/chat/completions` in `base_url`. |
| Unsupported request field | Disable `stream_options` or `streaming`, or remove prose `effort`, as described in step 4. |
| Tool unavailable or read denied | Check all three grants and `--read-root`; use a function-calling model and a path inside `evidence/`. |
| Nonzero exit or incomplete output | Read the result's `stderr` and `metadata`; check token/round limits before retrying. Setup errors are printed to terminal stderr instead. |

The runtime exits nonzero on failure. Files such as `summary.json` can be empty
when configuration fails before execution; inspect the terminal error first.
There are no automatic retries or paid-model quality guarantees.

## Configuration and further examples

Configuration discovery checks `prosaic-runtime.yaml`, then `prosaic-runtime.yml`,
in the current directory. Use `--config path/to/config.yml` or pass a path to
`ProsaicRuntime.from_config()` to select another file. Only YAML/YML is supported.

See the [examples walkthrough](examples/README.md) for the neutral prose files,
permission details, and Python equivalents. To create your own agent, add a
Markdown file under `.prosaic/subagents/` with neutral YAML frontmatter and a body
using `{{args}}`, following the checked-in summarizer or reviewer.

## Plain-text output

For just the answer in the terminal, use `--output text`:

```sh
prosaic-runtime subagents/summarizer.md --arguments 'Text to summarize' --output text
```

JSON remains the default. `--events` emits JSONL and cannot be combined with
`--output`. On failures, text mode prints any partial answer to stdout, a diagnostic
to stderr, and exits nonzero. Do not treat a partial answer as a successful result.

## Python

The complete runnable program is [examples/run_examples.py](examples/run_examples.py).
From the checkout root, run `python examples/run_examples.py` after configuring the
example YAML files and setting your API-key environment variable. See its
[usage instructions](examples/README.md#runnable-python-sample) for endpoint/model
overrides and streaming events.

```python
from prosaic_runtime import ProsaicRuntime, RunPolicy

runtime = ProsaicRuntime.from_config("prosaic-runtime.yaml")
result = runtime.run(
    "subagents/summarizer.md",
    arguments="Text to summarize",
    policy=RunPolicy(timeout_s=60),
)
if result.exit_code:
    raise RuntimeError(result.stderr)
print(result.stdout)
```

An orchestrator can pass `ProsaicArtifact.from_inspection(inspect_json)` to avoid spawning Prosaic on every invocation. The snapshot includes artifact identity, neutral frontmatter, body, and bundled resources. Results identify the artifact by a SHA-256 digest. Bundle contents are appended as named context; external prose references are the caller's responsibility.

## Tools and authority

### Opt-in acquisition (v0.4.0+)

Pass `acquisition="subagents/acquire-pilot.md"` to `runtime.run()` to send a
short neutral Prosaic artifact first. The final artifact body, resources and
arguments are withheld until the explicitly selected native tool succeeds.
Both artifacts use one model, conversation, deadline and tool-round budget.
The acquisition declaration cannot broaden final prose/host/config grants;
it must declare `policy.initial_tool`. Its tier/effort must match the final
artifact or be omitted. Acquisition receives **no final arguments**; put the
needed path in its own prose. First-turn JSON response formatting is withheld
too, then restored for analysis. Subsequent tool selection is automatic.

A missing/substituted/extra first call blocks with `tool_choice_not_honored`;
a failed required tool blocks with `acquisition_failed`. Neither failure retries
nor switches to preloading. `acquisition_v1` advertises support. Existing calls
without this option retain their behavior. Acquisition requires Runtime v0.4.0+.

Run the complete staged and no-tool examples from this checkout:

```sh
python examples/run_acquisition.py --config examples/tokenproxy.yml --profile qwen
```

Set `TOKENPROXY_KEY` first. Use `--mode staged` or `--mode preloaded` to choose
explicitly, `--no-stream` for non-streaming, or another configured profile.
The preloaded mode reads a fixed example file on the host and supplies its text
to tool-free Markdown prose; it does not fabricate native tool receipts.
See [examples/README.md](examples/README.md#staged-acquisition-and-explicit-preloading).
This program demonstrates execution, not factual validation; the Harness
companion supplies schema and source/quote admission checks.

Tools are enabled only by the intersection of the artifact's declaration, configuration `allowed_tools`, and invocation `RunPolicy.allowed_tools`. Filesystem tools also require explicit roots or exact output paths. Missing and empty grants deny access. Prose and provider responses cannot expand the grant.

Supported declarations are omitted/empty/`none`, `read`, `write`, or a list of supported tool names in an inspection snapshot. `write` requests both read and write tools. `full` is rejected because this runtime does not implement arbitrary shell execution or delegation.

Read tools: `read_file`, `read_many_files`, `sha256_file`, `list_files`, `list_tree_with_sizes`, `grep_files`, `grep_context`. Write tools: `write_file`, `edit_file`.

For a read agent, set `tools: read` in its Prosaic frontmatter, `allowed_tools: [read_file]` in configuration, and invoke:

```sh
prosaic-runtime subagents/reviewer.md --allow-tool read_file --read-root ./evidence
```

Paths are relative to `--cwd` (the current directory by default) and must resolve inside it. `--write-path` grants one exact path; `--forbid-root` excludes a path and its descendants. An edit grant allows reading the target as part of replacing its contents. Resolved symlink escapes are rejected. These guards are for the provided file tools; they are not an OS sandbox against concurrent hostile filesystem changes.

The CLI provides no general-purpose shell, web browsing, recursive agents,
workflow scheduler, or application state writer. Explicitly trusted CLI manifests
can execute fixed application commands inside the CLI OS boundary by default.
An operator can explicitly choose `off` to run those commands with host permissions.
Hosts retain their output validation, workflow decisions and publication rules.

### Rule admission (opt-in)

Prose can declare checkable rules with Prosaic Core's inert enforcement tags,
such as `<!-- enforce: strict_json(on_violation=retry) -->`. Runtime enforces them
only for conversation turns, and only with guards the host registers in Python:
`ProsaicRuntime(config, guards=[...])`. An unregistered guard refuses turn
admission (always for `on_violation=fail`), and `RuntimeConfig.required_guards`
sets minimum actions, optionally with pinned settings and stage, that prose cannot
weaken. Bound guards run before tools, after
tools, on the draft and on the final answer, to `fix`, `retry` within existing
budgets (once per turn by default; `ProsaicRuntime(..., rule_retries=...)` allows 0 to 3),
or `fail` with `ruleViolation`. `run()` refuses enforce-tagged prose
rather than running it unchecked. Without tags nothing changes, byte for byte. See
[rule admission](docs/rules-admission.md); guarded Harness conversations need a
companion Harness release.

`ProsaicRuntime(config, correct_malformed_tool_calls=True)` lets a conversation turn ask
the model once to resend a tool call that batch admission refused, within the
request budget, instead of failing with `invalidToolRequest`. It is off by
default; see [conversation turns](docs/conversations.md).

A failed conversation turn reports `TurnResult.failure`: the closed failure code, a
closed `cause`, the HTTP status and `Retry-After`, and whether the failure is
`transient` and whether the failed provider request may be re-sent (`retryable`;
this is not about re-running a whole turn, whose tools may already have run). With
`ProsaicRuntime(config, provider_retries=n)` (0 to 3, default 0) a turn re-sends a
failed provider request itself, only when the provider normally did not process it,
honouring `Retry-After` and every budget, without running any tool again. With
`close_at_round_limit=True` a turn at `max_tool_rounds` asks once, with tools off,
for an answer from what its tools returned. See
[what to retry and who retries it](docs/conversations.md#what-to-retry-and-who-retries-it).

## Limits and events

Default invocation limits: 120 seconds, 8 tool rounds, 256 KiB input. Endpoint defaults: 4,096 output tokens per turn and 8 MiB captured response per turn. Conversation requests are checked against the input limit before tool-loop turns; oversized responses fail. Old tool results can be compacted. Repeated identical tool rounds disable tools for a final answer.

YAML can override time and round defaults:

```yaml
limits:
  timeout_s: 180
  max_tool_rounds: 4
```

CLI `--timeout` and `--max-tool-rounds` override these values independently.
The Python API uses YAML limits when `policy` is omitted; an explicit `RunPolicy`
replaces them. The checked-in examples use 180 seconds to accommodate slower models.

`on_event` receives `started`, `text_delta`, `progress`, `text`, `tool_started`,
`tool_completed`, and `completed` dictionaries. Tool events contain `name`, `call_id`,
and `turn`; completion also contains `status` and `duration_ms`. They include denied
calls and omit arguments and file contents. The older diagnostic `progress` events
can contain paths or model text, so do not treat the entire event stream as redacted.
The final `Result` is authoritative. Event handlers execute synchronously; keep them
fast. The `cancelled` callback is checked between streaming reads, tool-loop operations,
and requests. In-flight blocking I/O is bounded by the HTTP timeout; cancellation is cooperative.
Staged invocations additionally emit `acquisition_completed` after the required
tool succeeds. If a later turn is cancelled, times out or exceeds an input/
response limit, already reported completed-turn usage is retained and marked
`usage_scope: reported_completed_turns`; it is not an estimate of an unfinished
request's usage.

Usage is reported when supplied by the endpoint. Cost estimation is unavailable in v0.2; `cost_usd = 0` is a legacy compatibility field, not a claim that inference was free. Check `metadata.cost_status`. No retries or model escalation occur automatically. An incomplete or truncated final response is unsuccessful.

### Tool result format (opt-in)

Tool results reach the model as JSON by default. A profile can send them as
[TOON](https://github.com/toon-format/toon) instead, which writes a list of rows
with the same plain fields as one table: field names once, then one line per row.
For list-heavy results this is far fewer input tokens. Install the extra and set
the feature:

```sh
python -m pip install 'b3-prosaic-runtime[toon]'
```

```yaml
profiles:
  local:
    features:
      tool_result_format: toon   # json (default) | toon
```

Only the request sent to the provider changes. See
[docs/tool-result-format.md](docs/tool-result-format.md).

## Native Anthropic Messages

Endpoint profiles accept `provider: anthropic` for native Messages requests.
Omitting `provider` retains `openai-compatible`; both can coexist in the same
configuration and use the existing `routes` by model tier. Configure an API base
such as `https://api.anthropic.com/v1`, without `/messages`, and a model available
to your account. Runtime appends `/messages` and sends `x-api-key` plus the
Anthropic API version header. Model discovery uses the same native credentials.

Start with [examples/anthropic.yml](examples/anthropic.yml). Replace
`your-anthropic-model`, set `ANTHROPIC_API_KEY` in your shell, and run from
`examples/`:

```sh
prosaic-runtime subagents/native-summarizer.md --config anthropic.yml \
  --arguments "Summarize this text." --output text
prosaic-runtime subagents/reviewer.md --config anthropic.yml \
  --arguments "Review evidence/pilot.md" --allow-tool read_file --read-root evidence
```

Use `temperature: null` to omit sampling parameters for models that do not
accept them. Native requests require a positive `max_tokens`. The historic
`summarizer.md` declares `effort: low`; use `native-summarizer.md` for a summary
without that control. This version explicitly rejects effort controls, JSON
mode, extended thinking, image inputs, and provider-hosted tools. It supports
text and Runtime-managed builtin, host-registered, and trusted CLI tools.
Runtime continues to enforce all existing grants, read receipts, first-tool
requirements, acquisition boundaries, cancellation, deadlines, and size limits.
Partial text events remain provisional, and incomplete streamed tool arguments
cannot execute. Provider failures are not automatically retried.

For SDK accounting, set the recorder's `provider_id='anthropic'`; a mismatch
with the routed endpoint fails before inference. For durable CLI accounting,
add `--accounting-provider anthropic` alongside the existing accounting options.
Each recorder serves its matching provider; use separate recorders for mixed
provider invocations. Ledger contracts remain unchanged.

Anthropic token totals include ordinary input, cache reads, cache creation, and
output. Cumulative stream usage snapshots are replaced rather than summed.
Missing details stay unknown; partial and conflicting evidence is retained.
The existing rate-card schema cannot represent cache-write pricing, nonstandard
service tiers, or regional pricing. Those categories and unfamiliar nonzero
usage categories remain unavailable for cost estimates. Raw native usage stays
in result metadata. See the official [streaming](https://platform.claude.com/docs/en/build-with-claude/streaming)
and [prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
documentation for native response semantics.

To explicitly request a live capability check, run
`prosaic-runtime smoke --live --config anthropic.yml` from `examples/`.
This makes paid API calls using bundled synthetic prose; automated tests use
local fixtures and require no Anthropic key.

## Echelon integration

The shared transport, stream parser, tool loop, compaction and filtering originated in Echelon. Echelon consumes the runtime through a compatibility adapter, retaining its own prompt policy, RE tools, `echelon_result` handling, journals, and delivery capabilities. The low-level `openai_compatible` module is an integration seam for that adapter, not the public agent-definition API. General consumers should use `ProsaicRuntime`.

## Development

Version 0.4.0 hardening: HTTP inference rejects redirects to protect endpoint
credentials. No-tool and tool-loop requests both obey the serialized byte bound.
Prosaic inspection timeouts return a failed `Result`. Public usage totals remain
unknown (`None`) when any completed turn lacks complete, nonnegative integer
usage. `token_usage_status` distinguishes unknown from reported totals; real
reported zero remains zero. Known partial sums are diagnostic
`reported_token_usage`, not a complete total for a consumer token budget.

For finite invocation allowances, set `RunPolicy(max_provider_requests=4,
max_tool_calls=2, max_reported_tokens=8192)`. Each field accepts a nonnegative
integer or `None` (legacy behavior); zero prevents dispatch in that unit.
Provider attempts are reserved before HTTP and accounting preparation. Tool
attempts include denied and malformed calls, with each call in a batch counted
once. Acquisition and follow-up turns share the same allowances.

With a reported-token cap, missing, invalid or partial totals and duplicate JSON
keys fail with `usage_unknown`; a terminal response above the cap fails with
`token_limit`.
A complete final response exactly at the cap succeeds, while further provider or
tool dispatch stops at equality. Returned text and already reported usage remain
available, including unknown totals and known partial sums. A failed provider
attempt keeps invocation usage unknown even after earlier turns reported complete
totals; its provider error remains available alongside the budget failure.
Accounting capture persists a completed response before budget admission. Token reports arrive
after a request, so one response can exceed the allowance; these controls do not
estimate an invoice ceiling or preempt a running callback. Endpoint `max_tokens`
keeps its provider meaning. Harness `max_calls` still counts workflow invocations.

The capability `invocation_budgets_v1` advertises support. When any allowance is
configured, `Result.metadata.invocation_budgets_v1` includes `provider_requests`,
`tool_calls`, `reported_tokens` and `usage_complete`. Exhausted request/tool
allowances return `provider_request_limit` or `tool_call_limit` in
`metadata.failure_reason`. Disabled allowances add no count metadata and retain
existing low-level consumer defaults.

```sh
python -m pip install -e '.[test]'
pytest
```

Tests cover extracted transport edge cases, tool denial, path containment, artifact loading, routing, cancellation, and local HTTP/SSE integration. The end-to-end Prosaic test requires the CLI on PATH; CI curates the exact qualified Core 0.5.0 artifact. Tests do not require paid LLM access. Successful conformance tests do not establish model quality; evaluate each agent/model pair against its own acceptance criteria.

`tests/test_distribution_metadata.py` builds both distributions from `git archive`
(override the source with `PROSAIC_RUNTIME_RELEASE_REF`). The optional test extra
includes the backend required for no-isolation source-artifact verification.
Run `python -I scripts/wheel_smoke.py` with a fresh environment containing the
explicit Core, Runtime and recorder candidate wheels to check installed ownership,
CLI help, pure admission and documented recorder construction without model or DB calls.

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE.md](NOTICE.md)
for extraction provenance and [LICENSE-MIT](LICENSE-MIT) for the retained notice
covering historically MIT-licensed code. Third-party components retain their own licenses.

## Structured JSON tool transport

For endpoints where the host deliberately chooses JSON tool requests, use the
shared [`StructuredToolLoop`](docs/structured-tools.md). It reuses registered
`CustomTool` contracts and bounded execution, with application-owned final-result
admission. Harness can drive each turn without embedding product rules in Runtime.

### Shared budgets for nested host execution (Runtime 0.9.2)

Use `ExecutionBudget` around a complete host operation to share one absolute
monotonic deadline, provider/tool dispatch caps and an optional reported-token cap
across `run()`, `turn()`, RuntimeAdapter retries and synchronous nested callbacks:

```python
from prosaic_runtime import ExecutionBudget

budget = ExecutionBudget(timeout_s=30, max_provider_requests=50,
                         max_tool_calls=1, max_reported_tokens=40960,
                         cancelled=request_cancelled)
with budget.activate():
    reply = conversation.send(...)
```

Reactivation never replenishes counters or the deadline. Nested budget scopes
must satisfy every enclosing allowance. Provider/tool attempts are reserved
atomically; explicit worker threads must activate the same budget object because
context variables are not automatically inherited by threads. This cooperative
host contract does not sandbox or preempt trusted callbacks. Callback networking
must narrow its own timeout to the supplied deadline and check cancellation.

`ToolExecutionContext.accounting_context` holds the actual frozen resolved parent
attribution when accounting is enabled. `child_context(invocation_id=..., run_id=...,
step_id=...)` derives nested lineage without taking identities from model arguments.
`remaining_timeout(maximum)` narrows a callback timeout to the original deadline.
Attribution is private host context and must not be copied into prompts/results.

Known reported tokens remain available through `budget.reported_tokens`; unknown
usage remains unknown through `budget.usage_complete`. A configured token cap
stops subsequent dispatch on unknown usage. A response can itself exceed a
reported-token cap; its paid evidence is retained and the operation fails rather
than pretending the provider call was prevented. This is not a currency cap.

For pre-dispatch token admission, pass `token_counter=registration` to
`ExecutionBudget` together with `max_reported_tokens`. The registration uses the
public `TokenCounterRegistration` / `TokenCounterDescriptor` contract: its exact
or conservative input count must cover the final native request, including
messages, tools and framing, for the declared provider/model and tokenizer assets.
The host supplies and qualifies this implementation; Runtime supplies no generic
tokenizer approximation. Missing/mismatched registration or an absent positive
native `max_tokens` output bound fails with `token_admission` before dispatch.

Each HTTP request reserves counted input plus maximum output atomically against
all enclosing scopes and the invocation's remaining token cap. This includes tool
continuations, adapter retries and explicitly activated worker scopes. Complete
reported usage releases the unused part; `reserved_tokens` exposes in-flight and
unresolved reservations separately from `reported_tokens`. Unknown outcomes keep
their reservation and stop subsequent dispatch. Reports exceeding a reservation
remain fully charged, fail with `token_reservation_exceeded`, and stop further
dispatch even if the aggregate cap has room. This protects allowance under the
host counter's guarantee and provider output-bound conformance; provider-reported
usage is neither verified billing nor proof of tokenizer correctness.

`token_admission_v1` is advertised as a capability and result metadata carries
the admitted counter descriptors. The host must freeze counter identity with its
durable authorization; process-local budget activation cannot survive a crash.
Existing calls without `token_counter` retain the post-response stop threshold.

ALWAYS persist host operation identity and conservative remaining reservations
before dispatch when crash recovery matters. NEVER treat this process-local
budget as a durable ledger or reset uncertain allowances after a restart.
PostgreSQL accounting remains the authoritative provider-call evidence. Saved
host outcomes require a fenced ToolJournal or equivalent durable application
repository; interrupted effects must not be repeated automatically.

See [execution correlation and graceful drain](docs/execution-lifecycle.md) for the host shutdown contract.

The next development candidate supports opt-in, bounded **parallel read tools**
on both API provider wires, with ordered guards and evidence. See
[parallel read policy, events and compatibility](docs/parallel-tools.md).

### MCP read tools

Use the optional `b3-prosaic-runtime[mcp]` extra and import the host API from
`prosaic_runtime.mcp`. Configure `McpServerV1` for an approved HTTPS
Streamable HTTP endpoint and select protocol `2026-07-28` or `2025-11-25`.
`McpClientV1` receives host callbacks for destination approval, resource-bound
bearer credentials, access scope and per-call authorization. Credential-free
loopback HTTP requires explicit fixture opt-in. Use a canonical path with
unreserved URL characters and slash separators.

Enter the client as a context manager and call
`client.discover(access_scope=scope)` during host onboarding. Save the private
`catalog.to_dict()` document and pin `catalog.sha256` independently. Restore it
with `client.restore_catalog(document, access_scope=scope, expected_sha256=sha)`.
Bind each reviewed tool with `McpToolSpecV1`, including its local alias, literal
`read_only=True`, typed result contract and result projector. Review the remote
schema and supply a closed argument schema for an open remote input schema.

Pass the generated registrations as `custom_tools`. API runs and turns need
finite provider and tool attempt caps, an invocation scope with an explicit
operation namespace, a tool journal and `ToolContractBindingsV1` with an
evidence authorizer. The model sees the approved alias. The client relists before
a fresh dispatch and compares the selected schema with its approved snapshot.
Completed journal entries replay under current authorization. A changed
catalogue requires review and rebinding for new work. An ambiguous response
after the tool POST requires journal reconciliation.

MCP registrations run serially in parallel tool batches. Existing local tools
use the base install. The MCP extra is needed when opening a client or executing
a selected MCP alias.

### Bounded sub-agents

An API turn can expose host-registered `SubAgentSpecV1` aliases as serial tools. Pass a `SubAgentFrameV1` with the independently selected child projections to preparation and live `SubAgentAccessV1` grants to execution. The turn requires the owner's accounting context, recorder and fenced tool journal. Parent and child share hard provider and tool limits, a reported-token threshold and a deadline. The child receives the bounded task, optional validated draft and its projection. The parent receives the validated finding and approved observations through the normal tool result and citation contract.
