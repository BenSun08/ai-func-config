"""Stage, execute and audit the frozen Mica paired experiment."""

import gzip
import json
import platform
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from evals.runners.acquire import DISPATCH, capture, runtime_hash
from evals.runners.comparison import (
    DISCOVERY,
    FACTORS,
    WEIGHTS,
    compare,
    controls,
    equal,
    key,
    measure,
    require,
    signed,
)
from evals.runners.experiment_report import RESOURCE_LIMITS, aggregate, markdown
from evals.runners.freeze import KNOWLEDGE, SNAPSHOT, _cells, frozen, materialize
from evals.runners.mandatory import verify_receipt
from evals.runners.references import ROOT, digest, encode, read_json, scoring_references
from synthetic.renderers.ablations import render_ablation

REPORTS = ROOT / "evals/reports/v0.1"
LIBRARY = {
    "full": {
        "hash": "sha256:a27a97578751620a4e1078c4c36780f2486e624d930ea059ecb44b1f40570c2f",
        "snapshot": "sha256:3af2c1ee19512da76c2457a14e0718498ea09e53365ac7d20b77de8ae5ea1480",
    },
    "attributes": {
        "hash": "sha256:0b21570d43f051d7ef5507350dcbafe79fa6579785cbf41236c2f164ff4fa0f7",
        "snapshot": "sha256:5fc87c15b278c17377b2596c921791e3eb4c4cf7f595503950191d4740ef836a",
    },
    "rules": {
        "hash": "sha256:8a4849eccc7089a58dd13ab5483d095a1f7ea67aeed44a2c21f5d0b76ff883ac",
        "snapshot": "sha256:542d488d411825c2a3c7d8d9fa1a083c1979dbd86ae66bf9f7084b150b1fa7d3",
    },
}
COMPONENTS = {
    "behavior": "finite-behavior-v1",
    "candidate": "typed-engineering-v1",
    "catalog_date": "2026-01-01",
    "composition": "connected-trace-v1",
    "index": "local-lexical-v1",
    "language": "order-language-v1",
    "parser": "xlsx-values-v2",
    "planner": "bounded-selection-v1",
    "scoring": "typed-exact-v2",
    "validator": "whole-order-v1",
}
BUDGET = {"max_nodes": 10000, "timeout_seconds": 30.0}
K = {"shelf-dial": 1, "paired-beacons": 2}
HERE = Path(__file__).resolve().parent


def software(commit):
    sources = [
        DISPATCH,
        *sorted(HERE.glob("*.py")),
        *sorted((ROOT / "synthetic/renderers").glob("*.py")),
    ]
    return dict(
        commit=commit,
        runtime=runtime_hash(),
        harness={f.relative_to(ROOT).as_posix(): digest(f.read_bytes()) for f in sources},
        lock=digest((ROOT / "uv.lock").read_bytes()),
        python=sys.version.split()[0],
        system=platform.system(),
        architecture=platform.machine(),
        protocol=digest((ROOT / "docs/evaluation-protocol.md").read_bytes()),
    )


def _library(folder, work, paired):
    result = {}
    for name in ("full", *FACTORS) if paired else ("full",):
        directory = folder / "knowledge"
        if name != "full":
            render_ablation(directory, work / name, name)
            directory = work / name
        files = {f: digest((directory / f).read_bytes()) for f in KNOWLEDGE}
        result[name] = dict(files=files, **LIBRARY[name])
    return result


