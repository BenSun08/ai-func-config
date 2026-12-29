"""Isolated native comparison. Never write a label or a mapping to a project."""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Annotated, Self

from pydantic import Field, TypeAdapter, model_validator

from busconfig.desktop.boundary import Fault
from busconfig.desktop.storage import directory_id, local
from evals.desktop.acquire import save
from evals.desktop.inventory import SYSTEMS
from evals.desktop.protocol import (
    Attempt,
    Digest,
    Mode,
    Model,
    Observation,
    Registration,
    System,
    Token,
    identity,
    read,
    validated_attempts,
)
from evals.desktop.score import rate
from evals.selection.reference import (
    Alignment,
    Catalog,
    Local,
    Reference,
    read_reference,
    reconcile,
)

VERSION = "native-comparison-v2"
INVENTORY = TypeAdapter(tuple[Alignment, ...])
Statement = Annotated[str, Field(min_length=1, max_length=2048, pattern=r"\S")]
AMBIGUOUS_IDENTITY = frozenset(
    {
        "missing_system",
        "unknown_system",
        "invalid_function",
        "invalid_choice",
        "parent_conflict",
        "duplicate_choice",
    }
)


class Observed(Observation):
    # A confirmed clarification contributes a request digest as an evidence reference.
    evidence: tuple[Token | Digest, ...]


class Frozen(Model):
    """A previously captured observation. An empty selection still has a group record."""

    order: Token
    family: Token
    mode: Mode
    library: Digest
    inputs: Digest
    confirmation: Digest | None = None
    attempt: Annotated[int, Field(ge=1, le=1)]
    root: Annotated[str, Field(pattern=r"^r0_[0-9a-f]{32}$")] | None
    revision: Annotated[str, Field(pattern=r"^(r0_[0-9a-f]{32}|rn_[0-9a-f]{64})$")] | None
    receipt: Digest
    blocking: bool
    groups: tuple[Observed, ...]
    failure: Token | None = None
    fallback: Token | None = None
    unresolved_demands: tuple[Token, ...] | None = None

    @model_validator(mode="after")
    def complete(self) -> Self:
        if self.failure:
            if self.groups or self.revision or self.root or self.fallback or not self.blocking:
                raise ValueError("A failed attempt cannot supply observations")
        elif not self.root or not self.revision or not self.groups:
            raise ValueError("Missing revision inventory")
        if self.fallback and self.mode == "disabled":
            raise ValueError("A disabled arm cannot fall back")
        if self.unresolved_demands and len(set(self.unresolved_demands)) != len(
            self.unresolved_demands
        ):
            raise ValueError("Duplicate demand")
        return self

    @classmethod
    def from_attempt(cls, catalog: Catalog, plan: Registration, item: Attempt) -> Self:
        """Project one retained v1 first attempt without reopening the application or labels."""
        validated_attempts(plan, [item])
        case = next(c for c in plan.cases if c.order == item.order)
        family = next(f for f in plan.families if item.order in f.orders)
        arm = next(a for a in plan.arms if a.name == item.arm)
        registered = {
            (g.system, g.function, choice, g.critical != "ordinary")
            for g in case.groups
            for choice in g.choices
        }
        actual = {(r.system, r.function, r.choice, r.critical) for r in catalog.rows}
        if case.library != catalog.release or registered != actual:
            raise ValueError("Unmatched registered inventory")
        root = item.r0
        return cls(
            order=item.order,
            family=family.family_id,
            mode=arm.mode,
            library=case.library,
            inputs=case.native(),
            attempt=item.attempt,
            root=root.revision if root else None,
            revision=root.revision if root else None,
            receipt=identity(item),
            blocking=root.blocking if root else True,
            groups=tuple(Observed(**o.model_dump()) for o in root.groups) if root else (),
            failure=item.failure,
            fallback=item.fallback,
        )


class Pair(Model):
    source: Local
    target: Token
    body: Digest


class Adjudication(Model):
    mapping: Token
    reference: Digest
    order: Token
    scope: Token
    system: System
    source_release: Digest
    target_release: Digest
    source_version: Token
    target_version: Token
    source: Local
    target: Token
    pairs: Annotated[tuple[Pair, ...], Field(min_length=1)]
    reviewer: Statement
    reason: Statement
    without_predictions: bool

    @model_validator(mode="after")
    def independent(self) -> Self:
        if not self.without_predictions:
            raise ValueError("Adjudication must be independent of predictions")
        return self


