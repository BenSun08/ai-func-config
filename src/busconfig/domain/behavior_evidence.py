"""Tie each cited input domain to the effective evidence for one resolved device."""

from collections import defaultdict

from busconfig.domain.serialization import canonical_json

VERSION = "domain-evidence-v2"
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
    # A correction retires the entire cited cell and its changed clause.
    # Independently projected statements have their own spans and identities.
    assertions = {a.assertion_id: a for a in order.assertions}
    contrary = {
        ref
        for fact in order.facts
        if fact.review_state == "CONFIRMED"
        for ref in fact.assertion_ids
        if ref not in assertions
        or canonical_json(assertions[ref].value) != canonical_json(fact.value)
    }
    corrected = set()
    for clause in clauses:
        block = clause.source_span.block_id
        if (
            clause.statement_scope != "CURRENT_ORDER"
            or clause.disposition != "PARSED"
            or not disputed.isdisjoint((block, clause.clause_id, *clause.assertion_ids))
        ):
            current.discard(block)
        if not contrary.isdisjoint(clause.assertion_ids):
            corrected.add(block)
    for clause in clauses:
        block = clause.source_span.block_id
        if block not in current or not clause.subject_id:
            continue
        subject = canonical.get(clause.subject_id, clause.subject_id)
        if block in corrected:
            # A primary assertion can cover several lines. Never use it
            # or a sibling value of the same multi-field projection here.
            if not clause.projects_values or not contrary.isdisjoint(clause.assertion_ids):
                continue
            refs = clause.assertion_ids
        else:
            refs = (block, *clause.assertion_ids)
        supported[subject].update(wanted.intersection(refs))
    return {subject for subject, refs in supported.items() if refs == wanted}