def inputs(split, folder, work, revision):
    pins = frozen(split)
    refs = scoring_references(split)
    library = _library(folder, work, split != "test")
    equal(library["full"]["files"], pins["knowledge"], "Changed knowledge")
    files = read_json((folder / "manifest.json").read_bytes())["files"]
    cases = {}
    for name, order in pins["orders"].items():
        family = order["family"]
        cells = {}
        for f in files:
            if f["path"] in order["documents"] and f["role"] not in {
                "submission",
                "parent-decision",
            }:
                for address, (scope, value) in _cells(folder / f["path"], f).items():
                    cells[address] = dict(scope=scope, text=key(str(value)), length=len(str(value)))
        require(len(cells) == order["native_cells"], "Missing source readback")
        cases[name] = dict(
            software=revision,
            schema="mica-experiment-1",
            split=split,
            case_id=name,
            family=family,
            files={Path(k).name: v for k, v in order["documents"].items()},
            cells=cells,
            library=library,
            freeze=SNAPSHOT,
            gold=pins["gold"],
            reference=digest(encode(refs[name])),
            components=COMPONENTS,
            k=K.get(family, 20),
            weights=WEIGHTS,
            budget=BUDGET,
            preparation_limit=500,
            process_timeout_seconds=300,
            cache="fresh interpreter and compiled catalog per arm, OS cache uncontrolled",
            model=dict(mode="disabled", template=None, revision=None),
        )
    return cases


def _execute_arm(folder, pins, phase, previous, runner):
    name = pins["case_id"]
    opts = {"limit": pins["k"], "audit": phase == "audit"}
    if phase == "score":
        raw = encode(previous["row"]["trace"])
        started = perf_counter_ns()
        answer = signed(raw)
        return dict(
            result=answer,
            obligations=previous["row"]["obligations"],
            elapsed_ns=perf_counter_ns() - started,
        )
    if phase == "fixed":
        opts["trace"] = encode(previous["row"]["trace"])
    if phase in FACTORS:
        opts["knowledge"] = folder.parent / phase
    policy = "function" if phase in FACTORS or phase == "audit" else phase
    return runner(folder, name, policy, **opts)


def collect_case(folder, pins):
    data = {}
    for arm in (*DISCOVERY, "score", "fixed"):
        data[arm] = _execute_arm(folder, pins, arm, data, capture)
    return data


def _phases(split, policy):
    if split == "test":
        return ((policy,),)
    return (DISCOVERY, ("score", "fixed"), ("audit", *FACTORS))


def _record(pins, data, ref, policy):
    expected = {k for stage in _phases(pins["split"], policy) for k in stage}
    require(set(data) == expected, "Incomplete arms")
    if pins["split"] == "test":
        require(pins["reference"] == digest(encode(ref)), "Reference changed")
        result = dict(discovery={policy: measure(pins, data[policy], policy, ref)})
    else:
        result = compare(pins, {k: data[k] for k in (*DISCOVERY, "score", "fixed")}, ref)
        result["controls"] = controls(
            pins, data["function"], {k: data[k] for k in ("audit", *FACTORS)}, ref
        )
    outputs = {k: r for k, r in data.items() if k != "score"}
    result.update(
        case_id=ref["case_id"],
        family=ref["family"],
        unresolved=ref["unresolved"],
        artifacts={k: digest(encode(v)) for k, v in data.items()},
        resources={k: r["usage"] for k, r in outputs.items()},
        observations={
            k: dict(
                choices=r["observed"]["decisions"],
                issues=r["observed"]["issues"],
                complete=r["observed"]["complete"],
                eligible=r["observed"]["approval_eligible"],
                raw=r["observed"]["raw"],
                expanded=r["observed"]["expanded"],
                checked=r["observed"]["checked"],
                trace=r["trace_hash"],
                plan=r["plan_hash"],
                report=r["report_hash"],
                decision=r["decision_hash"],
                order=r["order_hash"],
                knowledge=r["knowledge_hash"],
            )
            for k, r in outputs.items()
            if k != "audit"
        },
    )
    return result


def _pretty(value):
    return (
        json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
    ).encode()


def _write(path, raw):
    with path.open("xb") as target:
        target.write(raw)
    return digest(raw)


def check_files(root, inventory):
    require(
        not root.is_symlink()
        and {p.name for p in root.iterdir()} == set(inventory) | {"manifest.json"},
        "Missing, changed or extra artifact",
    )
    for path in root.iterdir():
        require(path.is_file() and not path.is_symlink(), "Not a regular artifact")
        if path.name != "manifest.json":
            require(digest(path.read_bytes()) == inventory[path.name], "Raw artifact drift")