def _mapped(catalog, human, groups, order, decisions):
    """Only whole-group, lossless, independently established renumberings may be added."""
    sources = {(g.system, g.local): g for g in groups if g.reference}
    targets = {g.catalog[0].function: g for g in groups if g.catalog}
    used, added = set(), {}
    for d in decisions:
        key = d.system, d.source
        source = sources.get(key)
        target = targets.get(d.target)
        if (
            not source
            or not target
            or key in used
            or d.target in added
            or not source.reasons
            or not target.reasons
            or (source is not target and (source.catalog or target.reference))
            or target.system != d.system
            or source.conflicts
            or target.conflicts
            or d.reference != human.pin
            or not d.order == order == human.order
            or not d.scope == catalog.scope == human.scope
            or d.source_release != human.release
            or d.target_release != catalog.release
            or d.source_version != human.version
            or d.target_version != catalog.version
            or (d.source_release == d.target_release and d.source_version != d.target_version)
        ):
            raise ValueError("Unbound, overlapping or ambiguous adjudication")
        expected = {r.choice: r.body for r in source.reference}
        actual = {r.choice: r.body_digest for r in target.catalog}
        positive = [r.choice for r in source.reference if r.mark == "是"]
        if (
            len(expected) != len(source.reference)
            or len(expected) != len(d.pairs)
            or len(actual) != len(d.pairs)
            # Swapping two versions with identical bodies must never change the score.
            or len(set(actual.values())) != len(actual)
            or expected != {p.source: p.body for p in d.pairs}
            or actual != {p.target: p.body for p in d.pairs}
            or len(positive) > 1
            or any(r.mark not in ("是", "否") for r in source.reference)
        ):
            raise ValueError("Mapping must preserve every body and complete label")
        mapped = next((p.target for p in d.pairs if p.source in positive), None)
        used.add(key)
        added[d.target] = d.mapping, source, mapped
    return added


def _risk(group, obs):
    if not obs:
        return []
    choices = set(obs.choices)
    critical = []
    if len(obs.choices) > 1:
        critical.append("multiple_selections")
    if choices - {r.choice for r in group.catalog}:
        critical.append("wrong_owner")
    if choices - (set(obs.verified) & set(obs.candidates)):
        critical.append("unverified_selection")
    return critical


def _score(stage, group, source, obs, expected, mapping, errors):
    selected = list(obs.choices) if obs else []
    tp = int(expected is not None and expected in selected)
    fp, fn = len(selected) - tp, int(expected is not None and not tp)
    tags = list(errors)
    if stage.blocking:
        tags.append("blocked")
    if stage.fallback:
        tags.append("fallback")
    if stage.failure:
        cause = "failed_attempt"
    elif fn and expected not in obs.candidates:
        cause = "candidate_coverage"
        tags.append("expected_not_retrieved")
    elif (fn and expected not in obs.verified) or "unverified_selection" in errors:
        cause = "validation"
        if fn and expected not in obs.verified:
            tags.append("expected_not_verified")
    else:
        cause = "selection"
    owner = group.catalog[0]
    if fp:
        kind = "wrong" if fn else "extra"
    elif fn:
        kind = "missed"
    else:
        kind = "match" if tp else "negative"
    return {
        "system": group.system,
        "function": owner.function,
        "kind": kind,
        "critical_mismatch": bool(owner.critical and not stage.failure and (fp or fn)),
        "actual": selected,
        "expected": expected,
        "mapping": mapping,
        "reference_lines": [r.line for r in source.reference],
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "difference": identity(
            [
                stage.order,
                stage.mode,
                stage.receipt,
                stage.revision,
                owner.function,
                expected,
                mapping,
            ]
        )
        if fp or fn
        else None,
        "stage": cause if fp or fn else None,
        "tags": tags if fp or fn else [],
        "evidence": list(obs.evidence) if obs else [],
        "trace": obs.trace if obs else None,
    }


def _metrics(rows):
    tp, fp, fn = (sum(r[k] for r in rows) for k in ("tp", "fp", "fn"))
    return dict(
        groups=len(rows),
        tp=tp,
        fp=fp,
        fn=fn,
        precision=rate(tp, tp + fp),
        recall=rate(tp, tp + fn),
    )


