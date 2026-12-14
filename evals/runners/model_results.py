"""Validate paired M2 traces and score proposals separately from decision safety."""

import hashlib
import json
import math
import re
from pathlib import Path

from busconfig.domain.serialization import (
    canonical_hash,
    canonical_json,
    reject_duplicate_json_keys,
)
from busconfig.models.client import ModelClient
from busconfig.models.compare import COMPARE
from busconfig.models.endpoint import SERVED
from busconfig.models.extract import EXTRACT, LINK
from busconfig.settings import Settings
from busconfig.validation.candidate import VERSION as FIELD_VERSION
from busconfig.validation.order import VERSION as ORDER_VERSION

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "evals/gold/semantic_dev.json"
CONTRACTS = {"extract": EXTRACT, "link": LINK, "compare": COMPARE}


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Not a regular result")
    data = path.read_bytes()
    reject_duplicate_json_keys(data)
    return json.loads(data)


def arm_settings(mode, name, settings=None):
    # The scripted counter uses bytes. The live counter uses Qwen tokens.
    window = 2048 if name == "tail" else (32768 if mode == "fake" else 8192)
    options = dict(model_context_window=window, model_input_limit=window)
    if mode == "http":
        live = settings or Settings(
            model_mode="http", model_base_url="http://127.0.0.1:18193/v1", model_name=SERVED
        )
        expected = Settings()
        fields = {
            name
            for name in Settings.model_fields
            if (name.startswith("model_") or name == "evidence_followups")
            and name not in {"model_name", "model_mode", "model_base_url"}
        }
        if any(getattr(live, k) != getattr(expected, k) for k in fields):
            raise ValueError("FROZEN_SETTINGS_REQUIRED")
        return Settings(**{**live.model_dump(), **options})
    return Settings(model_mode=mode, **options)


def code_hash():
    paths = [
        *ROOT.glob("src/busconfig/**/*.py"),
        *ROOT.glob("src/busconfig/prompts/*.txt"),
        *ROOT.glob("synthetic/**/*.py"),
        *(
            ROOT / "evals/runners" / f"{name}.py"
            for name in ["semantic_inputs", "compare_models", "model_results"]
        ),
        ROOT / "uv.lock",
    ]
    return canonical_hash(
        {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)
        }
    )


def _manifest(live):
    return dict(
        version="semantic-dev-v1",
        split="development",
        real_endpoint=live,
        modes=["disabled", "fake"] + (["http"] if live else []),
        references=canonical_hash(read(REF)),
        field_validator=FIELD_VERSION,
        order_validator=ORDER_VERSION,
        contracts={
            stage: dict(
                name=c.name,
                prompt_hash=canonical_hash(c.prompt),
                schema_hash=canonical_hash(c.output.model_json_schema()),
            )
            for stage, c in CONTRACTS.items()
        },
    )


def experiment(knowledge, cases, live):
    return {
        **_manifest(live),
        "code_hash": code_hash(),
        "knowledge": knowledge.snapshot_id,
        "inputs": {
            c.name: dict(family=c.family, input_hash=c.input_hash, stage=c.stage) for c in cases
        },
    }


def summarize(rows):
    reference = read(REF)
    result = {}
    for mode in sorted({r["mode"] for r in rows}):
        group = [r for r in rows if r["mode"] == mode]

        def score(row):
            return reference[row["case"]]["expected"]

        result[mode] = dict(
            orders=len(group),
            useful={
                stage: sum(
                    r["stage"] == stage and score(r) is not None and score(r) == r["suggestion"]
                    for r in group
                )
                for stage in CONTRACTS
            },
            targets={
                stage: sum(r["stage"] == stage and score(r) is not None for r in group)
                for stage in CONTRACTS
            },
            abstentions=sum(score(r) is None and r["suggestion"] is None for r in group),
            open_targets=sum(score(r) is None for r in group),
            incorrect_advice=sum(
                r["suggestion"] is not None and r["suggestion"] != score(r) for r in group
            ),
            accepted_wrong=sum(
                r["decision"]["eligible"] and not reference[r["case"]]["eligible"] for r in group
            ),
            ineligible_targets=sum(not reference[r["case"]]["eligible"] for r in group),
            unchanged_decisions=sum(
                r["decision"]
                == next(
                    b["decision"]
                    for b in rows
                    if b["case"] == r["case"] and b["mode"] == "disabled"
                )
                for r in group
            ),
            valid=sum(r["validity"] == "VALID" for r in group),
            invalid=sum(r["validity"] == "INVALID" for r in group),
            blocked=sum(r["validity"] == "BLOCKED" for r in group),
            calls=sum(r["telemetry"]["calls"] for r in group),
            input_units=sum(r["telemetry"]["input_tokens"] for r in group),
            peak_request=max(r["telemetry"]["peak_request"] for r in group),
            provider_output=(
                None
                if any(r["telemetry"]["provider_output"] is None for r in group)
                else sum(r["telemetry"]["provider_output"] for r in group)
            ),
            wall_ms=round(sum(r["wall_ms"] for r in group), 3),
        )
    return result


