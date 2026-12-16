"""Replay one optional local comparison per order after deterministic acquisition."""

import argparse
import gzip
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import EvidencePacket
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.models.compare import COMPARE
from busconfig.models.endpoint import SERVED
from busconfig.models.packet import Frame
from busconfig.settings import Settings
from busconfig.workflow.advice import bounded, pin
from evals.runners.acquire import capture
from evals.runners.comparison import checksum, equal, key, require, verify_audit_fields
from evals.runners.freeze import materialize
from evals.runners.model_results import _TRANSPORT, _sequence
from evals.runners.records import retained_candidates
from evals.runners.references import digest, encode, read_json
from evals.runners.study import (
    REPORTS,
    _append,
    _pretty,
    _save,
    _write,
    archive_pin,
    git_head,
    software,
    verify,
)

SPLITS = ("development", "validation")
SETTINGS = bounded(
    Settings(model_mode="http", model_name=SERVED, model_base_url="http://127.0.0.1:18193/v1")
)
CLOCKS = {"process_ns", "input_ns", "elapsed_ns"}
MAX_OBSERVATION_BYTES = 64 * 1024**2


def validate_usage(usage, packet, *, elapsed_ns=0, identities=None):
    require(usage.get("mode") == "http", "Expected the loopback profile")
    expected = ModelClient(SETTINGS).report()
    events = usage["attempts"]
    require(len(events) <= int(packet is not None), "Unexpected model attempt")
    row = dict(
        telemetry=usage,
        mode="http",
        stage="compare",
        baseline_ms=0,
        wall_ms=elapsed_ns / 1e6,
        validity="INVALID",
    )
    _sequence(row, SETTINGS, set() if identities is None else identities)
    for event in events:
        require(type(event["sent"]) is bool and event["elapsed_ms"] >= 0, "Invalid attempt")
        # The client can retain usage only after Endpoint.infer returns a Reply.
        # Its post-reply timeout check precedes schema and semantic validation.
        deadline_ms = round(SETTINGS.model_timeout_seconds * 1000, 3)
        if event["status"] in {"ENDPOINT_REJECTED", "INVALID_ENVELOPE"} or (
            event["status"] == "MODEL_TIMEOUT" and event["elapsed_ms"] < deadline_ms
        ):
            require(
                event["provider_input"] is None and event["provider_output"] is None,
                "Impossible provider usage before a reply",
            )
        for k, value in dict(
            contract=COMPARE.name,
            prompt_hash=key(COMPARE.prompt),
            schema_hash=key(COMPARE.output.model_json_schema()),
            packet_hash=packet,
            model_revision=expected["model_revision"],
            reserved_output=SETTINGS.model_output_reserve,
            trigger="INITIAL",
        ).items():
            equal(event[k], value, "Changed model or evidence")
        expected.update(
            attempts=events, elapsed_ms=event["elapsed_ms"], blocked=int(not event["sent"])
        )
        if event["sent"]:
            tokens = event["local_input"]
            reserved = tokens + event["reserved_output"]
            expected.update(
                calls=1,
                peak_input=tokens,
                peak_request=reserved,
                input_tokens=tokens,
                charged_tokens=reserved,
                provider_input=event["provider_input"],
                provider_output=event["provider_output"],
            )
    equal(usage, expected, "Model telemetry mismatch")


def business(record):
    return {
        **{k: v for k, v in record.items() if k not in {"advice", "usage"}},
        "usage": {k: v for k, v in record["usage"].items() if k not in CLOCKS},
    }


def _obligation(baseline):
    packets = baseline["source"]["preparation"]["packets"]
    for _, packet in sorted(packets.items()):
        context = packet["context"]
        if not packet["assessments"] or not context["requirements"]:
            continue
        equal(baseline["advisory_packet"], key(packet), "Wrong advice source")
        if packet["obligations"] or context.get("allocation_hash"):
            return None, []
        candidates = retained_candidates(packet)
        require(candidates, "No candidate for advisory packet")
        revision = next(iter(candidates))
        return revision, [key((revision, x["requirement_id"])) for x in context["requirements"]]
    require(baseline["advisory_packet"] is None, "Invented comparison")
    return None, []


def _verify_unsent(baseline, status):
    """Reconstruct a local preflight failure without consulting a model or its answer."""
    packets = baseline["source"]["preparation"]["packets"]
    candidate = next(p for p in packets.values() if key(p) == baseline["advisory_packet"])
    try:
        Frame(EvidencePacket.model_validate_json(encode(candidate)))
    except ModelFailure as failure:
        equal(failure.code, status, "Different comparison preflight failure")
        return
    raise ValueError("Dropped attempt for a usable comparison")