def _coverage(rows):
    excluded = Counter(r["primary"] for r in rows if r["primary"])
    totals = {
        k: sum(r[k] for r in rows)
        for k in (
            "catalog_rows",
            "reference_rows",
            "catalog_only",
            "reference_only",
            "missing_choices",
            "extra_choices",
            "structural",
            "comparable",
            "positive_marks",
            "positives",
            "negatives",
            "unknown",
            "proposals",
            "comparable_proposals",
            "comparable_positives",
            "critical_unresolved",
        )
    }
    return {
        "groups": len(rows),
        "excluded": dict(excluded),
        "excluded_count": excluded.total(),
        **totals,
        "positive_coverage": rate(totals["comparable_positives"], totals["positives"]),
        "proposal_coverage": rate(totals["comparable_proposals"], totals["proposals"]),
    }


def _breakdown(rows, count):
    by_system = {s: [] for s in SYSTEMS}
    for row in rows:
        system = row["system"] if row["system"] in SYSTEMS else "unassigned"
        by_system.setdefault(system, []).append(row)
    return dict(
        overall=count(rows),
        systems={s: count(data) for s, data in by_system.items()},
        rows=rows,
    )


def _scores(rows, unresolved):
    return _breakdown(rows, _metrics) | {
        "critical_mismatches": [r["function"] for r in rows if r["critical_mismatch"]],
        "critical_unresolved": sorted(unresolved),
    }


def _stage(groups, stage, mappings):
    seen = {o.function: o for o in stage.groups}
    strict, added, coverage, critical = [], [], [], {}
    unresolved = set()
    for g in groups:
        owner = g.catalog[0] if g.catalog else None
        function = owner.function if owner else None
        obs = seen.get(function)
        proposals = len(obs.choices) if obs else 0
        if errors := _risk(g, obs):
            critical[function] = errors
        comparable = not g.reasons
        marks = [r.mark for r in g.reference]
        complete = (
            bool(marks)
            and set(marks) <= {"是", "否"}
            and marks.count("是") <= 1
            and not AMBIGUOUS_IDENTITY.intersection(g.reasons)
        )
        if owner and owner.critical and (not comparable or stage.failure):
            unresolved.add(function)
        positive = complete and "是" in marks
        negative = complete and "是" not in marks and g.structural
        coverage.append(
            dict(
                system=g.system,
                local=g.local,
                function=function,
                structural=g.structural,
                comparable=comparable,
                catalog_rows=len(g.catalog),
                reference_rows=len(g.reference),
                catalog_only=not g.reference,
                reference_only=not g.catalog,
                missing_choices=len(g.missing),
                extra_choices=len(g.extra),
                positive_marks=marks.count("是"),
                positives=positive,
                negatives=negative,
                unknown=not (positive or negative),
                primary=g.primary,
                reasons=list(g.reasons),
                proposals=proposals,
                comparable_proposals=proposals if comparable else 0,
                comparable_positives=g.label is not None,
                critical_unresolved=function in unresolved,
                actual=list(obs.choices) if obs else [],
                candidates=list(obs.candidates) if obs else [],
                verified=list(obs.verified) if obs else [],
                evidence=list(obs.evidence) if obs else [],
                trace=obs.trace if obs else None,
            )
        )
        if comparable:
            row = _score(stage, g, g, obs, g.label, None, errors)
            if row["critical_mismatch"]:
                critical.setdefault(function, []).append("critical_mismatch")
            strict.append(row)
        elif function in mappings:
            version, source, expected = mappings[function]
            added.append(_score(stage, g, source, obs, expected, version, errors))
    unresolved_after = unresolved if stage.failure else unresolved - mappings.keys()
    return {
        **stage.model_dump(mode="json", exclude={"groups"}),
        "critical": critical,
        "coverage": _breakdown(coverage, _coverage)
        | {
            "unresolved_demands": None
            if stage.unresolved_demands is None
            else len(stage.unresolved_demands)
        },
        "strict": _scores(strict, unresolved),
        "added": _scores(added, unresolved_after.intersection(mappings)),
        "combined": _scores(strict + added, unresolved_after),
    }


