"""Check first-seal advice measurements with an offline transport and a development packet."""

import gzip
from time import monotonic
from types import SimpleNamespace

import httpx
import pytest

from busconfig.domain.contracts import EvidencePacket
from busconfig.models import client
from busconfig.models.compare import compare_with_model
from busconfig.models.endpoint import SERVED, Endpoint, ModelFailure
from evals.runners import advisory
from evals.runners.references import encode, read_json
from tests.acceptance import test_evaluation_capture
from tests.acceptance.test_advisory_journal import _setup

development_bundle = test_evaluation_capture.bundle


@pytest.fixture(scope="module")
def baseline(development_bundle):
    return advisory.capture(development_bundle, "E01", "function", limit=20, audit=False)


def _observe(monkeypatch, baseline, status, counts=(13, 2)):
    settings = advisory.SETTINGS
    raw = baseline["source"]["preparation"]["packets"]["F-LEVEL"]
    packet = EvidencePacket.model_validate_json(encode(raw))
    monkeypatch.setattr(Endpoint, "measure", lambda *args: (13, advisory.key("synthetic")))

    def respond(request):
        assert request.url.path == "/v1/chat/completions"
        if status == "ENDPOINT_REJECTED":
            return httpx.Response(400)
        if status == "INVALID_ENVELOPE":
            return httpx.Response(200, json={"usage": {"prompt_tokens": 13}})
        content = (
            "{" if status == "INVALID_SCHEMA" else '{"function_id":"foreign","comparisons":[]}'
        )
        choice = dict(
            message=dict(role="assistant", content=content),
            finish_reason="length" if status == "INCOMPLETE_RESPONSE" else "stop",
        )
        usage = dict(prompt_tokens=counts[0], completion_tokens=counts[1])
        return httpx.Response(200, json=dict(id="id", model=SERVED, choices=[choice], usage=usage))

    class Transport(httpx.MockTransport):
        def close(self):
            super().close()
            if status == "MODEL_UNAVAILABLE":
                raise OSError("Failure closing the connection after receipt")

    if status == "MODEL_TIMEOUT":
        start = monotonic()
        late = start + settings.model_timeout_seconds + 0.00000025
        clock = iter((start, late, late))
        monkeypatch.setattr(client, "time", SimpleNamespace(monotonic=clock.__next__))

    model = client.ModelClient(settings, transport=Transport(respond))
    with pytest.raises(ModelFailure, match=status):
        compare_with_model(packet, model)
    usage = model.report()
    elapsed = round(usage["elapsed_ms"] * 1e6) + 1_000_000
    advice = dict(
        profile=advisory.pin(settings),
        status=status,
        proposal=None,
        suggestion=None,
        elapsed_ns=elapsed,
        usage=usage,
    )
    clocks = baseline["usage"]
    return dict(
        baseline, usage=dict(clocks, process_ns=clocks["process_ns"] + elapsed), advice=advice
    )


def _counters(record, counts):
    usage = record["advice"]["usage"]
    for item in (usage, usage["attempts"][0]):
        item["provider_input"], item["provider_output"] = counts


@pytest.mark.parametrize("status", ["ENDPOINT_REJECTED", "INVALID_ENVELOPE"])
@pytest.mark.parametrize("counts", [(13, 2), (13, None), (None, 2), (None, 0)])
def test_pre_reply_failure_cannot_report_provider_counts(monkeypatch, baseline, status, counts):
    record = _observe(monkeypatch, baseline, status)
    usage = advisory.verify_pair(baseline, record)["usage"]
    assert usage["calls"] == 1 and usage["charged_tokens"] == 525
    assert usage["provider_input"] is usage["provider_output"] is None
    _counters(record, counts)
    with pytest.raises(ValueError, match="provider usage"):
        advisory.verify_pair(baseline, record)


def test_resealed_rejections_cannot_create_a_summary(monkeypatch, tmp_path, baseline):
    out = _setup(monkeypatch, tmp_path)
    monkeypatch.setattr(advisory, "_baseline", lambda *args: baseline)

    def capture(*args, **kwargs):
        record = _observe(monkeypatch, baseline, "ENDPOINT_REJECTED")
        _counters(record, (13, 2))
        return record

    monkeypatch.setattr(advisory, "capture", capture)
    with pytest.raises(ValueError, match="provider usage"):
        advisory.run(out)
    data = read_json(gzip.decompress((out / "observations.json.gz").read_bytes()))
    advisory.verify_journal(out, data)
    assert not (out / "summary.json").exists()


