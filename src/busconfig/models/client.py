"""One client instance owns one order budget. Only complete() sends model work."""

import json
import time
from collections import Counter
from collections.abc import Callable, Iterable
from contextlib import nullcontext
from dataclasses import asdict, dataclass, replace
from threading import Lock
from uuid import uuid4

import httpx

from busconfig.domain.contracts import DomainModel, ModelRequest, ModelResponse
from busconfig.domain.diagnostics import public_issue_code
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.models import endpoint
from busconfig.models.endpoint import Endpoint, ModelFailure, Reply
from busconfig.settings import Settings

_INFERENCE = Lock()
_RETRYABLE = {"MODEL_TIMEOUT", "MODEL_UNAVAILABLE"}
_REPAIR = "\nReturn one valid JSON object matching the schema. No surrounding text."
type Script = Iterable[str | Exception] | Callable[[ModelRequest], str]


@dataclass(frozen=True)
class Contract:
    name: str
    prompt: str
    output: type[DomainModel]


@dataclass(frozen=True)
class Attempt:
    request_id: str
    attempt_id: str
    model_revision: str
    contract: str
    prompt_hash: str
    schema_hash: str
    packet_hash: str
    rendered_hash: str | None
    coverage: tuple[str, ...]
    trigger: str
    sent: bool
    local_input: int | None
    reserved_output: int
    provider_input: int | None
    provider_output: int | None
    status: str
    elapsed_ms: float

    @property
    def public_code(self) -> str:
        return public_issue_code(self.status)


def _messages(contract: Contract, request: ModelRequest, repair: bool):
    system = contract.prompt + "\nSchema " + canonical_json(request.allowed_schema).decode()
    if repair:
        system += _REPAIR
    # Do not let special-token spellings in source text become chat framing.
    body = canonical_json(request.payload).decode().replace("<", r"\u003c").replace(">", r"\u003e")
    return [{"role": "system", "content": system}, {"role": "user", "content": body}]


