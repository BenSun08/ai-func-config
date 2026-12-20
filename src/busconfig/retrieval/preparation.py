"""Prepare potential dependencies and local checks before selection."""

from busconfig.domain.contracts import AssessmentPreparation, Completeness, Demand, Function
from busconfig.domain.order_sources import issue
from busconfig.domain.serialization import canonical_hash
from busconfig.retrieval.candidates import (
    CatalogIndex,
    _retrieve_candidates,
    discover_candidates,
    expand_frontier,
)
from busconfig.retrieval.evidence import OrderIndex, _build_order_evidence, build_comparison_packet
from busconfig.validation.candidate import _check_candidate
from busconfig.validation.composition import allocation_conflicts, applicable_compositions
from busconfig.validation.constraints import RuleContext


def allocated_context(index, owner, knowledge, allocation):
    context = _build_order_evidence(index, Function(function_id=owner), knowledge)
    if allocation:
        context = context.model_copy(
            update={"allocation_hash": canonical_hash(allocation.obligations)}
        )
        context = context.model_copy(update={"projection_hash": context.projection_digest()})
    return context


def replay_preparation(order, knowledge, settings):
    """Rebuild checks from their named policy and inputs, ignoring supplied verdicts."""
    trace = discover_candidates(
        order,
        knowledge,
        policy=settings.policy
        if isinstance(settings, AssessmentPreparation)
        else settings.discovery_policy,
        row_limit=settings.row_limit,
    )
    limit = (
        settings.limit
        if isinstance(settings, AssessmentPreparation)
        else settings.preparation_limit
    )
    return prepare(order, knowledge, limit, trace, settings.candidate_pool is not None)


def prepare(order, knowledge, limit, discovery, freeze_row_pool):
    if type(limit) is not int or limit < 0:
        raise ValueError("Invalid preparation limit")
    if discovery is None:
        discovery = discover_candidates(order, knowledge)
    if freeze_row_pool and discovery.policy != "row":
        raise ValueError("A fixed pool needs replayable row discovery")
    pool = discovery.raw_revision_ids if freeze_row_pool else None
    outside = set()
    catalog = CatalogIndex(knowledge)
    index = OrderIndex(order)
    evaluator = RuleContext(order, knowledge, index=index)
    start = evaluator.evaluate({})
    local, allocation_issues = applicable_compositions(order, knowledge)
    # A rule may require a function with no native row. It may also be
    # inactive or excepted. Only the planner's current branch decides demand.
    additional = {r.action.function_id for r in catalog.rules if isinstance(r.action, Demand)}
    frontier = expand_frontier(
        order,
        knowledge,
        discovery,
        limit=limit,
        additional_roots=tuple(sorted(additional)),
    )
    missing = set(frontier.missing_knowledge_ids)
    issues = [*order.issues, *evaluator.issues, *allocation_issues]
    disputed_exclusion = False
    packets, assessments = {}, {}
    for owner in sorted(frontier.candidate_sets):
        allocation = local.get(owner)
        context = allocated_context(index, owner, knowledge, allocation)
        candidates = frontier.candidate_sets[owner]
        if allocation:
            candidates = _retrieve_candidates(context, catalog)
        family = (*candidates.candidates, *(e.candidate for e in candidates.exclusions))
        if not family or not candidates.search.complete:
            missing.add(owner)
        if pool is not None:
            outside.update(c.config_revision_id for c in family if c.config_revision_id not in pool)
            family = tuple(c for c in family if c.config_revision_id in pool)
        checked = tuple(
            _check_candidate(context, revision, allocation)
            for revision in sorted(family, key=lambda r: r.config_revision_id)
        )
        conflicts = ()
        if allocation:
            conflicts = tuple(
                allocation_conflicts(context, allocation, checked, index.current_clause_ids)
            )
        issues.extend(conflicts)
        retained = {c.config_revision_id for c in candidates.candidates}
        if any(
            c.config_revision_id not in retained and not any(k.proven_failure for k in c.checks)
            for c in checked
        ):
            missing.add(owner)
            disputed_exclusion |= bool(conflicts)
        packet = build_comparison_packet(
            context,
            candidates,
            [c for c in checked if c.config_revision_id in retained],
            obligations=allocation.obligations if allocation else (),
        )
        packets[owner] = packet
        assessments[context.context_hash] = checked
    scope = order.order_snapshot_id
    pending = frontier.pending_function_ids
    if pending:
        issues.append(
            issue(
                "PREPARATION_LIMIT_REACHED",
                scope,
                "preparation",
                pending,
                "Increase the preparation budget to cover the remaining functions.",
            )
        )
    if frontier.budget_exhausted and not pending:
        missing.add("unresolved-retrieval")
    missing.update(set(local) - packets.keys() - set(pending))
    if missing:
        issues.append(
            issue(
                "MISSING_ASSESSMENT_CONTEXT",
                scope,
                "preparation",
                missing,
                (
                    "Resolve the allocated field conflicts, then recheck the exclusions "
                    "and any incomplete retrieval."
                    if disputed_exclusion
                    else "Restore the missing family, rule or search context."
                ),
            )
        )
    if pool is not None:
        issues.append(
            issue(
                "REPLAY_ONLY",
                scope,
                "pool",
                pool,
                "A diagnostic row-pool replay cannot authorize a business decision.",
            )
        )
        if outside:
            issues.append(
                issue(
                    "INCOMPLETE_CANDIDATE_POOL",
                    scope,
                    "pool",
                    outside,
                    "The raw hits omit family members or potential dependencies.",
                )
            )
    incomplete = bool(missing or pending or allocation_issues or evaluator.issues or outside)
    return AssessmentPreparation(
        candidate_pool=pool,
        order_content_hash=index.order_hash,
        knowledge_hash=canonical_hash(knowledge),
        discovery_hash=frontier.discovery_hash,
        policy=discovery.policy,
        row_limit=discovery.row_limit,
        limit=limit,
        pending_function_ids=pending,
        packets=packets,
        assessments=assessments,
        guards=start.guards,
        allocations=tuple(a for p in packets.values() for a in p.obligations),
        completeness=Completeness(
            complete=not incomplete,
            supported_regions=tuple(packets),
            unsupported_regions=tuple(sorted(missing | set(pending) | outside)),
            mapped_columns=(),
            unmapped_columns=(),
            mandatory_sections_found=not incomplete,
        ),
        issues=tuple({i.issue_id: i for i in issues}.values()),
    )
