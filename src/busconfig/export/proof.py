"""Bind displayed validation to immutable local and connected evidence."""

from collections import defaultdict

from busconfig.domain.contracts import CandidateCheck
from busconfig.domain.serialization import canonical_json
from busconfig.persistence.records import Conflict
from busconfig.validation.composition import (
    joint_trace_check,
    matching_requirements,
    verify_composition,
)


def _index(records):
    result: dict[str, CandidateCheck] = {}
    for record in records:
        previous = result.setdefault(record.check_id, record)
        if previous is not record and canonical_json(previous) != canonical_json(record):
            raise Conflict("CHECK_MISMATCH")
    return result


def _connected(data):
    """Port and end-to-end checks exist only in whole-order validation.

    Reconstruct identities against the pinned participants. A missing
    report check must never be filled in from this verification pass.
    """
    evidence = data.evidence
    pins = {
        a.template_revision_id for a in evidence.preparation.allocations if a.template_revision_id
    }
    selections = data.decision.payload.selections
    for template in data.knowledge.contents.compositions:
        if template.template_revision_id not in pins:
            continue
        result = verify_composition(template, selections, evidence.order, data.knowledge)
        yield from result.connection_checks
        if result.behavior.outcome != "PASS" or result.remaining_unknowns:
            continue
        for requirement in matching_requirements(template, evidence.order):
            for owner in template.participants:
                yield joint_trace_check(result, selections[owner], requirement.requirement_id)


class CheckIndex:
    def __init__(self, data, assessed):
        prepared = _index(c for result in assessed.values() for c in result.checks)
        report = _index(data.report.checks)
        expected = _index((*prepared.values(), *_connected(data)))
        selected = set(data.decision.payload.selections.values())
        self.validated = defaultdict(list)
        self.by_obligation = defaultdict(list)
        self.rows = dict(prepared)
        self.missing = set()
        for key, check in report.items():
            cid = check.config_revision_id
            original = expected.get(key)
            if (
                cid not in selected
                or original is None
                or canonical_json(check) != canonical_json(original)
                or any(ref in expected for ref in check.evidence_ids)
            ):
                raise Conflict("CHECK_MISMATCH")
            self.rows[key] = check
            self.validated[cid].append(check)
            for requirement_id in check.requirement_ids:
                self.by_obligation[requirement_id].append(key)
        self.report_ids = set(report)
        for key, check in expected.items():
            if check.decision_role == "REQUIRED_CONDITION" and (
                key not in report or not check.independently_supported
            ):
                self.missing.add(check.config_revision_id)

    def complete(self, cid):
        return cid not in self.missing and any(
            c.decision_role == "REQUIRED_CONDITION" for c in self.validated[cid]
        )
