"""One optional comparison. Its result is outside every domain input."""

from busconfig.domain.serialization import canonical_hash
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.models.compare import COMPARE, compare_with_model
from busconfig.models.endpoint import CHAT_HASH, SERVER, WEIGHTS
from busconfig.settings import Settings
from busconfig.workflow.records import Advice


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
            model,
            WEIGHTS,
            SERVER,
            CHAT_HASH,
            COMPARE.name,
            COMPARE.prompt,
            COMPARE.output.model_json_schema(),
        )
    )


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
        status = exc.code
    except Exception:
        # Failure of this optional dependency cannot veto the actual order.
        status = "MODEL_ERROR"
    attempts = client.attempts if client else ()
    return Advice(
        function_id=packet.context.function_id,
        packet_hash=canonical_hash(packet),
        status=status,
        attempts=len(attempts),
        calls=sum(a.sent for a in attempts),
        request_id=attempts[-1].request_id if attempts else None,
        comparison=comparison,
    )