def _audit(monkeypatch, baseline, *records):
    rows = {str(i): r for i, r in enumerate(records)}
    monkeypatch.setattr(advisory, "SPLITS", ("development",))
    monkeypatch.setattr(advisory, "_orders", lambda split: rows)
    monkeypatch.setattr(advisory, "_baseline", lambda *args: baseline)
    document = dict(software={}, inputs={}, observations=dict(development=rows))
    return advisory.audit(document, {}, revision={})["development"]["totals"]


@pytest.mark.parametrize("status", ["INVALID_FUNCTION_ID", "INVALID_SCHEMA", "INCOMPLETE_RESPONSE"])
def test_observed_inference_does_not_require_a_valid_suggestion(monkeypatch, baseline, status):
    record = _observe(monkeypatch, baseline, status)
    denied = _observe(monkeypatch, baseline, "ENDPOINT_REJECTED")
    totals = _audit(monkeypatch, baseline, record, denied)
    assert totals["calls"] == 2 and totals["confirmed"] == totals["unknown_usage"] == 1
    assert totals["valid"] == 0 and totals["provider_out_observed"] == 2


@pytest.mark.parametrize("counts", [(None, None), (None, 2), (13, None), (13, 0)])
def test_missing_or_zero_usage_is_retained_but_cannot_confirm(monkeypatch, baseline, counts):
    record = _observe(monkeypatch, baseline, "INCOMPLETE_RESPONSE", counts)
    usage = advisory.verify_pair(baseline, record)["usage"]
    assert (usage["provider_input"], usage["provider_output"]) == counts
    with pytest.raises(ValueError, match="No measured inference"):
        _audit(monkeypatch, baseline, record)


@pytest.mark.parametrize("status", ["MODEL_UNAVAILABLE", "MODEL_TIMEOUT"])
def test_late_transport_failures_keep_usage_without_confirming(monkeypatch, baseline, status):
    measured = _observe(monkeypatch, baseline, "INCOMPLETE_RESPONSE")
    record = _observe(monkeypatch, baseline, status)
    totals = _audit(monkeypatch, baseline, record, measured)
    assert totals["confirmed"] == 1 and totals["unknown_usage"] == 0
    assert totals["provider_in_observed"] == 26 and totals["provider_out_observed"] == 4
    with pytest.raises(ValueError, match="No measured inference"):
        _audit(monkeypatch, baseline, record)


def test_timeout_usage_requires_the_post_reply_deadline(monkeypatch, baseline):
    record = _observe(monkeypatch, baseline, "MODEL_TIMEOUT")
    usage = advisory.verify_pair(baseline, record)["usage"]
    deadline = advisory.SETTINGS.model_timeout_seconds * 1000
    assert usage["elapsed_ms"] == deadline
    usage["elapsed_ms"] = usage["attempts"][0]["elapsed_ms"] = deadline - 0.001
    with pytest.raises(ValueError, match="provider usage"):
        advisory.verify_pair(baseline, record)
    _counters(record, (None, None))
    advisory.verify_pair(baseline, record)


def _preflight(baseline, status):
    usage = client.ModelClient(advisory.SETTINGS).report()
    return dict(
        baseline,
        advice=dict(
            profile=advisory.pin(advisory.SETTINGS),
            status=status,
            proposal=None,
            suggestion=None,
            elapsed_ns=1,
            usage=usage,
        ),
    )


@pytest.mark.parametrize("status", ["INCOMPLETE_COMPARISON", "UNVERIFIED_COMPARISON"])
def test_preflight_failure_requires_the_same_failure_on_packet_replay(baseline, status):
    from busconfig.models.packet import Frame

    packet = baseline["source"]["preparation"]["packets"]["F-LEVEL"]
    frame = Frame(EvidencePacket.model_validate_json(encode(packet)))
    assert frame.packet_hash == baseline["advisory_packet"]
    record = _preflight(baseline, status)
    with pytest.raises(ValueError, match="Dropped attempt"):
        advisory.verify_pair(baseline, record)


def test_allocated_pair_has_a_reproducible_preflight_failure(development_bundle):
    record = advisory.capture(development_bundle, "M40-r1", "function", limit=20, audit=False)
    assert record["advisory_packet"] is not None
    assert any(p["obligations"] for p in record["source"]["preparation"]["packets"].values())
    response = _preflight(record, "INCOMPLETE_COMPARISON")
    assert advisory.verify_pair(record, response)["usage"]["calls"] == 0
    with pytest.raises(ValueError, match="Different comparison preflight failure"):
        advisory.verify_pair(record, _preflight(record, "UNVERIFIED_COMPARISON"))