def verify_pair(baseline, assisted, identities=None):
    verify_audit_fields(baseline, "function")
    require("advice" not in baseline and baseline["policy"] == "function", "Not a baseline")
    equal(business(baseline), business(assisted), "Advice changed deterministic output")
    packet = baseline["advisory_packet"]
    model = assisted["advice"]
    target, coverage = _obligation(baseline)
    for run, extra in ((baseline, 0), (assisted, model["elapsed_ns"])):
        times = run["usage"]
        require(
            all(type(times[k]) is int and times[k] > 0 for k in CLOCKS)
            and times["input_ns"] + times["elapsed_ns"] + extra <= times["process_ns"],
            "Invalid paired clocks",
        )
    equal(model["profile"], pin(SETTINGS), "Profile drift")
    require(type(model["elapsed_ns"]) is int and model["elapsed_ns"] >= 0, "Advice timing")
    validate_usage(model["usage"], packet, elapsed_ns=model["elapsed_ns"], identities=identities)
    attempts = model["usage"]["attempts"]
    status = model["status"]
    if attempts:
        require(target is not None, "Model sent for inapplicable packet")
        equal(attempts[0]["coverage"], coverage, "Wrong candidate coverage")
        equal(status, attempts[0]["status"], "Model result disagrees with transport")
    elif packet is None:
        equal(status, "NO_COMPARISON", "No applicable packet")
    else:
        _verify_unsent(baseline, status)
    if status == "VALID_PROPOSAL":
        require(
            checksum(model["proposal"])
            and target
            and model["suggestion"][0] == target
            and len(model["suggestion"]) == 2
            and model["suggestion"][1] in {"SUPPORT", "REJECT", "REVIEW"},
            "Unsupported proposal",
        )
        selected = baseline["observed"]["checks"][target]
        if model["suggestion"][1] == "SUPPORT":
            require(
                selected["eligible"] and not any(c["proven_failure"] for c in selected["checks"]),
                "Unqualified support",
            )
        if model["suggestion"][1] == "REJECT":
            require(any(c["proven_failure"] for c in selected["checks"]), "Unverified rejection")
    else:
        require(model["proposal"] is None and model["suggestion"] is None, "Unverified advice")
    return dict(
        packet=packet,
        changed=False,
        business=key(business(baseline)),
        baseline_ns=baseline["usage"]["process_ns"],
        assisted_ns=assisted["usage"]["process_ns"],
        **model,
    )


def _total(pairs):
    uses = [p["usage"] for p in pairs.values()]
    sent = [a for u in uses for a in u["attempts"] if a["sent"]]
    # A late timeout or connection-close failure can retain both counts.
    # Keep that cost but require a non-transport outcome for the population gate.
    confirmed = [
        a
        for a in sent
        if a["status"] not in _TRANSPORT and a["provider_input"] and a["provider_output"]
    ]
    return dict(
        orders=len(pairs),
        calls=len(sent),
        confirmed=len(confirmed),
        valid=sum(p["status"] == "VALID_PROPOSAL" for p in pairs.values()),
        changed=sum(p["changed"] for p in pairs.values()),
        no_packet=sum(p["status"] == "NO_COMPARISON" for p in pairs.values()),
        blocked=sum(u["blocked"] for u in uses),
        input_tokens=sum(u["input_tokens"] for u in uses),
        provider_in_observed=sum(a["provider_input"] or 0 for a in sent),
        provider_out_observed=sum(a["provider_output"] or 0 for a in sent),
        unknown_usage=sum(
            a["provider_input"] is None or a["provider_output"] is None for a in sent
        ),
        splits=sum(u["splits"] for u in uses),
        peak_request=max((u["peak_request"] for u in uses), default=0),
        model_ns=sum(p["elapsed_ns"] for p in pairs.values()),
        service_cost=0,
    )


def _baseline(split, name):
    with gzip.open(REPORTS / split / (name + ".json.gz"), "rb") as raw:
        return read_json(raw.read())["function"]