def validate_inputs(catalog, r0, rn):
    owners = {r.function for r in catalog.rows}
    if r0.revision != r0.root or r0.confirmation:
        raise ValueError("The first observation must be R0")
    if rn and (
        r0.failure
        or rn.failure
        or rn.blocking
        or rn.inputs != r0.inputs
        or (rn.revision != r0.root and rn.receipt == r0.receipt)
        or not rn.confirmation
        or (rn.revision != r0.root and not rn.revision.startswith("rn_"))
        or rn.order != r0.order
        or rn.root != r0.root
        or rn.family != r0.family
        or rn.mode != r0.mode
        or rn.fallback != r0.fallback
        or (rn.revision == r0.revision and rn.model_copy(update={"confirmation": None}) != r0)
    ):
        raise ValueError("Unmatched confirmed observation")
    for stage in [r0, rn]:
        if not stage:
            continue
        if stage.library != catalog.release or (
            not stage.failure
            and (len(stage.groups) != len(owners) or {o.function for o in stage.groups} != owners)
        ):
            raise ValueError("Incomplete or unregistered observation inventory")


def report(
    catalog: Catalog,
    human: Reference,
    r0: Frozen,
    rn: Frozen | None = None,
    *,
    adjudications=(),
):
    validate_inputs(catalog, r0, rn)
    adjudications = tuple(adjudications)
    groups = reconcile(catalog, human, order=r0.order)
    mappings = _mapped(catalog, human, groups, r0.order, adjudications)
    return {
        "version": VERSION,
        "decision": "diagnostic",
        "catalog": identity(catalog),
        "reference": human.pin,
        "reference_order": human.order,
        "reference_scope": human.scope,
        "catalog_scope": catalog.scope,
        "catalog_version": catalog.version,
        "reference_version": human.version,
        "reference_release": human.release,
        "adjudications": [d.model_dump(mode="json") for d in adjudications],
        "inventory": INVENTORY.dump_python(groups, mode="json"),
        "stages": {
            name: _stage(groups, stage, mappings)
            for name, stage in (("R0", r0), ("Rn", rn))
            if stage
        },
    }


def _destination(path):
    """Refuse project stores, copies, delivery pairs and Git checkouts before reading H."""
    path = local(path.absolute())
    if path.exists():
        raise ValueError("Use a new report path")
    for parent in path.parents:
        if parent.name.casefold().startswith(("busconfig-", ".pair-")) or any(
            (parent / name).is_file()
            for name in ("project.sqlite", "审核明细.xlsx", "交付配置.xlsx", ".git", ".git/HEAD")
        ):
            raise ValueError("Use a separate evaluation directory")
    return directory_id(path.parent)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "r0", "rn", "reference", "adjudications"):
        required = name not in ("rn", "adjudications")
        parser.add_argument("--" + name, type=Path, required=required)
        parser.add_argument("--" + name + "-pin", required=required)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    pins = {}

    def checked(name):
        file, pin = getattr(args, name), getattr(args, name + "_pin")
        if file is None and pin is None:
            return None
        if not file or not pin or identity(data := read(local(file.absolute()))) != pin:
            raise ValueError("Unpinned input")
        if data is None:
            raise ValueError("Missing input record")
        pins[name] = pin
        return data

    try:
        destination = _destination(args.output)
        catalog = Catalog.parse(checked("catalog"))
        r0 = Frozen.parse(checked("r0"))
        value = checked("rn")
        rn = Frozen.parse(value) if value is not None else None
        validate_inputs(catalog, r0, rn)
        data = checked("adjudications")
        if data is not None and not isinstance(data, list):
            raise ValueError("Expected independent adjudication records")
        mappings = tuple(Adjudication.parse(d) for d in data or ())
        human = read_reference(local(args.reference.absolute()), expected_pin=args.reference_pin)
        data = report(catalog, human, r0, rn, adjudications=mappings)
        data["input_pins"] = {**pins, "reference": human.pin}
        if _destination(args.output) != destination:
            raise ValueError("Changed evaluation directory")
        receipt = save(args.output, data)
    except (
        Fault,
        ValueError,
        OSError,
        LookupError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        raise SystemExit(
            "Comparison rejected. Verify the separate inputs and their pins."
        ) from None
    print(json.dumps({"version": VERSION, "report": receipt}))


if __name__ == "__main__":
    main()
