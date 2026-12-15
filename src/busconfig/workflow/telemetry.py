"""Private, closed projection of the worker's one optional HTTP comparison."""

import hmac
from typing import Annotated, Literal, get_args

from pydantic import Field, model_validator

from busconfig.domain.contracts import Digest, DomainModel
from busconfig.domain.serialization import canonical_json

Count = Annotated[int, Field(ge=0)]
Positive = Annotated[int, Field(gt=0)]
Zero = Annotated[int, Field(ge=0, le=0)]
One = Annotated[int, Field(ge=1, le=1)]
Milliseconds = Annotated[float, Field(ge=0)]
RequestId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
Verdict = Literal[
    "VALID_PROPOSAL",
    "MODEL_ERROR",
    "MODEL_TIMEOUT",
    "MODEL_UNAVAILABLE",
    "ENDPOINT_REJECTED",
    "ENDPOINT_UNSUPPORTED",
    "ENDPOINT_DRIFT",
    "TOKENIZER_UNAVAILABLE",
    "TOKEN_COUNT_MISMATCH",
    "REQUEST_TOO_LARGE",
    "ORDER_BUDGET_EXHAUSTED",
    "INVALID_ENVELOPE",
    "INVALID_SCHEMA",
    "INCOMPLETE_RESPONSE",
    "UNBOUND_REQUEST",
    "UNBOUND_RESPONSE",
    "INCOMPLETE_COMPARISON",
    "UNVERIFIED_COMPARISON",
    "INVALID_FUNCTION_ID",
    "INVALID_CANDIDATE_ID",
    "INVALID_REQUIREMENT_ID",
    "INVALID_EVIDENCE_ID",
    "INCOMPLETE_PROPOSAL",
    "DUPLICATE_PROPOSAL",
    "UNSUPPORTED_CLAIM",
    "HARD_FAILURE",
]


def failure_code(code):
    # The worker also projects this code into the public run summary.
    return code if code in get_args(Verdict) and code != "VALID_PROPOSAL" else "MODEL_ERROR"


class Limits(DomainModel):
    model_context_window: Positive
    model_input_limit: Positive
    model_output_reserve: Positive
    model_output_limit: Positive
    model_order_call_limit: One
    model_order_token_limit: Positive
    model_timeout_seconds: Annotated[float, Field(gt=0, le=30)]
    model_transport_retries: Zero
    model_schema_repairs: Zero
    model_concurrency: One
    evidence_followups: Zero


class Generation(DomainModel):
    temperature: float | int
    seed: int
    cache_prompt: bool


class ModelAttempt(DomainModel):
    request_id: RequestId
    attempt_id: RequestId
    model_revision: Digest
    contract: Annotated[str, Field(pattern=r"^candidate_compare-v[1-9][0-9]*$")]
    prompt_hash: Digest
    schema_hash: Digest
    packet_hash: Digest
    rendered_hash: Digest | None
    coverage: Annotated[tuple[Digest, ...], Field(min_length=1)]
    trigger: Literal["INITIAL"]
    sent: bool
    local_input: Positive | None
    reserved_output: Positive
    provider_input: Count | None
    provider_output: Count | None
    status: Verdict
    elapsed_ms: Milliseconds


class AdviceTelemetry(DomainModel):
    """Client time includes preflight, excluding queueing and adapter validation."""

    version: Literal["worker-comparison-v1"]
    timing_scope: Literal["client_attempts"]
    model_pin: Digest
    mode: Literal["http"]
    model_revision: Digest
    server: Annotated[str, Field(pattern=r"^b[0-9]+-[0-9a-f]+$")]
    model_name: Annotated[str, Field(pattern=r"^qwen-m2-[0-9a-f]{64}$")]
    template_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    tokenizer: Digest
    settings: Limits
    generation: Generation
    cache_hits: Zero
    calls: Count
    splits: Zero
    followups: Zero
    blocked: Count
    transport_retries: Zero
    schema_repairs: Zero
    peak_input: Count
    peak_request: Count
    input_tokens: Count
    charged_tokens: Count
    provider_input: Count | None
    provider_output: Count | None
    elapsed_ms: Milliseconds
    attempts: Annotated[tuple[ModelAttempt, ...], Field(max_length=1)]

    @model_validator(mode="after")
    def check_totals(self):
        limits = self.settings
        attempt = self.attempts[0] if self.attempts else None
        sent = attempt if attempt and attempt.sent else None
        if (
            limits.model_output_reserve > limits.model_output_limit
            or limits.model_output_reserve >= limits.model_context_window
            or self.tokenizer != self.model_revision
            or self.model_name != "qwen-m2-" + self.model_revision.removeprefix("sha256:")
        ):
            raise ValueError("Unexpected worker model profile")
        if attempt and (
            attempt.model_revision != self.model_revision
            or attempt.reserved_output != limits.model_output_reserve
            or (attempt.local_input is None) != (attempt.rendered_hash is None)
            or (sent and attempt.local_input is None)
            or (
                not sent
                and (attempt.provider_input is not None or attempt.provider_output is not None)
            )
            or (
                attempt.provider_output is not None
                and attempt.provider_output > attempt.reserved_output
            )
        ):
            raise ValueError("Inconsistent model attempt")
        count = sent.local_input if sent else 0
        charged = count + sent.reserved_output if sent else 0
        if (
            self.calls != int(sent is not None)
            or self.blocked != len(self.attempts) - self.calls
            or self.elapsed_ms != (attempt.elapsed_ms if attempt else 0)
            or self.peak_input != count
            or self.input_tokens != count
            or self.peak_request != charged
            or self.charged_tokens != charged
            or count > limits.model_input_limit
            or charged > min(limits.model_context_window, limits.model_order_token_limit)
            or self.provider_input != (sent.provider_input if sent else 0)
            or self.provider_output != (sent.provider_output if sent else 0)
        ):
            raise ValueError("Inconsistent worker model totals")
        return self


def _binding(attempt, preparation, result):
    # Only the worker with this live lease can attach the comparison. On
    # restart the database and content-addressed checkpoint pin the bytes.
    data = canonical_json(
        (
            attempt.run_id,
            attempt.attempt_id,
            attempt.input_hash,
            attempt.model_pin,
            preparation.preparation_hash,
            result.model_dump(mode="json", exclude={"attempt_binding"}),
        )
    )
    return hmac.digest(attempt.token.bytes, data, "sha256").hex()


def bind(attempt, preparation, result):
    return result.model_copy(update={"attempt_binding": _binding(attempt, preparation, result)})


def matches(attempt, preparation, result):
    return result.attempt_binding is not None and hmac.compare_digest(
        result.attempt_binding, _binding(attempt, preparation, result)
    )
