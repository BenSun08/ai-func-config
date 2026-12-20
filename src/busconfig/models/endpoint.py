"""Pinned llama.cpp protocol. No credentials, ambient proxies, redirects or tool use."""

import hashlib
import json
import re
import time
from contextlib import closing
from dataclasses import dataclass

import httpx

from busconfig.domain.diagnostics import public_issue_code
from busconfig.domain.serialization import canonical_hash, reject_duplicate_json_keys
from busconfig.settings import Settings

SERVER = "b13170-b03a763b5"
CHAT_HASH = "4e9918361c284a93880606d182d64da6a9fe97cdc1f5c5a78c1c8840444246fc"
WEIGHTS = "sha256:74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
SERVED = "qwen-m2-" + WEIGHTS.removeprefix("sha256:")
GENERATION = {"temperature": 0, "seed": 11, "cache_prompt": False}
MAX_RESPONSE = 2_000_000


class ModelFailure(ValueError):
    """Safe issue code at the inference boundary. Never expose backend exception text."""

    def __init__(self, code: str, request_id: str | None = None):
        self.code = code
        self.request_id = request_id
        super().__init__(code)

    @property
    def public_code(self) -> str:
        return public_issue_code(self.code)


@dataclass(frozen=True)
class Reply:
    content: str
    provider_input: int | None = None
    provider_output: int | None = None
    status: str | None = None


def _remaining(end: float) -> float:
    seconds = end - time.monotonic()
    if seconds <= 0:
        raise ModelFailure("MODEL_TIMEOUT")
    return seconds


class Endpoint:
    """One process-local connection per attempt, including tokenizer preflight."""

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None):
        base = settings.model_base_url or ""
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/v1", base)
        if not match or int(match[1]) > 65535 or settings.model_name != SERVED:
            raise ModelFailure("ENDPOINT_UNSUPPORTED")
        self.root = base.removesuffix("/v1")
        self.settings = settings
        self.transport = transport

    def connection(self):
        return httpx.Client(
            base_url=self.root,
            transport=self.transport,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept-Encoding": "identity"},
        )

    def _json(self, connection, end, path, body=None, *, dispatched=None):
        method = "GET" if body is None else "POST"
        try:
            request = connection.build_request(method, path, json=body)
            # Serialization and tokenizer preflight share the attempt deadline.
            request.extensions["timeout"] = httpx.Timeout(_remaining(end)).as_dict()
            if dispatched is not None:
                dispatched()
            with closing(connection.send(request, stream=True)) as response:
                if response.status_code in {408, 429, 500, 502, 503, 504}:
                    raise ModelFailure("MODEL_UNAVAILABLE")
                if response.status_code != 200:
                    raise ModelFailure("ENDPOINT_REJECTED")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ModelFailure("INVALID_ENVELOPE")
                raw = bytearray()
                for part in response.iter_bytes():
                    _remaining(end)
                    if len(raw) + len(part) > MAX_RESPONSE:
                        raise ModelFailure("INVALID_ENVELOPE")
                    raw.extend(part)
            _remaining(end)
            reject_duplicate_json_keys(raw)
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise ModelFailure("INVALID_ENVELOPE")
            return value
        except ModelFailure:
            raise
        except (ValueError, RecursionError, UnicodeError, OverflowError):
            raise ModelFailure("INVALID_ENVELOPE") from None

    def measure(self, connection, end, messages):
        models = self._json(connection, end, "/v1/models").get("data")
        if not isinstance(models, list) or not any(
            isinstance(m, dict) and m.get("id") == SERVED for m in models
        ):
            raise ModelFailure("ENDPOINT_DRIFT")
        props = self._json(connection, end, "/props")
        template = props.get("chat_template")
        defaults = props.get("default_generation_settings")
        window = defaults.get("n_ctx") if isinstance(defaults, dict) else None
        if (
            props.get("build_info") != SERVER
            or type(window) is not int
            or window < self.settings.model_context_window
            or not isinstance(template, str)
            or hashlib.sha256(template.encode()).hexdigest() != CHAT_HASH
        ):
            raise ModelFailure("ENDPOINT_DRIFT")
        prompt = self._json(connection, end, "/apply-template", {"messages": messages}).get(
            "prompt"
        )
        if not isinstance(prompt, str) or not prompt:
            raise ModelFailure("TOKENIZER_UNAVAILABLE")
        tokens = self._json(
            connection,
            end,
            "/tokenize",
            {"content": prompt, "add_special": True, "parse_special": True},
        ).get("tokens")
        if (
            not isinstance(tokens, list)
            or not tokens
            or not all(type(t) is int and t >= 0 for t in tokens)
        ):
            raise ModelFailure("TOKENIZER_UNAVAILABLE")
        return len(tokens), canonical_hash(prompt)

    def infer(self, connection, end, messages, schema, *, dispatched):
        payload = {
            "model": SERVED,
            "messages": messages,
            **GENERATION,
            "max_tokens": self.settings.model_output_reserve,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "data", "strict": True, "schema": schema},
            },
        }
        data = self._json(connection, end, "/v1/chat/completions", payload, dispatched=dispatched)
        choices = data.get("choices")
        if (
            data.get("model") != SERVED
            or not isinstance(data.get("id"), str)
            or not data["id"].strip()
            or not isinstance(choices, list)
            or len(choices) != 1
            or not isinstance(choices[0], dict)
        ):
            raise ModelFailure("INVALID_ENVELOPE")
        message = choices[0].get("message")
        if (
            not isinstance(message, dict)
            or message.get("role") != "assistant"
            or message.get("tool_calls")
            or message.get("function_call")
            or message.get("refusal")
            or not isinstance(message.get("content"), str)
        ):
            raise ModelFailure("INVALID_ENVELOPE")
        usage = data.get("usage", {})
        if not isinstance(usage, dict):
            raise ModelFailure("INVALID_ENVELOPE")
        counts = usage.get("prompt_tokens"), usage.get("completion_tokens")
        for count in counts:
            if count is not None and (type(count) is not int or count < 0):
                raise ModelFailure("INVALID_ENVELOPE")
        if counts[1] is not None and counts[1] > self.settings.model_output_reserve:
            raise ModelFailure("INVALID_ENVELOPE")
        status = None if choices[0].get("finish_reason") == "stop" else "INCOMPLETE_RESPONSE"
        return Reply(message["content"], *counts, status)