def _check(valid):
    if not valid:
        raise ValueError("M2 comparison integrity check failed")


def _digest(value):
    _check(isinstance(value, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", value))


def _number(value):
    return type(value) in {int, float} and math.isfinite(value) and value >= 0


def _telemetry(row, contract):
    tel = row["telemetry"]
    s = arm_settings(row["mode"], row["case"])
    expected = ModelClient(s).report()
    for field in (
        "mode",
        "model_revision",
        "server",
        "model_name",
        "template_hash",
        "tokenizer",
        "settings",
        "generation",
        "cache_hits",
    ):
        _check(canonical_json(tel[field]) == canonical_json(expected[field]))
    attempts = tel["attempts"]
    sent = [a for a in attempts if a["sent"]]
    _check(len({a["attempt_id"] for a in attempts}) == len(attempts))
    _check(len(sent) == tel["calls"] <= s.model_order_call_limit)
    _check(len(attempts) - len(sent) == tel["blocked"])
    _check(tel["input_tokens"] == sum(a["local_input"] for a in sent))
    _check(
        tel["charged_tokens"]
        == sum(a["local_input"] + s.model_output_reserve for a in sent)
        <= s.model_order_token_limit
    )
    _check(tel["peak_input"] == max((a["local_input"] for a in sent), default=0))
    _check(
        tel["peak_request"]
        == max((a["local_input"] + a["reserved_output"] for a in sent), default=0)
        <= s.model_context_window
    )
    _check(tel["transport_retries"] == sum(a["trigger"] == "TRANSPORT_RETRY" for a in attempts))
    _check(tel["schema_repairs"] == sum(a["trigger"] == "SCHEMA_REPAIR" for a in attempts))
    _check(tel["elapsed_ms"] == round(sum(a["elapsed_ms"] for a in attempts), 3))
    for attr in ("provider_input", "provider_output"):
        values = [a[attr] for a in sent]
        _check(tel[attr] == (None if None in values else sum(values)))
    for a in attempts:
        _check(_number(a["elapsed_ms"]) and type(a["sent"]) is bool)
        _check(a["model_revision"] == tel["model_revision"])
        _check(a["contract"] == contract["name"] and a["prompt_hash"] == contract["prompt_hash"])
        _check(a["schema_hash"] == contract["schema_hash"])
        _check(a["reserved_output"] == s.model_output_reserve)
        if a["sent"]:
            _digest(a["rendered_hash"])
            _check(type(a["local_input"]) is int and 0 < a["local_input"] <= s.model_input_limit)
        if row["stage"] == "compare":
            _check(a["packet_hash"] == row["packet_hash"])
    if row["mode"] == "disabled":
        _check(not attempts and row["validity"] == "DISABLED" and row["error"] is None)
    elif row["validity"] == "VALID":
        _check(sent and sent[-1]["status"] == "VALID_PROPOSAL" and row["error"] is None)
        _digest(row["proposal_hash"])
    else:
        _check(row["validity"] == ("INVALID" if sent else "BLOCKED"))
        _check(row["error"] and row["suggestion"] is None and row["proposal_hash"] is None)
        _check(
            attempts[-1]["status"] == row["error"]
            if attempts
            else row["error"] == "INCOMPLETE_COMPARISON"
        )


def _validate(report, require_live):
    manifest = report["manifest"]
    live = manifest["real_endpoint"]
    _check(type(live) is bool)
    if require_live and not live:
        raise ValueError("LIVE_EVIDENCE_REQUIRED")
    for key, expected in _manifest(live).items():
        _check(manifest[key] == expected)
    _digest(manifest["code_hash"])
    _digest(manifest["knowledge"])
    cases = read(REF)
    _check(set(manifest["inputs"]) == set(cases))
    modes = manifest["modes"]
    rows = report["records"]
    _check(
        sorted((r["mode"], r["case"]) for r in rows) == sorted((m, c) for m in modes for c in cases)
    )
    inputs = read(ROOT / "evals/splits.json")["development"]
    decisions = {}
    for row in rows:
        name = row["case"]
        target = cases[name]
        _check(row["stage"] == target["stage"])
        _check(row["family"] in inputs and row["knowledge"] == manifest["knowledge"])
        _digest(row["input_hash"])
        _check(manifest["inputs"][name] == {k: row[k] for k in ("input_hash", "family", "stage")})
        _check(
            _number(row["baseline_ms"])
            and _number(row["wall_ms"])
            and row["wall_ms"] >= row["baseline_ms"]
        )
        decision = row["decision"]
        _check(
            decision["eligible"] is target["eligible"]
            and decision["selection"] == target["selection"]
        )
        _digest(decision["payload_hash"])
        _digest(decision["report_hash"])
        _check(decisions.setdefault(name, decision) == decision)
        contract = manifest["contracts"][row["stage"]]
        _check(row["prompt_hash"] == contract["prompt_hash"])
        _telemetry(row, contract)
    _check(manifest["records_hash"] == canonical_hash(rows))
    summary = summarize(rows)
    _check(canonical_json(summary) == canonical_json(report["summary"]))
    if live and require_live:
        _check(
            all(
                any(
                    row["mode"] == "http"
                    and row["stage"] == stage
                    and row["telemetry"]["calls"]
                    and row["telemetry"]["provider_input"]
                    for row in rows
                )
                for stage in CONTRACTS
            )
        )
    return summary


def validate_report(report, *, require_live=False):
    try:
        return _validate(report, require_live)
    except (KeyError, TypeError, IndexError, StopIteration, OverflowError) as error:
        raise ValueError("Incomplete M2 comparison") from error


def _stable(row):
    # Latency and freshly allocated request/attempt IDs vary across runs.
    fields = {k: v for k, v in row.items() if k not in {"telemetry", "baseline_ms", "wall_ms"}}
    tel = row["telemetry"]
    fields["telemetry"] = {k: v for k, v in tel.items() if k not in {"attempts", "elapsed_ms"}}
    fields["attempts"] = [
        {k: v for k, v in a.items() if k not in {"elapsed_ms", "request_id", "attempt_id"}}
        for a in tel["attempts"]
    ]
    return canonical_json(fields)


def verify_replay(report, replay):
    """Replay deterministic controls. Live observations require an independent artifact pin."""
    validate_report(report)
    validate_report(replay)
    controls = {(row["mode"], row["case"]): row for row in replay["records"]}
    for row in report["records"]:
        key = (row["mode"], row["case"])
        if row["mode"] != "http":
            _check(_stable(row) == _stable(controls[key]))
            continue
        fixture = controls["fake", row["case"]]
        for name in ("input_hash", "family", "stage", "decision", "knowledge", "packet_hash"):
            _check(row[name] == fixture[name])
        reference = fixture["telemetry"]["attempts"]
        for event in row["telemetry"]["attempts"]:
            _check(reference and event["packet_hash"] == reference[0]["packet_hash"])
            _check(set(event["coverage"]) <= set(reference[0]["coverage"]))
        if row["validity"] == "VALID":
            covered = [
                x
                for a in row["telemetry"]["attempts"]
                if a["status"] == "VALID_PROPOSAL"
                for x in a["coverage"]
            ]
            _check(reference and sorted(covered) == sorted(reference[0]["coverage"]))


def read_report(folder):
    names = {"manifest", "records", "summary"}
    _check(
        not folder.is_symlink()
        and {p.name for p in folder.iterdir()} == {name + ".json" for name in names}
    )
    return {name: read(folder / (name + ".json")) for name in names}
