"""Per-run local policy and evidence checks around optional, advisory comparisons."""

import re
from dataclasses import dataclass
from queue import Empty, Queue
from threading import Thread
from time import monotonic
from typing import Literal

from busconfig.desktop import provider
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import Connection
from busconfig.desktop.store import decode
from busconfig.domain.contracts import DomainModel
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.models.contracts import ModelFailure, require_coverage

LIMITS = {
    "candidates": 48,
    "checks": 160,
    "input": 16384,
    "output": provider.LIMIT,
    "seconds": provider.TIMEOUT,
    "tokens": 4096,
    "calls": 1,
}
PROMPT = (
    "Compare each candidate using only its listed required checks. Return JSON "
    '{"comparisons":[{"candidate":"C1","evidence":["E1"],"result":"SUPPORT"}]}. '
    "Include each candidate and every evidence ID for it exactly once. "
    "REJECT for any FAIL, SUPPORT for an eligible candidate with a PASS and all checks "
    "PASS or NOT_APPLICABLE, otherwise REVIEW. No additional fields."
)


class Claim(DomainModel):
    candidate: str
    evidence: tuple[str, ...]
    result: Literal["SUPPORT", "REJECT", "REVIEW"]


class Proposal(DomainModel):
    comparisons: tuple[Claim, ...]


def settings(command, version):
    if command.mode == "disabled":
        if any((command.endpoint, command.model, command.credential_ref, command.allow_redacted)):
            raise Fault("INVALID_CONNECTION")
        return {"mode": "disabled"}
    if command.credential_ref and (
        not re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,31}", command.credential_ref)
        or provider.looks_secret(command.credential_ref)
    ):
        raise Fault("INVALID_CREDENTIAL_REF")
    if (
        not provider.MODEL.fullmatch(command.model or "")
        or ".." in command.model
        or ":/" in command.model
        or provider.looks_secret(command.model)
    ):
        raise Fault("INVALID_MODEL")
    return {
        "mode": command.mode,
        "version": version,
        "model": command.model,
        "endpoint": provider.endpoint(command.endpoint, command.mode),
        "allow_redacted": command.allow_redacted,
        "credential_ref": command.credential_ref,
    }


def configure(store, command):
    config = settings(command, canonical_hash(command.key))
    store.db.execute("UPDATE project SET connection=?", (canonical_json(config).decode(),))
    return {
        "connection": config,
        "credential_name": provider.credential_name(config)
        if config.get("credential_ref")
        else None,
    }


def verify_pin(config):
    if not isinstance(config, dict):
        raise Fault("INVALID_CONNECTION")
    current = profile(
        {k: v for k, v in config.items() if k in Connection.model_fields or k == "version"}
    )
    if canonical_hash(current) != canonical_hash(config):
        raise Fault("INVALID_CONNECTION")
    return current


def profile(connection):
    if connection == {"mode": "disabled"}:
        return connection
    try:
        fields = dict(connection)
        version = fields.pop("version")
        if not isinstance(version, str) or not re.fullmatch("sha256:[0-9a-f]{64}", version):
            raise Fault("INVALID_CONNECTION")
        command = Connection.model_validate(fields)
        if settings(command, version) != connection:
            raise Fault("INVALID_CONNECTION")
    except (KeyError, ValueError, TypeError) as exc:
        raise Fault("INVALID_CONNECTION") from exc
    return {
        **connection,
        "adapter": "chat-completions-v1",
        "policy": "verified-labels-v1",
        "prompt": canonical_hash(PROMPT),
        "schema": canonical_hash(Proposal.model_json_schema()),
        "limits": LIMITS,
    }


@dataclass(frozen=True)
class Packet:
    body: bytes
    # Identifying keys are available exclusively for validating the local receipt.
    candidates: dict


def packet(connection, draft):
    fields = []
    index = {}
    total = 0
    for _, group in sorted(draft.preparation.packets.items()):
        for item in group.assessments:
            key = f"C{len(index) + 1}"
            evidence = {}
            statuses = []
            for check in item.checks:
                if check.decision_role != "REQUIRED_CONDITION":
                    continue
                total += 1
                state = (
                    check.outcome
                    if (check.independently_supported or check.proven_failure)
                    else "UNKNOWN"
                )
                alias = f"E{total}"
                evidence[alias] = check.check_id
                statuses.append([alias, state])
            if not evidence or total > LIMITS["checks"] or len(index) >= LIMITS["candidates"]:
                raise Fault("REDACTION_LIMIT")
            states = {s for _, s in statuses}
            recommendation = "REVIEW"
            if "FAIL" in states:
                recommendation = "REJECT"
            elif item.eligible and "PASS" in states and states <= {"PASS", "NOT_APPLICABLE"}:
                recommendation = "SUPPORT"
            index[key] = (item.config_revision_id, evidence, recommendation)
            fields.append({"candidate": key, "eligible": item.eligible, "checks": statuses})
    if not index:
        raise Fault("NO_COMPARISON")
    body = canonical_json(
        {
            "model": connection["model"],
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": canonical_json(fields).decode()},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_tokens": LIMITS["tokens"],
            "stream": False,
        }
    )
    if len(body) > LIMITS["input"]:
        raise Fault("REDACTION_LIMIT")
    return Packet(body, index)