def _mandatory():
    raw = (REPORTS / "mandatory.json").read_bytes()
    verify_receipt(read_json(raw))
    return digest(raw)


def _header(split, revision, pins, policy):
    return dict(
        schema="mica-study-1",
        split=split,
        software=revision,
        freeze=SNAPSHOT,
        mandatory=_mandatory(),
        policy=policy,
        phases=[list(x) for x in _phases(split, policy)],
        orders={n: dict(pins=c, errors={}) for n, c in pins.items()},
        files={},
        gate=False,
    )


def _error(error):
    # Limit diagnostics to the class and controlled capture message. The
    # acquisition worker does not inherit the caller's environment.
    return dict(
        kind=type(error).__name__,
        detail=str(error)[:240] if isinstance(error, (KeyError, ValueError)) else None,
    )


def _gather(folder, ledger, runner):
    data = {name: {} for name in ledger["orders"]}
    for phases in ledger["phases"]:
        for name, case in ledger["orders"].items():
            print(f"{ledger['split']} {name} {','.join(phases)}", flush=True)
            for arm in phases:
                try:
                    record = _execute_arm(folder, case["pins"], arm, data[name], runner)
                    data[name][arm] = record
                except Exception as exc:
                    case["errors"][arm] = _error(exc)
    return data


def _report(split, ledger, data, output, refs):
    results = {}
    files = ledger["files"]
    for name, case in ledger["orders"].items():
        raw = encode(data[name])
        files[name + ".json.gz"] = _write(output / (name + ".json.gz"), gzip.compress(raw, mtime=0))
        if case["errors"]:
            continue
        try:
            result = _record(case["pins"], data[name], refs[name], ledger["policy"])
        except Exception as exc:
            case["errors"]["measurement"] = _error(exc)
            continue
        results[name] = result
        files[name + ".json"] = _write(output / (name + ".json"), _pretty(result))
    if len(results) == len(refs):
        report = aggregate(split, results, expected=refs.keys(), policy=ledger["policy"])
        files["summary.json"] = _write(output / "summary.json", _pretty(report))
        files["summary.md"] = _write(output / "summary.md", markdown(report, results).encode())
        ledger["gate"] = report["gate"]
    _write(output / "manifest.json", _pretty(ledger))
    return ledger["gate"]


def execute(split, output, commit, *, runner=capture, policy="function"):
    require(
        split in ("development", "validation", "test") and policy in DISCOVERY, "Invalid experiment"
    )
    if split != "development":
        authorize(split, commit, policy, runner, output)
    output.mkdir(exist_ok=False, parents=True)
    revision = software(commit)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        folder = work / "native"
        materialize(split, folder)
        cases = inputs(split, folder, work, revision)
        ledger = _header(split, revision, cases, policy)
        data = _gather(folder, ledger, runner)
        passed = _report(split, ledger, data, output, scoring_references(split))
        if passed:
            verify(output, split, revision=revision)
        return passed


