"""Bind displayed validation to immutable local and connected evidence."""

from collections import defaultdict
from typing import NamedTuple

from busconfig.domain.contracts import CandidateCheck
from busconfig.domain.reviews import manual_report_mismatch
from busconfig.domain.serialization import canonical_json
from busconfig.persistence.records import Conflict
from busconfig.validation.composition import (
    joint_trace_check,
    matching_requirements,
    participant_check_id,
    replay_composition,
)


def _index(records):
    result: dict[str, CandidateCheck] = {}
    for record in records:
        previous = result.setdefault(record.check_id, record)
        if previous is not record and canonical_json(previous) != canonical_json(record):
            raise Conflict("CHECK_MISMATCH")
    return result


def _pinned_trace(data, template, prepared, revisions, requirement):
    """Read the verifier from the original plan and check every local witness."""
    claims = [
        link
        for link in data.evidence.plan.coverage_claims
        if link.requirement_id == requirement and link.verification_method == "CONNECTED_TRACE"
    ]
    if len(claims) != len(revisions) or {link.config_revision_id for link in claims} != revisions:
        raise Conflict("CHECK_MISMATCH")
    verdict = claims[0].result
    version = verdict.verifier_version
    for link in claims:
        cid = link.config_revision_id
        key = participant_check_id(version, template.template_revision_id, cid, requirement)
        check = prepared.get(key)
        if (
            canonical_json(link.result) != canonical_json(verdict)
            or not check
            or check.config_revision_id != cid
            or check.comparator != version + "/participant"
            or check.requirement_ids != (requirement,)
            or not check.independently_supported
        ):
            raise Conflict("CHECK_MISMATCH")
    return verdict


def _connected(data, prepared):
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
        # An incomplete draft can retain allocations without a complete choice.
        if not all(owner in selections for owner in template.participants):
            continue
        requests = matching_requirements(template, evidence.order)
        if len(requests) != 1:
            raise Conflict("CHECK_MISMATCH")
        requirement = requests[0].requirement_id
        revisions = {selections[owner] for owner in template.participants}
        verdict = _pinned_trace(data, template, prepared, revisions, requirement)
        try:
            result = replay_composition(
                template,
                selections,
                evidence.order,
                data.knowledge,
                version=verdict.verifier_version,
            )
        except ValueError:
            raise Conflict("CHECK_MISMATCH") from None
        if (
            result.behavior.outcome != "PASS"
            or result.remaining_unknowns
            or canonical_json(result.behavior) != canonical_json(verdict)
        ):
            raise Conflict("CHECK_MISMATCH")
        yield from result.connection_checks
        for owner in template.participants:
            yield joint_trace_check(result, selections[owner], requirement)


class TemplateSource(NamedTuple):
    revision: str
    assertions: tuple[str, ...]


def _template_sources(data, checks, connected):
    """Bind a template citation to the specific obligation that supplied the check."""
    proof = data.evidence
    owners = {c.config_revision_id: c.function_id for c in data.knowledge.config_revisions}
    allocations = {
        (a.function_id, a.requirement_id): TemplateSource(
            a.template_revision_id, a.source_assertion_ids
        )
        for a in proof.preparation.allocations
        if a.template_revision_id
    }
    fields = {
        (t.template_revision_id, o.function_id, key)
        for t in data.knowledge.contents.compositions
        for o in t.obligations
        for key in o.required_fields
    }
    requirements = {r.requirement_id: r for r in proof.order.requirements}
    sources = {}
    for check in checks.values():
        owner = owners[check.config_revision_id]
        for rid in check.requirement_ids:
            allocation = allocations.get((owner, rid))
            if not allocation or allocation.revision not in check.evidence_ids:
                continue
            template, assertions = allocation
            if check.check_id in connected:
                # Ports cite the request. The joint trace also cites the interface.
                if check.method == "EXACT_FIELD":
                    assertions = requirements[rid].source_assertion_ids
            elif check.method == "APPROVED_RULE":
                version = check.comparator.removesuffix("/participant")
                if check.check_id != participant_check_id(
                    version, template, check.config_revision_id, rid
                ):
                    continue
            elif not (
                check.method == "EXACT_FIELD"
                and check.operands
                and (template, owner, check.operands.target) in fields
            ):
                continue
            if set(assertions) <= set(check.evidence_ids):
                sources[check.check_id] = TemplateSource(template, assertions)
    return allocations, sources


class CheckIndex:
    def __init__(self, snapshot, assessed):
        data = snapshot.artifacts
        # A legacy manual conflict invalidates new use. The inventory must
        # still match the exact checks and bytes of the registered original.
        if snapshot.retained_receipt is None and manual_report_mismatch(
            data.evidence.order.context.review, data.decision.payload.selections, data.report
        ):
            raise Conflict("CHECK_MISMATCH")
        prepared = _index(c for result in assessed.values() for c in result.checks)
        report = _index(data.report.checks)
        connected = _index(_connected(data, prepared))
        expected = _index((*prepared.values(), *connected.values()))
        self.allocations, self.templates = _template_sources(data, expected, connected)
        selected = set(data.decision.payload.selections.values())
        self.validated = defaultdict(list)
        self.by_obligation = defaultdict(list)
        self.rows = dict(prepared)
        self.missing = set()
        for key, check in report.items():
            cid = check.config_revision_id
            original = expected.get(key)
            template = self.templates.get(key)
            if (
                cid not in selected
                or original is None
                or canonical_json(check) != canonical_json(original)
                # A check cannot be its own source or cite another check.
                # A verified template can independently have the same name.
                or any(
                    ref in expected and (ref == key or template is None or template.revision != ref)
                    for ref in check.evidence_ids
                )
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