def validate(data, expected):
    try:
        proposal = Proposal.model_validate_json(canonical_json(data))
        require_coverage([r.candidate for r in proposal.comparisons], expected, "UNKNOWN_CANDIDATE")
        for row in proposal.comparisons:
            _, refs, verified = expected[row.candidate]
            require_coverage(row.evidence, refs, "UNKNOWN_EVIDENCE")
            if row.result != verified:
                raise Fault("UNSUPPORTED_PROPOSAL")
    except ModelFailure as exc:
        raise Fault("INVALID_COVERAGE") from exc
    except ValueError as exc:
        raise Fault("INVALID_RESPONSE") from exc
    return [
        {"choice": choice, "checks": list(refs.values()), "advice": finding}
        for choice, refs, finding in expected.values()
    ]


def parse(status, raw, expected):
    if 300 <= status < 400:
        raise Fault("REDIRECT")
    if status != 200:
        raise Fault("PROVIDER_REFUSED")
    if len(raw) > LIMITS["output"]:
        raise Fault("RESPONSE_LIMIT")
    try:
        response = decode(raw.decode("utf-8"))
        [one] = response["choices"]
        if one.get("finish_reason") != "stop" or one["message"].get("refusal"):
            raise Fault("PROVIDER_REFUSED")
        content = one["message"]["content"]
        if not isinstance(content, str):
            raise Fault("INVALID_RESPONSE")
        return validate(decode(content), expected)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        raise Fault("INVALID_RESPONSE") from exc


def bounded(action, seconds):
    """Limit wall time even for slow name resolution or a trickling response."""
    result = Queue(maxsize=1)

    def attempt():
        try:
            result.put((True, action()))
        except Exception as exc:
            result.put((False, exc))

    Thread(target=attempt, daemon=True, name="desktop-provider").start()
    try:
        ok, value = result.get(timeout=seconds)
    except Empty as exc:
        raise TimeoutError from exc
    if ok:
        return value
    raise value


def receipt(config, *, count=0, fallback=None, uncertain=False, elapsed=0, claims=None):
    result = {
        "intended": config["mode"],
        "effective": "disabled" if fallback else config["mode"],
        "dispatches": count,
        "fallback": fallback,
        "uncertain": uncertain,
        "elapsed_ms": elapsed,
        "comparisons": claims or [],
        "profile": canonical_hash(config),
    }
    return result


def headers(config, credentials):
    values = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Accept-Encoding": "identity",
        "Connection": "close",
    }
    if config["credential_ref"]:
        try:
            token = credentials.get(provider.credential_name(config))
        except Exception:
            raise Fault("CREDENTIAL_UNAVAILABLE") from None
        if not isinstance(token, str) or not re.fullmatch(r"[!-~]{1,2560}", token):
            raise Fault("CREDENTIAL_UNAVAILABLE")
        values["Authorization"] = "Bearer " + token
    elif config["mode"] == "external":
        raise Fault("CREDENTIAL_UNAVAILABLE")
    return values