class ModelClient:
    """Call request() to bind the trusted contract, then complete() exactly once."""

    def __init__(
        self,
        settings: Settings,
        *,
        fake: Script | None = None,
        transport: httpx.BaseTransport | None = None,
    ):
        self.settings = Settings.model_validate(settings.model_dump())
        self._endpoint = None
        self._fake = None
        if settings.model_mode == "http":
            self._endpoint = Endpoint(self.settings, transport)
        if settings.model_mode == "fake" and fake is not None:
            self._fake = fake if callable(fake) else iter(fake)
        if (fake is not None and settings.model_mode != "fake") or (
            transport is not None and settings.model_mode != "http"
        ):
            raise ModelFailure("ENDPOINT_UNSUPPORTED")
        self._pending: dict[str, tuple[str, Contract]] = {}
        self._attempts: list[Attempt] = []
        self._followups = Counter()
        self._splits = 0
        self._charged = 0
        self._calls = 0

    @property
    def revision(self):
        return {"fake": "scripted-v1", "disabled": "disabled", "http": endpoint.WEIGHTS}[
            self.settings.model_mode
        ]

    @property
    def attempts(self):
        return tuple(self._attempts)

    def request(
        self,
        contract: Contract,
        payload,
        *,
        packet_hash: str | None = None,
        coverage: tuple[str, ...] = (),
        followup_for: str | None = None,
    ) -> ModelRequest:
        request = ModelRequest(
            request_id=uuid4().hex,
            allowed_schema=contract.output.model_json_schema(),
            payload=json.loads(canonical_json(payload)),
            execution_settings={
                "contract": contract.name,
                "prompt_hash": canonical_hash(contract.prompt),
                "packet_hash": packet_hash or canonical_hash(payload),
                "coverage": coverage,
                "followup_for": followup_for,
                "output_reserve": self.settings.model_output_reserve,
                "generation": endpoint.GENERATION,
                "revision": self.revision,
            },
        )
        self._pending[request.request_id] = canonical_hash(request), contract
        return request

    def complete(self, request: ModelRequest) -> ModelResponse:
        with _INFERENCE:
            bound = self._pending.pop(request.request_id, None)
            if bound is None or canonical_hash(request) != bound[0]:
                raise ModelFailure("UNBOUND_REQUEST")
            target = request.execution_settings["followup_for"]
            if target is not None:
                if self._followups[target] >= self.settings.evidence_followups:
                    raise ModelFailure("FOLLOWUP_EXHAUSTED", request.request_id)
                self._followups[target] += 1
            retries = repairs = 0
            trigger = "FOLLOWUP" if target else "INITIAL"
            while True:
                try:
                    return self._attempt(bound[1], request, trigger, bool(repairs))
                except ModelFailure as exc:
                    if exc.code in _RETRYABLE and retries < self.settings.model_transport_retries:
                        time.sleep(0.05 * 2**retries)
                        retries += 1
                        trigger = "TRANSPORT_RETRY"
                    elif (
                        exc.code == "INVALID_SCHEMA"
                        and repairs < self.settings.model_schema_repairs
                    ):
                        repairs += 1
                        trigger = "SCHEMA_REPAIR"
                    else:
                        raise ModelFailure(exc.code, request.request_id) from None

    def _check_budget(self, tokens: int):
        s = self.settings
        size = tokens + s.model_output_reserve
        if tokens > s.model_input_limit or size > s.model_context_window:
            raise ModelFailure("REQUEST_TOO_LARGE")
        if (
            self._calls >= s.model_order_call_limit
            or self._charged + size > s.model_order_token_limit
        ):
            raise ModelFailure("ORDER_BUDGET_EXHAUSTED")

    def _scripted(self, request):
        if self._fake is None:
            raise ModelFailure("MODEL_UNAVAILABLE")
        if callable(self._fake):
            reply = self._fake(request)
        else:
            reply = next(self._fake, ModelFailure("MODEL_UNAVAILABLE"))
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply)

    def _attempt(self, contract, request, trigger, repair):
        start = time.monotonic()
        end = start + self.settings.model_timeout_seconds
        model = self._endpoint
        settings = request.execution_settings
        sent = False
        count = rendered = finished = None

        def dispatched():
            nonlocal sent
            # One handoff consumes the entire reservation, even on transport failure.
            sent = True
            self._calls += 1
            self._charged += count + self.settings.model_output_reserve

        reply = Reply("")
        status = "MODEL_DISABLED"
        try:
            if self.settings.model_mode == "disabled":
                raise ModelFailure(status)
            messages = _messages(contract, request, repair)
            with model.connection() if model else nullcontext() as connection:
                if model:
                    count, rendered = model.measure(connection, end, messages)
                else:
                    count, rendered = len(canonical_json(messages)), canonical_hash(messages)
                self._check_budget(count)
                if model:
                    schema = request.model_dump(mode="json")["allowed_schema"]
                    received = model.infer(connection, end, messages, schema, dispatched=dispatched)
                else:
                    dispatched()
                    received = self._scripted(request)
            # Require a clean transport exit. A failed close still consumes the
            # dispatched reservation, but there is no accepted reply or usage.
            reply = received
            finished = time.monotonic()
            if finished >= end:
                raise ModelFailure("MODEL_TIMEOUT")
            if reply.provider_input is not None and reply.provider_input != count:
                raise ModelFailure("TOKEN_COUNT_MISMATCH")
            if reply.status:
                raise ModelFailure(reply.status)
            # Successful envelopes continue on the same clock through decoding.
            finished = None
            try:
                value = contract.output.model_validate_json(reply.content)
                response = ModelResponse(
                    request_id=request.request_id,
                    response_id=uuid4().hex,
                    model_revision=self.revision,
                    content=value.model_dump(mode="json"),
                )
            except (ValueError, TypeError, OverflowError, RecursionError):
                finished = time.monotonic()
                if finished >= end:
                    raise ModelFailure("MODEL_TIMEOUT") from None
                raise ModelFailure("INVALID_SCHEMA") from None
            finished = time.monotonic()
            if finished >= end:
                raise ModelFailure("MODEL_TIMEOUT")
            status = "VALID_SCHEMA"
            return response
        except ModelFailure as exc:
            status = exc.code
            raise
        except httpx.TimeoutException:
            status = "MODEL_TIMEOUT"
            raise ModelFailure(status) from None
        except (httpx.HTTPError, OSError):
            status = "MODEL_UNAVAILABLE"
            raise ModelFailure(status) from None
        except (UnicodeError, RecursionError, OverflowError):
            status = "INVALID_ENVELOPE"
            raise ModelFailure(status) from None
        finally:
            if finished is None:
                finished = time.monotonic()
            self._attempts.append(
                Attempt(
                    request_id=request.request_id,
                    attempt_id=uuid4().hex,
                    model_revision=self.revision,
                    contract=contract.name,
                    prompt_hash=settings["prompt_hash"],
                    schema_hash=canonical_hash(request.allowed_schema),
                    packet_hash=settings["packet_hash"],
                    rendered_hash=rendered,
                    coverage=settings["coverage"],
                    trigger=trigger,
                    sent=sent,
                    local_input=count,
                    reserved_output=self.settings.model_output_reserve,
                    provider_input=reply.provider_input,
                    provider_output=reply.provider_output,
                    status=status,
                    elapsed_ms=round((finished - start) * 1000, 3),
                )
            )

    def record_validation(self, response: ModelResponse, failure: str | None = None):
        """Attach the adapter verdict separately from syntactic acceptance."""
        for index in range(len(self._attempts) - 1, -1, -1):
            item = self._attempts[index]
            if item.request_id == response.request_id and item.status == "VALID_SCHEMA":
                self._attempts[index] = replace(item, status=failure or "VALID_PROPOSAL")
                return
        raise ModelFailure("UNBOUND_RESPONSE")

    def record_split(self):
        self._splits += 1

    def report(self):
        sent = [a for a in self.attempts if a.sent]

        def provider_total(name):
            values = [getattr(a, name) for a in sent]
            return None if None in values else sum(values)

        mode = self.settings.model_mode
        return {
            "mode": mode,
            "model_revision": self.revision,
            "server": endpoint.SERVER if self._endpoint else mode,
            "model_name": endpoint.SERVED if self._endpoint else mode,
            "template_hash": endpoint.CHAT_HASH if self._endpoint else None,
            "tokenizer": endpoint.WEIGHTS
            if self._endpoint
            else ("canonical-json-utf8-bytes-v1" if mode == "fake" else None),
            "settings": {
                name: getattr(self.settings, name)
                for name in (
                    "model_context_window",
                    "model_input_limit",
                    "model_output_reserve",
                    "model_output_limit",
                    "model_order_call_limit",
                    "model_order_token_limit",
                    "model_timeout_seconds",
                    "model_transport_retries",
                    "model_schema_repairs",
                    "model_concurrency",
                    "evidence_followups",
                )
            },
            "generation": dict(endpoint.GENERATION),
            "cache_hits": 0,
            "calls": len(sent),
            "splits": self._splits,
            "followups": sum(self._followups.values()),
            "blocked": len(self.attempts) - len(sent),
            "transport_retries": sum(a.trigger == "TRANSPORT_RETRY" for a in self.attempts),
            "schema_repairs": sum(a.trigger == "SCHEMA_REPAIR" for a in self.attempts),
            "peak_input": max((a.local_input for a in sent), default=0),
            "peak_request": max((a.local_input + a.reserved_output for a in sent), default=0),
            "input_tokens": sum(a.local_input for a in sent),
            "charged_tokens": self._charged,
            "provider_input": provider_total("provider_input"),
            "provider_output": provider_total("provider_output"),
            "elapsed_ms": round(sum(a.elapsed_ms for a in self.attempts), 3),
            "attempts": [asdict(a) for a in self.attempts],
        }


class _Flag(DomainModel):
    flag: bool


def probe(client: ModelClient):
    """Exercise tokenizer, chat framing, response schema and a known value."""
    contract = Contract("probe-v1", "Answer in JSON. Return flag true.", _Flag)
    response = client.complete(client.request(contract, {"answer": True}))
    if response.content["flag"] is not True:
        client.record_validation(response, "PROBE_FAILED")
        raise ModelFailure("PROBE_FAILED", response.request_id)
    client.record_validation(response)
    return response