def verify(output, split, *, revision=None, expected_digest=None):
    """Read back actual results. No matcher, planner or model rerun."""
    raw = (output / "manifest.json").read_bytes()
    ledger = read_json(raw)
    if expected_digest:
        require(digest(raw) == expected_digest, "Changed archived receipt")
    require(revision or expected_digest, "Supply the executing build or archival pin")
    check_files(output, ledger["files"])
    if revision is None:
        revision = ledger["software"]
    policy = ledger["policy"]
    require(policy in DISCOVERY, "Unknown discovery policy")
    require(ledger["gate"] is True, "Gate failed")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        folder = work / "native"
        materialize(split, folder)
        cases = inputs(split, folder, work, revision)
        expected = _header(split, revision, cases, policy)
    expected.update(files=ledger["files"], gate=True)
    equal(expected, ledger, "Release manifest disagreement")
    names = {"summary.json", "summary.md"} | {k + s for k in cases for s in (".json", ".json.gz")}
    require(set(ledger["files"]) == names, "Missing case or summary")
    refs = scoring_references(split)
    results = {}
    for name, c in cases.items():
        with gzip.open(output / (name + ".json.gz"), "rb") as source:
            body = source.read(64 * 1024**2 + 1)
        require(len(body) <= 64 * 1024**2, "Large observation")
        data = read_json(body)
        require(encode(data) == body, "Non-canonical raw capture")
        result = _record(c, data, refs[name], policy)
        equal(
            result, read_json((output / (name + ".json")).read_bytes()), "Changed observation grade"
        )
        results[name] = result
    summary = aggregate(split, results, expected=refs.keys(), policy=policy)
    equal(summary, read_json((output / "summary.json").read_bytes()), "Changed grade summary")
    require(
        summary["gate"]
        and markdown(summary, results).encode() == (output / "summary.md").read_bytes(),
        "Invalid human summary",
    )
    return summary


def git_head():
    value = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(re.fullmatch("[a-f0-9]{40}", value), "No commit")
    return value


def protocol():
    build = software("")
    return dict(
        schema="mica-experiment-1",
        freeze=SNAPSHOT,
        mandatory=_mandatory(),
        source={k: build[k] for k in ("runtime", "harness", "lock", "protocol")},
        discovery=list(DISCOVERY),
        replay=["score", "fixed"],
        ablations=["normalization", "order_check", *FACTORS],
        budget=BUDGET,
        preparation_limit=500,
        process_timeout_seconds=300,
        cutoffs=dict(default=20, **K),
        weights=WEIGHTS,
        model="disabled",
        resources=RESOURCE_LIMITS,
        quality=dict(
            max_violations=0,
            max_critical_acceptances=0,
            no_new_critical=True,
            preserve_correct_abstention=True,
            minimum_useful_plans_when_available=1,
            gain="complete order or measured human review effort, no regression in either",
            tie_break=["complete order", "human effort", "per-order cost"],
            missing_comparator="retain function",
            human_timing_available=False,
        ),
    )


def authorize(split, commit, policy, runner, output):
    require(
        git_head() == commit and runner is capture and policy == "function",
        "Unapproved run settings",
    )
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
    require(not status, "Use a clean, committed candidate")
    equal(read_json((REPORTS / "protocol.json").read_bytes()), protocol(), "Pre-registration drift")
    if split == "test":
        require(output == REPORTS / "test", "One official test directory only")
        choice = read_json((REPORTS / "decision.json").read_bytes())
        summary = verify(
            REPORTS / "validation", "validation", expected_digest=choice["validation_sha256"]
        )
        require(summary["comparison"] == "retain function", "Decision mismatch")
        equal(choice, decision(), "Unbound candidate")


def decision():
    return dict(
        release="v0.1",
        policy="function",
        model="disabled",
        k=20,
        split="test",
        runtime=runtime_hash(),
        freeze=SNAPSHOT,
        mandatory=_mandatory(),
        protocol=digest((REPORTS / "protocol.json").read_bytes()),
        validation_sha256=digest((REPORTS / "validation/manifest.json").read_bytes()),
        rationale="Neither alternative demonstrates non-regression in human effort. Keep function.",
    )


def run_paired(split, output=None):
    require(split in {"development", "validation"}, "No paired test run")
    out = output or REPORTS / split
    if out.exists() and output is None:
        pin = archive_pin(split)
        verify(out, split, expected_digest=pin)
        print("Verified archived paired measurements without re-running", out)
        return
    if not execute(split, out, git_head()):
        raise SystemExit(f"Study failed. See {out / 'manifest.json'}")
    print(out / "summary.md")


def archive_pin(split):
    return read_json((REPORTS / "receipts.json").read_bytes())[split]
