"""Offline, independent references. No runtime imports or answer generation."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "evals/gold/release-v1"
SCENARIOS = ROOT / "synthetic/scenarios/release-v1"

# Independent revision inventory from the signed paper catalog.
CATALOG = {
    "F-BEACON": ("GLINT.1", "SHADE.1"),
    "F-CALL": ("SEND.1", "STORE.1"),
    "F-LEVEL": ("LEVEL-A.1", "LEVEL-B.1", "LEVEL-C.1", "LEVEL-D.1"),
    "F-LAMP": ("DC.1", "PULSE.1"),
    "F-TAG": ("INK.1", "INK.2", "WAX.1"),
}
FAMILIES = {
    "development": {"shelf-dial": 4, "route-tag": 4, "paired-beacons": 3, "stop-call": 3},
    "validation": {"mica-madder": 3, "mica-alder": 3, "mica-flint": 3},
    "test": {"mica-kite": 2, "mica-willow": 2, "mica-lark": 2},
}


def _distinct(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON member")
    return obj


def _invalid(value):
    raise ValueError(f"Invalid JSON value {value}")


def read_json(raw: bytes):
    return json.loads(raw, object_pairs_hook=_distinct, parse_constant=_invalid)


def encode(value):
    return json.dumps(
        value, sort_keys=True, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    ).encode()


def digest(raw: bytes):
    return hashlib.sha256(raw).hexdigest()


def locator(evidence):
    return "/".join(evidence[k] for k in ("role", "sheet", "cell"))


def _check_gold(case):
    classes = case["required"] + case["excluded"] + case["undetermined"]
    if sorted(classes) != sorted(CATALOG):
        raise ValueError("Reference does not uniquely classify the catalog")
    plans = case["acceptable_plans"]
    if not plans or not case["basis"] or not case["evidence"]:
        raise ValueError("Missing independent reference")
    expected = set(case["required"]) - set(case["unresolved"])
    if sorted(case["unresolved"]) != sorted(
        set(case["undetermined"]) | (set(case["required"]) - expected)
    ):
        raise ValueError("Unresolved catalog mismatch")
    if case["approval_eligible"] is not (not case["unresolved"] and not case["residuals"]):
        raise ValueError("Inconsistent eligibility")
    if type(case["critical_blocker"]) is not bool or (
        case["critical_blocker"] and case["approval_eligible"]
    ):
        raise ValueError("Inconsistent blocker")
    for plan in plans:
        if set(plan) != expected or any(rev not in CATALOG[owner] for owner, rev in plan.items()):
            raise ValueError("Reference selection inventory or owner mismatch")
    cells = set()
    for e in case["evidence"]:
        if e["scope"] not in {"CURRENT_ORDER", "HISTORICAL_REFERENCE", "PLANNED_USE"}:
            raise ValueError("Incorrect scope")
        key = locator(e)
        if key in cells or not re.fullmatch(r"(logic|switches|trim|pins)/\1/[A-E][1-9]\d*", key):
            raise ValueError("Missing or duplicate evidence address")
        cells.add(key)
    for link in case["links"]:
        if link["expected"] not in {"MERGE", "DO_NOT_MERGE"} or link["kind"] not in {
            "component",
            "current_fact",
            "copy_lineage",
            "composition_scope",
        }:
            raise ValueError("Unclassified join")
        if link["left"] == link["right"] or any(link[k] not in cells for k in ("left", "right")):
            raise ValueError("Missing or invalid join endpoint")


def references(split):
    """Load this split only. Never read test outcomes during development or validation."""
    if split not in FAMILIES:
        raise ValueError("Unknown split")
    data = read_json((GOLD / f"{split}.json").read_bytes())
    if data["schema_version"] != "mica-paper-reference-1" or data["split"] != split:
        raise ValueError("Mismatched split")
    result = {}
    counts = {}
    for case in data["cases"]:
        name = case["case_id"]
        family = case["family"]
        if name in result or not re.fullmatch("[A-Za-z0-9-]{1,32}", name):
            raise ValueError("Duplicate or invalid order")
        case.setdefault("residuals", [])
        _check_gold(case)
        counts[family] = counts.get(family, 0) + 1
        result[name] = case
    if counts != FAMILIES[split]:
        raise ValueError("Missing case or family drift")
    return result


def scoring_references(split):
    """Apply the separately pinned, pre-run ambiguity criterion to the original paper."""
    cases = references(split)
    if split == "development":
        raw = (GOLD.parent / "anchors.json").read_bytes()
        if digest(raw) != "1e5454e30dd0b28ea38261b1ca5ae8c40337225aaf4cc0af3d27a7f11dab0adb":
            raise ValueError("T02 development references changed")
        original = {c["case_id"]: c["outcome"] for c in read_json(raw)["cases"]}
        for case in cases.values():
            target = original.get(case["source"].removeprefix("anchors.json#"), {}).get(
                "function_id"
            )
            if target:
                case["issue_owner"] = target
    if split == "test":
        raw = (GOLD / "test-criteria.json").read_bytes()
        if digest(raw) != "a535bc1a450971edaf2cadcff3692de988c957e01669b7c97973d6bff82dc24a":
            raise ValueError("Changed ambiguity requirement")
        criteria = read_json(raw)
        if criteria["split"] != split:
            raise ValueError("Incorrect criterion partition")
        for key, condition in criteria["criteria"].items():
            cases[key]["required_issues"] = condition["required_issues"]
    return cases
