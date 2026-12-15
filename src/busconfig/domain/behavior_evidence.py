"""Tie each cited input domain to the effective evidence for one resolved device."""

from collections import defaultdict

from busconfig.domain.serialization import canonical_json

VERSION = "domain-evidence-v1"
_MAX_DOMAIN_REFS = 128


def applies(order):
    domain = order.context.behavior_domain if order and order.context else None
    return bool(domain and domain.evidence_ids and any(r.behavior for r in order.requirements))


def owners(order, clauses, canonical, domain):
    """Return the devices that support every citation, or None for an uncited domain."""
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
                if ref not in assertions
                or canonical_json(assertions[ref].value) != canonical_json(fact.value)
            )
    for clause in clauses:
        block = clause.source_span.block_id
        if (
            clause.statement_scope != "CURRENT_ORDER"
            or clause.disposition != "PARSED"
            or not disputed.isdisjoint((block, clause.clause_id, *clause.assertion_ids))
        ):
            current.discard(block)
    for clause in clauses:
        block = clause.source_span.block_id
        if block not in current or not clause.subject_id:
            continue
        subject = canonical.get(clause.subject_id, clause.subject_id)
        for ref in (block, *clause.assertion_ids):
            if ref in wanted:
                supported[subject].add(ref)
    return {subject for subject, refs in supported.items() if refs == wanted}
