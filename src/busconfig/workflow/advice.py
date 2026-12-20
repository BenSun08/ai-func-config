"""One optional comparison. Its result is outside every domain input."""

from dataclasses import asdict

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.models import endpoint
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.models.compare import COMPARE, compare_with_model
from busconfig.settings import Settings
from busconfig.workflow.records import Advice
from busconfig.workflow.telemetry import AdviceTelemetry, failure_code

PROFILE = "worker-comparison-v1"


def bounded(settings):
    if settings is None or settings.model_mode != "http":
        return None
    values = settings.model_dump()
    values.update(
        model_order_call_limit=1,
        model_transport_retries=0,
        model_schema_repairs=0,
        evidence_followups=0,
        model_timeout_seconds=min(settings.model_timeout_seconds, 30.0),
    )
    return Settings.model_validate(values)


def pin(settings):
    if settings is None:
        return None
    model = {
        name: value for name, value in settings.model_dump().items() if name.startswith("model_")
    }
    return canonical_hash(
        (
            PROFILE,
            model,
            endpoint.WEIGHTS,
            endpoint.SERVER,
            endpoint.CHAT_HASH,
            endpoint.GENERATION,
            COMPARE.name,
            COMPARE.prompt,
            COMPARE.output.model_json_schema(),
        )
    )


def _telemetry(client, expected, status):
    report = client.report()
    if canonical_json(report["attempts"]) != canonical_json([asdict(a) for a in client.attempts]):
        raise ValueError("Report differs from measured attempts")
    if status == "MODEL_ERROR" and report["attempts"]:
        # Unexpected exceptions may leave a provisional client status.
        report["attempts"][-1]["status"] = status
    report["attempts"] = tuple(report["attempts"])
    trace = AdviceTelemetry(
        version=PROFILE, timing_scope="client_attempts", model_pin=expected, **report
    )
    if (
        trace.model_revision != endpoint.WEIGHTS
        or trace.server != endpoint.SERVER
        or trace.template_hash != endpoint.CHAT_HASH
        or trace.generation.model_dump() != endpoint.GENERATION
        or any(
            getattr(client.settings, key) != value
            for key, value in trace.settings.model_dump().items()
        )
        or pin(client.settings) != expected
    ):
        raise ValueError("Report differs from pinned profile")
    return trace


def advise(settings, expected, preparation):
    if pin(settings) != expected:
        return Advice(status="MODEL_PROFILE_MISMATCH")
    packet = next(
        (
            p
            for _, p in sorted(preparation.packets.items())
            if p.assessments and p.context.requirements
        ),
        None,
    )
    if packet is None:
        return Advice(status="NO_COMPARISON")
    client = None
    comparison = None
    try:
        client = ModelClient(settings)
        comparison = compare_with_model(packet, client)
        status = "VALID_PROPOSAL"
    except ModelFailure as exc:
        status = failure_code(exc.code)
    except Exception:
        # Failure of this optional dependency cannot veto the actual order.
        status = "MODEL_ERROR"
    identity = dict(function_id=packet.context.function_id, packet_hash=canonical_hash(packet))
    if client is None:
        return Advice(**identity, status=status)
    attempts = client.attempts
    try:
        telemetry = _telemetry(client, expected, status)
        return Advice(
            **identity,
            status=status,
            attempts=len(attempts),
            calls=sum(a.sent for a in attempts),
            request_id=attempts[-1].request_id if attempts else None,
            comparison=comparison,
            telemetry=telemetry,
        )
    except Exception:
        # An incompatible diagnostic must neither escape nor veto the order.
        return Advice(
            **identity,
            status="MODEL_ERROR",
            attempts=len(attempts),
            calls=sum(a.sent for a in attempts),
        )
