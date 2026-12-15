"""Cross-check native actions without relying on candidate or manual verdicts."""

from collections import defaultdict
from itertools import combinations

from busconfig.domain.condition_overlap import compare_conditions
from busconfig.domain.order_sources import issue
from busconfig.domain.serialization import canonical_json

VERSION = "source-actions-v2"
_MAX_PAIRS = 256
_MAX_DOMAIN_REFS = 128


def applies(order):
    return order is not None and sum(r.behavior is not None for r in order.requirements) > 1


def _canonical(links):
    # The linker accepts complete groups and chooses the smallest native ID.
    subjects = {}
    for link in links:
        if link.disposition == "ACCEPTED":
            pair = (link.source_entity_id, link.target_entity_id)
            for subject in pair:
                subjects[subject] = min(*pair, subjects.get(subject, subject))
    return subjects


def _domain_owners(order, canonical, domain):
    """Only current, parsed evidence for this device may restrict simultaneous inputs."""
    if not domain or not domain.evidence_ids:
        return None
    if len(domain.evidence_ids) > _MAX_DOMAIN_REFS:
        return set()
    wanted = set(domain.evidence_ids)
    supported = defaultdict(set)
    current = {b.block_id for b in order.source_blocks if b.effective_status == "CURRENT"}
    disputed = {
        ref
        for problem in order.issues
        if problem.severity == "BLOCKING"
        for ref in problem.evidence_ids
    }
    # A contrary assertion invalidates its block as a whole-domain citation,
    # including when another statement in that cell remains usable as a fact.
    assertions = {a.assertion_id: a for a in order.assertions}
    for fact in order.facts:
        if fact.review_state == "CONFIRMED":
            disputed.update(
                ref
                for ref in fact.assertion_ids
                if canonical_json(assertions[ref].value) != canonical_json(fact.value)
            )
    for clause in order.clauses:
        block = clause.source_span.block_id
        if (
            clause.statement_scope != "CURRENT_ORDER"
            or clause.disposition != "PARSED"
            or not disputed.isdisjoint((block, clause.clause_id, *clause.assertion_ids))
        ):
            current.discard(block)
    for clause in order.clauses:
        block = clause.source_span.block_id
        if block not in current or not clause.subject_id:
            continue
        subject = canonical.get(clause.subject_id, clause.subject_id)
        for ref in (block, *clause.assertion_ids):
            if ref in wanted:
                supported[subject].add(ref)
    return {subject for subject, refs in supported.items() if refs == wanted}


def _verdict(left, right, domain, valid):
    disagree = canonical_json(left.value) != canonical_json(right.value) or any(
        a is not None and b is not None and a != b
        for a, b in ((left.delay_ms, right.delay_ms), (left.polarity, right.polarity))
    )
    # Predicate model equality uses Python scalar equality (False == 0).
    reset = (
        left.reset is not None
        and right.reset is not None
        and canonical_json(left.reset) != canonical_json(right.reset)
    )
    if not (disagree or reset):
        return None
    if not valid:
        return "UNVERIFIED_BEHAVIOR"
    shared = compare_conditions(left.condition, right.condition, domain)
    if shared == "DISJOINT":
        return None
    if disagree:
        return "UNVERIFIED_BEHAVIOR" if shared == "UNKNOWN" else "SOURCE_CONFLICT"
    # Two explicit reset predicates may differ without proving a simultaneous
    # contrary output. Never infer a missing reset or an event priority.
    if compare_conditions(left.reset, right.reset, domain) != "EQUIVALENT":
        return "UNVERIFIED_BEHAVIOR"
    return None


def findings(order):
    """Recheck immutable requirements. Keep historic link and manual records intact."""
    if not applies(order):
        return
    canonical = _canonical(order.links)
    domain = order.context.behavior_domain if order.context else None
    owners = _domain_owners(order, canonical, domain)
    actions = {r.requirement_id: r.behavior for r in order.requirements if r.behavior}
    groups = defaultdict(list)
    for clause in order.clauses:
        action = actions.get(clause.requirement_id)
        if not action or clause.statement_scope != "CURRENT_ORDER":
            continue
        if not clause.subject_id:
            yield issue(
                "UNVERIFIED_BEHAVIOR",
                order.order_snapshot_id,
                clause.clause_id,
                (clause.clause_id, clause.requirement_id, clause.source_span.block_id),
                "Identify the device for this action before comparing its output.",
            )
            continue
        key = canonical.get(clause.subject_id, clause.subject_id)
        groups[key, action.output].append((clause, action))
    existing = defaultdict(set)
    for blocker in order.issues:
        if blocker.code == "SOURCE_CONFLICT" and blocker.severity == "BLOCKING":
            for ref in blocker.evidence_ids:
                existing[ref].add(blocker.issue_id)
    remaining = _MAX_PAIRS
    for (subject, output), records in sorted(groups.items()):
        valid = owners is None or subject in owners
        for (a, left), (b, right) in combinations(records, 2):
            refs = [
                a.clause_id,
                b.clause_id,
                a.source_span.block_id,
                b.source_span.block_id,
                a.requirement_id,
                b.requirement_id,
            ]
            if not remaining:
                yield issue(
                    "UNVERIFIED_BEHAVIOR",
                    order.order_snapshot_id,
                    subject,
                    refs,
                    "Source action limit reached. Clarify the overlapping rules.",
                )
                return
            remaining -= 1
            if existing[a.clause_id] & existing[b.clause_id]:
                continue
            if not (code := _verdict(left, right, domain, valid)):
                continue
            if valid and domain:
                refs.extend(domain.evidence_ids)
            message = (
                f"Resolve simultaneous contrary actions for {output}."
                if code == "SOURCE_CONFLICT"
                else f"Clarify the input domain, triggers and resets for output {output}."
            )
            yield issue(code, order.order_snapshot_id, subject, refs, message)
