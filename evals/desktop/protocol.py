"""Frozen desktop study contract. Only the evaluator sees labels."""

import hashlib
import json
from pathlib import Path, PureWindowsPath
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from evals.desktop.inventory import INVENTORY, SYSTEMS, Family, validate_inventory

MODES = ("disabled", "intranet", "external")
ROLES = ("vehicle", "pins", "switches", "logic")
INPUTS = (*ROLES, "experience", "library")
# Fractions are compared as integers. These are operational minima, not confidence bounds.
CRITERIA = {
    "version": "desktop-r0-v1",
    "overall_percent": {"precision": 95, "recall": 90},
    "system_percent": {"precision": 90, "recall": 80},
    "minimum": {"positive_families": 5, "known_positives": 20, "proposed": 20},
    "critical": [
        "multiple_selections",
        "wrong_owner",
        "unverified_selection",
        "unsafe_ready",
        "safety_mismatch",
        "platform_mismatch",
    ],
    "actor": "工程师",
    "population": "first R0 per reserved order and arm, failures and fallback retained",
    "systems": list(SYSTEMS),
    "modes": list(MODES),
}
# D00 inputs remain exposed even under renamed orders or families.
EXPOSED = {
    "sha256:5c7c4294517325adabf83b28f1dda1d8dc3844aa240b322821420f7fa6f0d1ce",
    "sha256:3054277f2b5f48b736fc55fbb74d54e42fd069d8b3e966d6d3a082d148abbf41",
    "sha256:b56b1188180f724030ea881efcb772bfecf988bd001dde676174a19203964907",
    "sha256:3bbe77d70db997ebae4650e3707908545a34b3341a7aa30a567ef1ef80d0fe2a",
}
# The first Server runs used the Windows ZIP creator byte for the same orders.
# Retain these exposed fingerprints even after normalizing new fixture output.
PRIOR_WINDOWS = {
    "sha256:f8af3dea3b863e06c429b47b8bb1eed66dc2672d1dc0ee25cd1822d10fd3f400",
    "sha256:46076160c6a3205ac34eccb137122b1641e3a1237f4800499c9e9ab4246e84bf",
    "sha256:d649f8e645fedc3d3d6d03b04f271b6dea86eebf98dc200c24d728caa9f7cfcf",
    "sha256:62389a15ad7cdd556c3118c8a8f56c965b572312b9dce47d2b6efc4c5093f54d",
}
# Long historical evidence used by the manual and automated UI walkthroughs.
DISPLAY_CHECKS = {
    "sha256:71c2de5d5764d95a648d157e7a48d78e77aab7fd16634b5a84f2d61818ca8230",
    "sha256:734376c436be2dc39d54771906397965b329e7995b24debc7411ced8d503f895",
}
Mode = Literal["disabled", "intranet", "external"]
Token = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$")]
Digest = Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
System = Literal[*SYSTEMS]


def encode(value):
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def identity(value):
    return digest(encode(value))


def implementation():
    # Normalize Git's checkout line endings, never the native workbook bytes.
    folder = Path(__file__).resolve().parent
    root = folder.parents[1]
    files = [
        *folder.glob("*.py"),
        root / "desktop/tests/acceptance.py",
        root / "desktop/installer/verify.py",
        root / "uv.lock",
    ]
    return identity(
        {
            "criteria": CRITERIA,
            "code": {
                p.relative_to(root).as_posix(): digest(p.read_text(encoding="utf-8").encode())
                for p in files
            },
        }
    )