def advise(runner, store, context, draft):
    app = runner.app
    config = context.manifest["connection"]
    identity = "advice:" + context.run

    def active():
        runner.active(store, context)

    def changed():
        return not matches(store, config)

    def fallback(reason):
        return receipt(config, fallback=reason)

    with app.lock:
        active()
        old = store.db.execute("SELECT status FROM dispatches WHERE id=?", (identity,)).fetchone()
    if not config.get("allow_redacted"):
        return fallback("REDACTION_DENIED")
    try:
        request = packet(config, draft)
    except Fault:
        return fallback("REDACTION_LIMIT")
    if not old:
        with app.lock:
            active()
            if changed():
                return fallback("SETTINGS_CHANGED")
        try:
            auth = headers(config, app.credentials)
            pin = bounded(lambda: app.transport.prepare(config), provider.TIMEOUT)
        except Fault as exc:
            return fallback(
                exc.code
                if exc.code in ("NETWORK_MISMATCH", "CREDENTIAL_UNAVAILABLE")
                else "UNAVAILABLE"
            )
        except Exception:
            return fallback("UNAVAILABLE")

    def send():
        with app.lock:
            active()
            if changed():
                return fallback("SETTINGS_CHANGED")
        start = monotonic()
        claims = None
        reason = None
        uncertain = False

        dispatched = False

        def authorize():
            nonlocal dispatched
            # A delayed TLS handshake may finish after cancellation or fallback.
            with app.lock:
                active()
                if changed():
                    raise Fault("SETTINGS_CHANGED")
                if monotonic() - start >= provider.TIMEOUT:
                    raise TimeoutError
                if dispatched:
                    raise Fault("DISPATCH_CONFLICT")
                dispatched = True

        try:
            status, raw = bounded(
                lambda: app.transport.send(pin, auth, request.body, authorize=authorize),
                provider.TIMEOUT,
            )
            if not dispatched:
                raise Fault("INVALID_RESPONSE")
            claims = parse(status, raw, request.candidates)
        except TimeoutError:
            reason = "TIMEOUT"
            uncertain = True
        except Fault as exc:
            reason = (
                exc.code
                if exc.code
                in {
                    "PROVIDER_REFUSED",
                    "REDIRECT",
                    "INVALID_RESPONSE",
                    "INVALID_COVERAGE",
                    "RESPONSE_LIMIT",
                    "UNSUPPORTED_PROPOSAL",
                }
                else "UNAVAILABLE"
            )
        except Exception:
            reason = "UNAVAILABLE"
            uncertain = True
        with app.lock:
            active()
            if changed():
                reason = "SETTINGS_CHANGED"
        return receipt(
            config,
            count=int(dispatched),
            fallback=reason,
            uncertain=dispatched and uncertain,
            elapsed=int((monotonic() - start) * 1000),
            claims=None if reason else claims,
        )

    try:
        return store.dispatch(
            identity,
            {
                "manifest": canonical_hash(context.manifest),
                "body": canonical_hash(request.body.decode()),
            },
            send,
            lock=app.lock,
            active=active,
        )
    except Fault as exc:
        if exc.code != "DISPATCH_UNCERTAIN":
            raise
        return receipt(config, count=1, fallback="DISPATCH_UNCERTAIN", uncertain=True)


def matches(store, config):
    try:
        return profile(store.state()["connection"]) == config
    except (Fault, ValueError):
        return False


def finalize(store, context, model):
    config = context.manifest["connection"]
    if config["mode"] == "disabled" or matches(store, config):
        return model
    return receipt(
        config,
        count=model["dispatches"],
        fallback="SETTINGS_CHANGED",
        uncertain=model["uncertain"],
        elapsed=model["elapsed_ms"],
    )


def replay(store, context, draft, recorded):
    """No provider work while reviewing, confirming, restoring or exporting."""
    config = context.manifest["connection"]
    if config["mode"] == "disabled":
        return {"intended": "disabled", "effective": "disabled", "dispatches": 0, "fallback": None}
    row = store.db.execute(
        "SELECT * FROM dispatches WHERE id=?", ("advice:" + context.run,)
    ).fetchone()
    if not row:
        if recorded["fallback"] not in {
            "REDACTION_DENIED",
            "REDACTION_LIMIT",
            "SETTINGS_CHANGED",
            "CREDENTIAL_UNAVAILABLE",
            "NETWORK_MISMATCH",
            "UNAVAILABLE",
        }:
            raise Fault("INVALID_ADVICE")
        return receipt(config, fallback=recorded["fallback"])
    request = packet(config, draft)
    signature = canonical_hash(
        {
            "manifest": canonical_hash(context.manifest),
            "body": canonical_hash(request.body.decode()),
        }
    )
    if row["request"] != signature:
        raise Fault("INVALID_ADVICE")
    if row["status"] == "uncertain":
        result = receipt(config, count=1, fallback="DISPATCH_UNCERTAIN", uncertain=True)
    elif row["status"] == "complete":
        result = store.load(row["receipt"])
        if not result["fallback"]:
            expected = [
                {"choice": choice, "checks": list(refs.values()), "advice": outcome}
                for choice, refs, outcome in request.candidates.values()
            ]
            checked = receipt(config, count=1, elapsed=result["elapsed_ms"], claims=expected)
        else:
            if result["fallback"] not in {
                "SETTINGS_CHANGED",
                "TIMEOUT",
                "PROVIDER_REFUSED",
                "REDIRECT",
                "INVALID_RESPONSE",
                "INVALID_COVERAGE",
                "RESPONSE_LIMIT",
                "UNSUPPORTED_PROPOSAL",
                "UNAVAILABLE",
            } or result["dispatches"] not in (0, 1):
                raise Fault("INVALID_ADVICE")
            checked = receipt(
                config,
                count=result["dispatches"],
                fallback=result["fallback"],
                uncertain=result["uncertain"],
                elapsed=result["elapsed_ms"],
            )
        if canonical_hash(result) != canonical_hash(checked):
            raise Fault("INVALID_ADVICE")
    else:
        raise Fault("INVALID_ADVICE")
    if recorded["fallback"] == "SETTINGS_CHANGED":
        return receipt(
            config,
            count=result["dispatches"],
            fallback="SETTINGS_CHANGED",
            uncertain=result["uncertain"],
            elapsed=result["elapsed_ms"],
        )
    return result
