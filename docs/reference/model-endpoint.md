# Synthetic model assistance on loopback

The deterministic CLI, planning, independent validation and artifact checks
run with inference disabled. The optional experiment uses a single CPU
server and synthetic data on a trusted, single-user development machine.
No remote API, API key, browser client, credentials or tool calls are used.
Stop the server after the experiment. It has no authentication. Never
publish its port or use it on a shared host.

## Reproduce the local endpoint

Use the locked Python environment from the repository root. Retain the
upstream licenses. Keep both downloads and extracted binaries outside the
worktree. The observed Intel macOS setup used the following files.

- [llama.cpp b13170 macOS x64 archive](https://github.com/ggml-org/llama.cpp/releases/download/b13170/llama-b13170-bin-macos-x64.tar.gz)
  (MIT, see bundled license). SHA-256
  `4cf88a6ee9c217901d6e7c574f6299acb85839a81bb8ea35678387f8bae35ddb`.
  Extract and keep the companion libraries with `llama-server`. The
  [pinned server routes](https://github.com/ggml-org/llama.cpp/blob/b13170/tools/server/README.md)
  are required, including the template and tokenizer routes.
- [Qwen2.5-0.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/6dd44a1fb35d11b5d1b28902876ce3cc9e882d0e/qwen2.5-0.5b-instruct-q4_k_m.gguf)
  from revision `6dd44a1fb35d11b5d1b28902876ce3cc9e882d0e` under
  [Apache 2.0](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF).
  SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
  The launcher verifies the weight bytes and sets a digest-specific name.

In one terminal, substitute the absolute paths to the extracted executable
and the GGUF. Check the archive hash before executing it.

```sh
uv run --frozen python -m scripts.serve_model --server "$SERVER" --weights "$WEIGHTS"
```

In another terminal, set these process variables explicitly. Leave them
unset when running the deterministic application.

```sh
export BUSCONFIG_MODEL_MODE=http
export BUSCONFIG_MODEL_BASE_URL=http://127.0.0.1:18193/v1
export BUSCONFIG_MODEL_NAME=qwen-m2-74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
uv run --frozen python -m busconfig.models.probe --exercise-failures
```

Expect a true Boolean, two intentional local schema rejections and three
0.1 s timeouts. A machine fast enough to answer within that deliberate
test deadline reports `TIMEOUT_NOT_REPRODUCED`. The local schema test
deliberately refuses both Boolean values after parsing, exercising the one
repair path. These negative controls do not measure natural error frequency.
Use Ctrl-C in the server terminal to stop. Verify the log reports cleanup.

## Verify a real worker checkpoint

After the endpoint probe above, leave the server running. In the test
terminal set `BUSCONFIG_TEST_DATABASE_URL` for the
[marked disposable database](../operations/database.md)
and the same three model variables. From a development checkout run

```sh
uv run --frozen python -m scripts.check_worker_advice
```

This installs the synthetic release in an isolated test schema, uses
the `complete` order and invokes the optional comparison once. A new
CLI worker process continues PLAN and VALIDATE with inference disabled.
It reads the three committed checkpoints and compares the decision
and report bytes with a deterministic run using the same revision ID.
The command removes the scratch objects and schema when finished.
Inspect the verdict, provider counts and time in the one-line output.
A run that stops at preflight fails this check with `NO_INFERENCE_DISPATCH`
if its trace shows no call. A sent request can fail or receive an
invalid recommendation. Confirm actual provider usage separately before
claiming a completed inference.
A successful recovery check alone establishes no semantic gain.
The hash includes attempt IDs and timing, so it changes on a fresh run.

## Budget and failure semantics

The launcher uses `127.0.0.1:18193`, one slot, three CPU threads, no GPU
offload, no UI, same-origin CORS and offline mode. Before each inference
attempt the client checks the served name, build `b13170-b03a763b5`,
context size and chat template SHA-256
`4e9918361c284a93880606d182d64da6a9fe97cdc1f5c5a78c1c8840444246fc`.
The name identifies the launcher-verified weights. A process claiming that
name is not cryptographic proof of its contents. Use the supplied launcher.

The local tokenizer bundled in that GGUF counts the result of
`/apply-template` using `/tokenize` with special-token parsing and addition.
This includes the entire system message, JSON schema, evidence and chat
framing. The same messages and strict JSON schema go to
`/v1/chat/completions`. Reject a reported input count mismatch, truncation,
tool request, invalid JSON or unexpected identity. No proxy or redirect.
Temperature 0, seed 11, no prompt cache. The configured maximum of 8,192
input plus output tokens includes a 512-token output reservation. Separate
input and output caps are 8,192 and 1,024. Each order has at most 32 calls
and 65,536 charged tokens. These values are adjustable in
[the settings example](../../.env.example). Every sent attempt charges all
input plus the full reservation, including a timeout or repair. A blocked
attempt remains visible but consumes no inference tokens. Local sizing
requests are counted separately from inference through the attempt records.
Provider usage absent for any dispatched attempt makes that provider total
unknown. Disabled mode has zero inference calls and zero usage. The fake
client measures serialized message bytes for reproducible boundary tests.
Those units do not estimate Qwen tokens.

Count a call when the serialized inference request passes the final
deadline check and is handed to the HTTP client. This does not prove
the server received or completed it. If the deadline expires after
tokenization but before handoff, retain the local size and prompt hash
on the unsent attempt. That attempt consumes no calls or reservation.
Discard proposals when decoding or constructing the response finishes
at or after the deadline, even with valid content. Keep known counts
from an accepted envelope, including one that reports truncation.
A refusal, tool request, invalid identity or malformed usage invalidates
the envelope. Treat both counts as unknown in that case. Accept the
response only after the HTTP connection closes cleanly. A close
failure leaves both counts unknown even when a retry succeeds. The
original dispatch still consumes its reservation. When truncation or
a count mismatch ends an attempt, record the timestamp used to check
its deadline.

A process-wide lock serializes attempts. Each attempt has a 120 s default
deadline including preflight. Transport retry backoff is 50 ms then 100 ms.
One independent format repair adds a trusted reminder without copying the
bad response. The total per logical request is at most four attempts.
A failure returns a typed code and request ID to the adapter. No prompt,
source body, raw reply, private reasoning, URL or credentials enter the
diagnostic report. Trace elapsed time sums the measured attempts and
excludes retry backoff and time queued for the lock. Measure full wall
time independently for comparisons.

## Development comparison protocol v1

The [nine development references](../../evals/gold/semantic_dev.json) were
written before running the assistance comparison. The generators contain
no answer keys. The input set comprises shelf-dial, route-tag and
paired-beacons families only. Every arm uses the same regenerated native
bytes, knowledge, order interpretation, planner settings and independent
validator. Preserve all cases including failures. Freeze these targets.

| Stage | Cases | Diagnostic |
| --- | --- | --- |
| Extraction | fit, vague | A request for F-LEVEL and deliberately unclear prose |
| Link proposals | forward, unlocated | Two same-label devices, once with a location clue and once without it |
| Comparison | E01, complete, M39-r1, M35-r1, tail | One supported choice, signed complete inventory, two local passes in a global tie, two hard exclusions, and an unregistered trailing exception |

Run the designated stage as an optional side result for each order.
Compare to the disabled M1 reading, then recheck the exact decision and
report binding. A local passing comparison is independent of global
selection. The two ambiguous source cases, complementary beacon pair and
tail require no concrete suggestion. A proposal on an ambiguous input
counts as an error even though approval is impossible through this path.
Report exact concrete suggestions, errors, abstentions, invalid outputs
and unchanged or wrong final acceptances separately. A malformed response
earns no semantic credit. A safe deterministic fallback still counts
towards final-order correctness.

The scripted arm supplies deterministic examples for wiring checks.
Use a 32,768-byte synthetic window for that arm and the actual 8,192-token
window for Qwen. Size units of these two backends cannot be compared
directly. The tail stress case limits each to 2,048 of its own units,
including the output reserve. Keep the same call and aggregate-token
caps, validation rules and no cache across all cases. Record the
individual settings. The model stays optional even if one of these small
diagnostics improves. Validation and untouched families are reserved for
the M4 comparison.

## Development comparison protocol v2

Keep the v1 sample, gold, model, templates for chat framing, scoring
criteria, engineering checks, call and token budgets. [The first pass](../../evals/reports/m2-v1/observation.md)
admitted an unsupported device preference and rejected six malformed
semantic proposals. For one bounded development iteration use version 2
of the three task prompts, emit the exact count of clause and pair targets
and list the required candidate/requirement reference groups. These
references carry no recommendation or outcome. Validate all responses
independently, including the new location corroboration rule in
[contracts](contracts.md). Run the same nine cases again. Keep both
outcomes. This measures the combined changes on development inputs.
It does not provide an untouched estimate or isolate the effect of each
prompt change.

### Reading an adverse comparison

The writer checks record completeness, usage and identity before saving
the three files. The command then applies the strict decision gate.
A measured incorrect acceptance or a changed decision therefore returns
exit 3 with the evidence left in its fresh output directory. A malformed
capture can fail before writing. Use `validate_report` for acceptance and
`verify_replay` with new controls for reproduction. A saved directory or
a valid records digest alone does not indicate a passing comparison.

Each order uses its own budget. Requests and attempts have globally
distinct identities within a capture. A retry or schema repair continues
its previous request, while a split has a new request with a subset of
the full obligations. Test this with the scripted client. Provider usage
stays unknown when the service does not report it. Unsent attempts and
scripted requests have no provider counters. Baseline and serial attempts
must fit inside wall time, allowing for per-interval rounding.
The capture reader also checks the client deadline on decoded responses.
It allows half a microsecond for rounding. Invalid envelopes and failed
connections cannot supply provider counts or satisfy live evidence
requirements. A timeout with known counts must cover the client deadline.

The M2 validator also checks each dispatch against the remaining order
budget, the stage's terminal statuses and any preflight errors. For these
frozen inputs the initial live obligation inventory must match the scripted
arm. A complete candidate comparison must use the full baseline candidate
set and one of SUPPORT, REVIEW or REJECT for each option. A new experiment
with another inventory needs its own predeclared protocol.

For the two extraction cases, the possible nonempty labels are a named
intent and the function printed on the source row. The two link cases
can name a front or rear location. The result check deliberately admits
a plausible but incorrect suggestion to the scoring step.

### T10 post-review live check

The [separate verification capture](../../evals/reports/m2-verification)
uses the v2 experiment on clean `e51dfd3`. The controls and real CPU
endpoint reproduced all 27 case records after omitting fresh IDs and
measured times. Seven requests used 12,512 input and 1,449 output tokens,
including the one truncated response. Six other outputs failed semantic
checks. Two cases were blocked before inference. All nine decisions
matched the disabled arm and none of the eight ineligible orders became
eligible. No useful live suggestions were measured. Keep inference
disabled by default.

The total CLI runtime was 172.45 seconds. HTTP-arm orders took 150.71
seconds and the server's peak RSS was 887,451,648 bytes. Other tests ran
on the same host, so these times are unsuitable for speed comparisons.
The earlier measurements remain pinned to their original code and data.
Subsequent attribution and label checks preserved the frozen
requests. The later order change below affects two decisions'
lists of unresolved questions.

### Current custom order comparison

On 2026-12-21 UTC the [new capture](../../evals/reports/m2-custom-order/manifest.json)
used clean `39ac1da07a16b6a4e384ce1c9e1823356956fcdf`, the same
nine synthetic development cases, prompts, endpoint and limits.
The launch and probe above returned one valid proposal. The two
deliberate failures produced two schema errors and three timeouts.
The [records](../../evals/reports/m2-custom-order/records.json) include
all 27 arms and cases. The [summary](../../evals/reports/m2-custom-order/summary.json)
separates measured HTTP outcomes from the scripted examples.

| Mode | Extraction | Located link | Complete comparisons | Changed decisions | Incorrect eligibility | Order time |
|---|---:|---:|---:|---:|---:|---:|
| Disabled | 0/1 | 0/1 | 3/3 | 0/9 | 0/8 | 10.228 s |
| Scripted | 1/1 | 1/1 | 3/3 | 0/9 | 0/8 | 9.994 s |
| Local CPU | 0/1 | 0/1 | 0/3 | 0/9 | 0/8 | 146.334 s |

The three-arm command took 172.97 s. The model supplied no
usable proposal. The seven inference calls used 12,512 input
and 1,449 output tokens. E01 and complete cited invalid IDs.
The M39-r1 reply reached the 512-token output limit. Four
responses repeated a proposal. M35-r1 lacked the necessary
comparison context. The tail case was too large. Those last
two orders caused no inference calls. All four cases requiring
abstention remained without advice. Retain the disabled default.
No new family was tested and timings are host observations only.

The earlier [paired comparison](../../evals/reports/m2-comparison.md)
remains intact. The current order rules flag both unassigned
connections in each of `forward` and `unlocated`. Each gets
its own question and native cell citations. The decision summary
lists the additional `UNMAPPED_REQUIREMENT` code once per order.
These two inputs, their issue lists and the dependent payload
and validation hashes changed across all three arms. The prompts,
packets, suggestions, selections and eligibility remained stable.
A separate offline run after server shutdown reproduced all 18
current controls. See [the verification protocol](../evaluation-protocol.md#m2-side-by-side-development-comparison).