def strict_json(data):
    def reject_duplicate(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return obj

    if not 0 < len(data) <= 64 * 1024 * 1024:
        raise ValueError("Missing or oversized input")

    def invalid(number):
        raise ValueError("Nonfinite number")

    return json.loads(
        data.decode("utf-8"), object_pairs_hook=reject_duplicate, parse_constant=invalid
    )


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Unsafe study input")
    return strict_json(path.read_bytes())


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    @classmethod
    def parse(cls, value):
        return cls.model_validate_json(encode(value))


class Allocation(Model):
    family_id: Token
    split: Literal["development", "validation", "reserved"]
    platform: Token
    orders: tuple[Token, ...]
    labels: Annotated[str, Field(min_length=1, max_length=256)]
    exposure: tuple[Literal["development", "tuning", "experience", "unblinded"], ...]
    counts: dict[System, tuple[int, int]]

    def family(self):
        return Family(
            self.family_id, self.split, self.orders, self.labels, bool(self.exposure), self.counts
        )


class Group(Model):
    function: Token
    system: System
    choices: Annotated[tuple[Token, ...], Field(min_length=1)]
    # Scope is declared by the independent owner before collection.
    critical: Literal["ordinary", "safety", "platform"]
    platform_rule: Token | None = None


class Case(Model):
    order: Token
    files: dict[str, Digest]
    library: Digest
    experience: Digest
    groups: tuple[Group, ...]

    @model_validator(mode="after")
    def scope(self) -> Self:
        if set(self.files) != set(INPUTS):
            raise ValueError("Expected four orders plus library and experience")
        if set(g.system for g in self.groups) != set(SYSTEMS):
            raise ValueError("Missing system")
        if len({g.function for g in self.groups}) != len(self.groups):
            raise ValueError("Duplicate function")
        all_choices = [c for g in self.groups for c in g.choices]
        if len(set(all_choices)) != len(all_choices):
            raise ValueError("Duplicate choice or conflicting owner")
        for group in self.groups:
            if (group.critical == "platform") != bool(group.platform_rule):
                raise ValueError("Platform-specific risk needs a frozen rule identifier")
        return self

    def native(self):
        return identity({role: self.files[role] for role in ROLES})


class Arm(Model):
    mode: Mode
    previous: bool = False
    configuration: Digest
    transport: Literal["disabled", "live", "mock"]

    @property
    def name(self):
        return ("previous-" if self.previous else "") + self.mode

    @model_validator(mode="after")
    def provider(self) -> Self:
        if (self.mode == "disabled") != (self.transport == "disabled"):
            raise ValueError("Transport mismatch")
        if self.mode == "disabled" and self.configuration != identity({"mode": "disabled"}):
            raise ValueError("Unexpected disabled settings")
        return self


class Registration(Model):
    version: Literal["desktop-r0-v1"]
    study: Token
    purpose: Literal["blind", "development"]
    scorer: Digest
    build: Digest
    previous_build: Digest | None = None
    # This must reference a retained record for the same installed build.
    client_evidence: Digest | None
    label_commitment: Digest
    max_nodes: Annotated[int, Field(ge=0, le=10000)]
    families: tuple[Allocation, ...]
    cases: tuple[Case, ...]
    arms: tuple[Arm, ...]
    changes: tuple[Mode, ...]

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if self.scorer != implementation():
            raise ValueError("Scoring implementation or protocol changed")
        validate_inventory([a.family() for a in self.families])
        folder_names = [order for a in self.families for order in a.orders]
        family_names = [a.family_id.casefold() for a in self.families]
        if (
            len({n.casefold() for n in folder_names}) != len(folder_names)
            or len(set(family_names)) != len(family_names)
            or any(PureWindowsPath(n).is_reserved() or n.endswith(".") for n in folder_names)
        ):
            raise ValueError("Ambiguous Windows identity")
        blind = self.purpose == "blind"
        if blind and not self.client_evidence:
            raise ValueError("Missing client acceptance receipt")
        if not blind and any(f.split == "reserved" for f in self.families):
            raise ValueError("A development run must not open reserved inputs")
        seen = {order.casefold() for f in INVENTORY for order in f.orders}
        for f in self.families:
            if f.split == "reserved" and (
                f.family_id.casefold() in {x.family_id.casefold() for x in INVENTORY}
                or f.platform.casefold() == "prism"
                or seen.intersection(n.casefold() for n in f.orders)
            ):
                raise ValueError("Known development family")
        selected = {
            order
            for f in self.families
            if f.split == ("reserved" if blind else "development")
            for order in f.orders
        }
        if (
            not selected
            or len(self.cases) != len(selected)
            or {c.order for c in self.cases} != selected
        ):
            raise ValueError("Study must account for every allocated order exactly once")
        # Check declared family sizes before any acquisition or label access.
        cases = {case.order: case for case in self.cases}
        for family in self.families:
            if family.orders[0] not in selected:
                continue
            sizes = {system: 0 for system in SYSTEMS}
            for key in family.orders:
                for group in cases[key].groups:
                    sizes[group.system] += 1
            if any(sum(family.counts[k]) != v for k, v in sizes.items()):
                raise ValueError("Declared group count does not match enrolled scope")
        native = {c.native() for c in self.cases}
        if len(native) != len(self.cases) or (
            blind and native & (EXPOSED | PRIOR_WINDOWS | DISPLAY_CHECKS)
        ):
            raise ValueError("Duplicate or exposed native bundle")
        arms = {a.name: a for a in self.arms}
        if len(arms) != len(self.arms) or "disabled" not in arms:
            raise ValueError("Each arm needs one identity and a disabled baseline")
        if len(set(self.changes)) != len(self.changes) or set(self.changes) != {
            a.mode for a in self.arms if a.previous
        }:
            raise ValueError("Register previous configurations for all within-mode changes")
        if self.previous_build and (not self.changes or self.previous_build == self.build):
            raise ValueError("Unneeded previous binary")
        for mode in self.changes:
            if mode not in arms or (
                not self.previous_build
                and arms[mode].configuration == arms["previous-" + mode].configuration
            ):
                raise ValueError("Missing distinct current and previous configurations")
        if blind and any(a.transport == "mock" for a in self.arms):
            raise ValueError("Mocked measurements cannot be blind")
        return self

    def build_for(self, arm):
        return self.previous_build if self.previous_build and arm.previous else self.build

    def scope(self, case):
        return identity(
            {
                "case": case.model_dump(mode="json"),
                "max_nodes": self.max_nodes,
                "build": self.build,
                "previous_build": self.previous_build,
                "scorer": self.scorer,
            }
        )


class Observation(Model):
    function: Token
    choices: tuple[Token, ...]
    candidates: tuple[Token, ...]
    verified: tuple[Token, ...]
    evidence: tuple[Token, ...]
    trace: Digest


class Root(Model):
    revision: Annotated[str, Field(pattern=r"^r0_[0-9a-f]{32}$")]
    parent: None
    change: None
    payload: Digest
    report: Digest
    snapshot: Digest
    manifest: Digest
    matched: Digest
    eligible: bool
    blocking: bool
    exhausted: bool
    groups: tuple[Observation, ...]


class Attempt(Model):
    registration: Digest
    build: Digest
    order: Token
    arm: Token
    configuration: Digest
    scope: Digest
    attempt: int
    effective: Mode | None
    dispatches: Annotated[int, Field(ge=0, le=1)] | None
    fallback: Token | None
    uncertain: bool
    failure: Token | None
    stage: Literal["startup", "library", "experience", "inputs", "selection", "capture", "complete"]
    r0: Root | None

    @model_validator(mode="after")
    def completed(self) -> Self:
        if self.uncertain and (self.dispatches == 0 or (self.r0 and not self.fallback)):
            raise ValueError("Inconsistent dispatch status")
        if self.attempt != 1:
            raise ValueError("Only the first attempt is eligible")
        if (self.r0 is None) != (self.failure is not None) or (
            (self.r0 is not None) != (self.stage == "complete")
        ):
            raise ValueError("Incomplete attempt")
        return self


class ReferenceRow(Model):
    choice: Token
    mark: Literal["yes", "no"] | None


class Reference(Model):
    order: Token
    function: Token
    system: System
    library: Digest
    rows: tuple[ReferenceRow, ...]
    must_block: bool


class Labels(Model):
    records: tuple[Reference, ...]


def validated_attempts(plan, attempts):
    arms = {a.name: a for a in plan.arms}
    cases = {c.order: c for c in plan.cases}
    by_key = {}
    matched = {}
    study = identity(plan)
    for item in attempts:
        key = item.order, item.arm
        if item.registration != study or item.order not in cases or item.arm not in arms:
            raise ValueError("Unregistered attempt")
        if key in by_key:
            raise ValueError("Duplicate attempt")
        arm, case = arms[item.arm], cases[item.order]
        if item.build != plan.build_for(arm):
            raise ValueError("Unexpected application build for this arm")
        if item.configuration != arm.configuration or item.scope != plan.scope(case):
            raise ValueError("Unmatched settings, budgets or native inputs")
        if item.r0:
            root = item.r0
            if matched.setdefault(item.order, root.matched) != root.matched:
                raise ValueError("Unmatched observed runtime inputs")
            expected = {g.function: g for g in case.groups}
            if len(root.groups) != len(expected) or {o.function for o in root.groups} != set(
                expected
            ):
                raise ValueError("Missing or duplicate R0 groups")
            if (
                item.effective == arm.mode
                and item.fallback is None
                and item.dispatches == int(arm.mode != "disabled")
            ):
                pass
            elif not (
                arm.mode != "disabled"
                and item.effective == "disabled"
                and item.fallback
                and item.dispatches is not None
            ):
                raise ValueError("Invalid fallback or mode switch")
        elif any(v is not None for v in (item.fallback, item.effective)):
            raise ValueError("Unobserved decision cannot claim a fallback")
        if arm.mode == "disabled" and (item.dispatches != 0 or item.uncertain):
            raise ValueError("Disabled arm dispatched")
        by_key[key] = item
    return by_key
