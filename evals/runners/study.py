"""Stage, execute and audit the frozen Mica paired experiment."""

import gzip
import json
import os
import platform
import re
import subprocess
import sys
import zlib
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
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
from evals.runners.decision_sources import read_sources
from evals.runners.experiment_report import RESOURCE_LIMITS, aggregate, markdown
from evals.runners.freeze import KNOWLEDGE, SNAPSHOT, frozen, materialize, read_sheet
from evals.runners.mandatory import verify_receipt
from evals.runners.references import ROOT, digest, encode, read_json, scoring_references
from synthetic.renderers.ablations import render_ablation

REPORTS = ROOT / "evals/reports/v0.1"
V01_LIBRARY = {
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
LIBRARY = {
    "full": {
        "hash": "sha256:f345098067f7e0c7f075fa04cbbc760b62fe196e3aad9250c336be3c8ece0b4a",
        "snapshot": "sha256:fe016e2b5faceb01831b453901c0bf1307ba0bf9051517beb218fba2e2e11ead",
    },
    "attributes": {
        "hash": "sha256:c0833c3b1f35cd152183a7569b6f8036b4a6913a9029f563837d32ab2cbcfff9",
        "snapshot": "sha256:87a6baa98fc775a9a0b10be3c9c83e33296804e688c22f4b38a4554b55865930",
    },
    "rules": {
        "hash": "sha256:b9091e4519e81b2c1d137f8b9823b4b0ee9645a41756b68f10aa770843ca7af2",
        "snapshot": "sha256:6227fe8db7ba56bf9d4d56cea3e8711ac95c09b24418a6b735f1f7af3ce734a8",
    },
}
V01_COMPONENTS = {
    "behavior": "finite-behavior-v1",
    "candidate": "typed-engineering-v1",
    "catalog_date": "2026-01-01",
    "composition": "connected-trace-v1",
    "index": "local-lexical-v1",
    "language": "order-language-v1",
    "parser": "xlsx-values-v2",
    "package": "xlsx-package-v25",
    "link_policy": "order-link-v9",
    "source_actions": "source-actions-v2",
    "domain_evidence": "domain-evidence-v2",
    "planner": "bounded-selection-v1",
    "scoring": "typed-exact-v2",
    "validator": "whole-order-v1",
}
# Pin current acquisition independently of observations. The v0.1 archive
# retains the exact controls registered before the scope-band correction.
COMPONENTS = {**V01_COMPONENTS, "package": "xlsx-package-v27"}
BUDGET = {"max_nodes": 10000, "timeout_seconds": 30.0}
K = {"shelf-dial": 1, "paired-beacons": 2}
HERE = Path(__file__).resolve().parent


def software(commit):
    sources = [
        DISPATCH,
        ROOT / "evals/__init__.py",
        ROOT / "evals/types.py",
        ROOT / "synthetic/__init__.py",
        ROOT / "synthetic/inputs.py",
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


def _library(folder, work, paired, *, archived=False):
    library = V01_LIBRARY if archived else LIBRARY
    result = {}
    for name in ("full", *FACTORS) if paired else ("full",):
        directory = folder / "knowledge"
        if name != "full":
            render_ablation(directory, work / name, name)
            directory = work / name
        files = {f: digest((directory / f).read_bytes()) for f in KNOWLEDGE}
        result[name] = dict(files=files, **library[name])
    return result


def inputs(split, folder, work, revision, *, archived=False):
    pins = frozen(split)
    refs = scoring_references(split)
    library = _library(folder, work, split != "test", archived=archived)
    equal(library["full"]["files"], pins["knowledge"], "Changed knowledge")
    files = read_json((folder / "manifest.json").read_bytes())["files"]
    cases = {}
    for name, order in pins["orders"].items():
        family = order["family"]
        cells = {}
        headers = {}
        for f in files:
            if f["path"] in order["documents"] and f["role"] not in {
                "submission",
                "parent-decision",
            }:
                values, columns = read_sheet(folder / f["path"], f)
                headers.update(columns)
                for address, (scope, value) in values.items():
                    cells[address] = dict(
                        scope=scope, text=key(str(value)), length=len(str(value)), typed=key(value)
                    )
        require(len(cells) == order["native_cells"], "Missing source readback")
        cases[name] = dict(
            software=revision,
            schema="mica-experiment-1",
            split=split,
            case_id=name,
            family=family,
            files={Path(k).name: v for k, v in order["documents"].items()},
            cells=cells,
            headers=headers,
            sources=read_sources(folder, files, order["documents"]),
            library=library,
            freeze=SNAPSHOT,
            gold=pins["gold"],
            reference=digest(encode(refs[name])),
            components=V01_COMPONENTS if archived else COMPONENTS,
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
    opts["dispatch_digest"] = pins["software"]["harness"]["scripts/capture_evaluation.py"]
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


MAX_ARTIFACT_BYTES = 64 * 1024**2


def _artifact(path):
    """Bound the first read as well as subsequent verification and decompression."""
    require(not path.is_symlink() and path.is_file(), "Not a regular artifact")
    size = path.stat().st_size
    require(size <= MAX_ARTIFACT_BYTES, "Invalid artifact size")
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    require(len(raw) == size, "Changed artifact size")
    return raw


def check_files(root, inventory, *, sealed=True):
    expected = set(inventory) | ({"manifest.json"} if sealed else set())
    require(
        not root.is_symlink() and {p.name for p in root.iterdir()} == expected,
        "Missing, changed or extra artifact",
    )
    for path in root.iterdir():
        require(path.is_file() and not path.is_symlink(), "Not a regular artifact")
        if path.name != "manifest.json":
            require(digest(_artifact(path)) == inventory[path.name], "Raw artifact drift")


def _mandatory():
    raw = _artifact(REPORTS / "mandatory.json")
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
        orders={n: dict(pins=c, errors={}) for n, c in sorted(pins.items())},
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


def _start(ledger):
    return dict(
        event="REGISTERED",
        split=ledger["split"],
        orders=sorted(ledger["orders"]),
        commit=ledger["software"]["commit"],
        build=digest(encode(ledger["software"])),
        freeze=ledger["freeze"],
    )


def _event(name, arm, event, **payload):
    return dict(order=name, arm=arm, event=event, **payload)


def _append(output, entry):
    with (output / "attempt.jsonl").open("ab") as f:
        f.write(encode(entry) + b"\n")
        f.flush()
        os.fsync(f.fileno())


def _save(output, name, records):
    # The run owns a newly created directory. Replace only its own partial
    # snapshot after syncing the next one. Keep completed arms on interruption.
    target = output / (name + ".json.gz")
    with NamedTemporaryFile(dir=output, delete=False) as staged:
        staged.write(gzip.compress(encode(records), compresslevel=3, mtime=0))
        staged.flush()
        os.fsync(staged.fileno())
    Path(staged.name).replace(target)


def _gather(folder, ledger, runner, output):
    data = {name: {} for name in ledger["orders"]}
    _append(output, _start(ledger))
    for phases in ledger["phases"]:
        for name, case in ledger["orders"].items():
            print(f"{ledger['split']} {name} {','.join(phases)}", flush=True)
            for arm in phases:
                _append(output, _event(name, arm, "STARTED"))
                try:
                    record = _execute_arm(folder, case["pins"], arm, data[name], runner)
                except Exception as exc:
                    case["errors"][arm] = _error(exc)
                    _append(output, _event(name, arm, "FAILED", kind=type(exc).__name__))
                else:
                    data[name][arm] = record
                    _save(output, name, data[name])
                    _append(output, _event(name, arm, "CAPTURED", sha256=digest(encode(record))))
    return data


def _journal(output, ledger, rows):
    expected = [_start(ledger)]
    for stage in ledger["phases"]:
        for name in rows:
            for arm in stage:
                expected.append(_event(name, arm, "STARTED"))
                expected.append(_event(name, arm, "CAPTURED", sha256=rows[name]["artifacts"][arm]))
    require(
        _artifact(output / "attempt.jsonl") == b"".join(encode(v) + b"\n" for v in expected),
        "Acquisition journal drift",
    )


def _observation(path, *, expected=None):
    """Read the durable snapshot. During acquisition require the captured bytes as well."""
    limit = MAX_ARTIFACT_BYTES
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= limit,
        "Invalid observation file",
    )
    try:
        with gzip.open(path, "rb") as source:
            body = source.read(limit + 1)
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("Unreadable observation") from exc
    require(len(body) <= limit, "Large observation")
    if expected is not None:
        require(body == encode(expected), "Stored observation drift")
    records = read_json(body)
    if expected is None:
        require(encode(records) == body, "Non-canonical raw capture")
    return records


def _report(split, ledger, data, output, refs):
    results = {}
    files = ledger["files"]

    def publication_failure(error):
        ledger["publication_error"] = _error(error)
        _write(output / "manifest.json", _pretty(ledger))
        return False

    try:
        files["attempt.jsonl"] = digest(_artifact(output / "attempt.jsonl"))
    except (OSError, ValueError) as exc:
        return publication_failure(exc)
    for name, case in ledger["orders"].items():
        if not data[name]:
            _save(output, name, {})
        try:
            path = output / (name + ".json.gz")
            stored = _observation(path, expected=data[name])
            files[path.name] = digest(_artifact(path))
            if case["errors"]:
                continue
            result = _record(case["pins"], stored, refs[name], ledger["policy"])
        except Exception as exc:
            case["errors"]["measurement"] = _error(exc)
            continue
        results[name] = result
        files[name + ".json"] = _write(output / (name + ".json"), _pretty(result))
    if len(results) == len(refs):
        try:
            _journal(output, ledger, results)
            check_files(output, files, sealed=False)
        except (OSError, ValueError) as exc:
            return publication_failure(exc)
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
        data = _gather(folder, ledger, runner, output)
        passed = _report(split, ledger, data, output, scoring_references(split))
        if passed:
            verify(output, split, revision=revision)
        return passed


def verify(output, split, *, revision=None, expected_digest=None):
    """Read back actual results. No matcher, planner or model rerun."""
    raw = _artifact(output / "manifest.json")
    ledger = read_json(raw)
    if expected_digest is not None:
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
        if expected_digest is not None:
            cases = inputs(split, folder, work, revision, archived=True)
        else:
            cases = inputs(split, folder, work, revision)
        expected = _header(split, revision, cases, policy)
    expected.update(files=ledger["files"], gate=True)
    equal(expected, ledger, "Release manifest disagreement")
    names = {"summary.json", "summary.md", "attempt.jsonl"} | {
        k + s for k in cases for s in (".json", ".json.gz")
    }
    require(set(ledger["files"]) == names, "Missing case or summary")
    refs = scoring_references(split)
    results = {}
    for name, c in cases.items():
        data = _observation(output / (name + ".json.gz"))
        result = _record(c, data, refs[name], policy)
        equal(result, read_json(_artifact(output / (name + ".json"))), "Changed observation grade")
        results[name] = result
    _journal(output, ledger, results)
    summary = aggregate(split, results, expected=refs.keys(), policy=policy)
    equal(summary, read_json(_artifact(output / "summary.json")), "Changed grade summary")
    require(
        summary["gate"] and markdown(summary, results).encode() == _artifact(output / "summary.md"),
        "Invalid human summary",
    )
    return summary


def git_head():
    value = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(re.fullmatch("[a-f0-9]{40}", value), "No commit")
    return value


def first_attempt(root=ROOT / "evals/reports/v0.1-first"):
    """Verify the complete earlier registration, including the failed validation."""
    files = {"protocol.json", "mandatory.json", "receipts.json"}
    splits = {"development", "validation"}
    require(root.is_dir() and not root.is_symlink(), "First measurement missing")
    require(
        {p.name for p in root.iterdir()} == files | splits,
        "First measurement inventory changed",
    )
    for split in splits:
        folder = root / split
        require(folder.is_dir() and not folder.is_symlink(), "First measurement split missing")
    files.update(f"{split}/manifest.json" for split in splits)
    payloads = {name: _artifact(root / name) for name in files}
    pins = {name: digest(raw) for name, raw in payloads.items()}
    equal(
        digest(encode(pins)),
        "6e62e4533a25b658f94805da6cda217254d16b289552340139e72899d8321904",
        "First measurement changed",
    )
    for split in splits:
        manifest = read_json(payloads[f"{split}/manifest.json"])
        equal(manifest["gate"], split == "development", "First measurement status changed")
        check_files(root / split, manifest["files"])
    return pins


def protocol():
    build = software("")
    return dict(
        schema="mica-experiment-1",
        measurement_version=2,
        first_attempt=first_attempt(),
        freeze=SNAPSHOT,
        mandatory=_mandatory(),
        source={k: build[k] for k in ("runtime", "harness", "lock", "protocol")},
        components=COMPONENTS,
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


def registration():
    raw = _artifact(REPORTS / "protocol.json")
    equal(digest(raw), archive_pin("protocol"), "Wrong protocol seal")
    spec = read_json(raw)
    equal(spec["mandatory"], _mandatory(), "Mandatory evidence changed")
    equal(spec["freeze"], SNAPSHOT, "Changed split")
    return spec


def _attest(split, spec):
    raw = _artifact(REPORTS / split / "manifest.json")
    equal(digest(raw), archive_pin(split), "Unsealed experiment")
    ledger = read_json(raw)
    require(ledger["split"] == split and ledger["gate"] is True, "Not a passed experiment")
    comparison = {k: ledger["software"][k] for k in spec["source"]}
    equal(comparison, spec["source"], "Acquisition software differs from registration")
    return ledger["software"]["commit"]


def authorize(split, commit, policy, runner, output):
    require(
        git_head() == commit and runner is capture and policy == "function",
        "Unapproved run settings",
    )
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
    require(not status, "Use a clean, committed candidate")
    spec = registration()
    equal(spec, protocol(), "Pre-registration drift")
    if split == "test":
        require(output == REPORTS / "test", "One official test directory only")
        require("test" not in read_json(_artifact(REPORTS / "receipts.json")), "Test already seen")
        raw = _artifact(REPORTS / "decision.json")
        equal(digest(raw), archive_pin("decision"), "Wrong decision seal")
        equal(read_json(raw), decision(), "Unbound candidate")
        summary = verify(
            REPORTS / "validation", "validation", expected_digest=archive_pin("validation")
        )
        require(summary["comparison"] == "retain function", "Decision mismatch")


def decision():
    spec = registration()
    baseline = _attest("development", spec)
    evaluated = _attest("validation", spec)
    return dict(
        release="v0.1",
        policy="function",
        model=spec["model"],
        k=spec["cutoffs"]["default"],
        split="test",
        runtime=spec["source"]["runtime"],
        freeze=SNAPSHOT,
        mandatory=spec["mandatory"],
        protocol=archive_pin("protocol"),
        development_commit=baseline,
        validation_commit=evaluated,
        validation_sha256=archive_pin("validation"),
        rationale="Neither alternative demonstrates non-regression in human effort. Keep function.",
    )


def run_paired(split, output=None):
    require(split in {"development", "validation"}, "No paired test run")
    if output is None:
        # A missing directory is a failed readback, never an acquisition request.
        out = REPORTS / split
        pin = archive_pin(split)
        verify(out, split, expected_digest=pin)
        print("Verified archived paired measurements without re-running", out)
        return
    path = Path(output)
    # mkdir(parents=True) must never visit a discarded component of a
    # path containing '..'. Preserve the leaf so a dangling link fails.
    out = path.parent.resolve() / path.name
    reports = REPORTS.parent.resolve(strict=True)
    require(
        path.name not in {"", ".."}
        and not out.is_symlink()
        and not out.is_relative_to(reports)
        # A case-insensitive volume may spell the same directory differently.
        and not any(p.exists() and p.samefile(reports) for p in (out, *out.parents)),
        "Use a fresh output directory outside the reports archive",
    )
    if not execute(split, out, git_head()):
        raise SystemExit(f"Study failed. See {out / 'manifest.json'}")
    print(out / "summary.md")


def archive_pin(split):
    evidence = read_json(_artifact(REPORTS / "receipts.json"))
    pin = evidence.get(split)
    require(isinstance(pin, str) and re.fullmatch(r"[a-f0-9]{64}", pin), "Missing archive pin")
    return pin