def audit(document, pins, *, revision):
    equal(document["software"], revision, "Wrong model capture build")
    equal(document["inputs"], pins, "Mismatched deterministic comparisons")
    seen = set()
    results = {}
    for split in SPLITS:
        measured = document["observations"][split]
        rows = _orders(split)
        require(set(measured) == set(rows), "Incomplete model run")
        pairs = {name: verify_pair(_baseline(split, name), measured[name], seen) for name in rows}
        totals = _total(pairs)
        require(totals["confirmed"] > 0, "No measured inference on " + split)
        results[split] = dict(totals=totals, pairs=pairs)
    return results


def _orders(split):
    return read_json((REPORTS / split / "manifest.json").read_bytes())["orders"]


def _registration(data):
    return dict(
        event="REGISTERED",
        software=key(data["software"]),
        inputs=data["inputs"],
        orders={split: sorted(_orders(split)) for split in SPLITS},
    )


def _event(split, name, event, **payload):
    return dict(split=split, order=name, event=event, **payload)


def verify_journal(out, data):
    """Require every registered acquisition, in order, on a completed advice run."""
    expected = [_registration(data)]
    rows = data["observations"]
    equal(sorted(rows), sorted(SPLITS), "Incomplete advice population")
    for split in SPLITS:
        names = expected[0]["orders"][split]
        equal(sorted(rows[split]), names, "Incomplete advice run")
        for name in names:
            result = rows[split][name]
            require("error" not in result, "Failed advice capture")
            expected.append(_event(split, name, "STARTED"))
            expected.append(_event(split, name, "CAPTURED", sha256=digest(encode(result))))
    path = out / "attempt.jsonl"
    require(not path.is_symlink() and path.is_file(), "Advice journal drift")
    journal = b"".join(encode(e) + b"\n" for e in expected)
    with path.open("rb") as source:
        require(source.read(len(journal) + 1) == journal, "Advice journal drift")


def audit_archive(out, pins, *, revision, expected=None):
    """Recompute advice from disk. On first acquisition also check every captured byte."""
    path = out / "observations.json.gz"
    require(
        not out.is_symlink()
        and not path.is_symlink()
        and path.is_file()
        and path.stat().st_size <= MAX_OBSERVATION_BYTES,
        "Invalid advice observations",
    )
    reference = encode(expected) if expected is not None else None
    limit = MAX_OBSERVATION_BYTES
    if reference is not None:
        limit = min(limit, len(reference))
    try:
        with gzip.open(path, "rb") as source:
            body = source.read(limit + 1)
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("Invalid advice observations") from exc
    require(len(body) <= MAX_OBSERVATION_BYTES, "Large advice observations")
    if reference is not None:
        require(body == reference, "Advice observation drift")
    document = read_json(body)
    if reference is None:
        require(encode(document) == body, "Non-canonical advice observations")
    require(
        isinstance(document, dict) and set(document) == {"software", "inputs", "observations"},
        "Invalid advice observations",
    )
    verify_journal(out, document)
    return audit(document, pins, revision=revision)


def run(out):
    pins = {split: archive_pin(split) for split in SPLITS}
    revision = software(git_head())
    for split in SPLITS:
        previous = REPORTS / split
        verify(previous, split, expected_digest=pins[split])
        source = read_json((previous / "manifest.json").read_bytes())["software"]
        equal(
            {k: v for k, v in source.items() if k != "commit"},
            {k: v for k, v in revision.items() if k != "commit"},
            "Source drift",
        )
    out.mkdir(exist_ok=False, parents=True)
    data = dict(software=revision, inputs=pins, observations={})
    _append(out, _registration(data))
    for split in SPLITS:
        results = data["observations"][split] = {}
        with TemporaryDirectory() as temp:
            native = Path(temp) / "native"
            materialize(split, native)
            for name, case in sorted(_orders(split).items()):
                print(split, name, flush=True)
                _append(out, _event(split, name, "STARTED"))
                try:
                    results[name] = capture(
                        native,
                        name,
                        "function",
                        limit=case["pins"]["k"],
                        audit=False,
                        advice=True,
                        dispatch_digest=revision["harness"]["scripts/capture_evaluation.py"],
                    )
                except Exception as ex:
                    results[name] = dict(error=type(ex).__name__)
                    event = _event(split, name, "FAILED", kind=type(ex).__name__)
                else:
                    event = _event(split, name, "CAPTURED", sha256=digest(encode(results[name])))
                # Keep the last durable snapshot even when the next call never returns.
                _save(out, "observations", data)
                _append(out, event)
    summary = audit_archive(out, pins, revision=revision, expected=data)
    _write(out / "summary.json", _pretty(summary))
    for split, report in summary.items():
        print(split, report["totals"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)
