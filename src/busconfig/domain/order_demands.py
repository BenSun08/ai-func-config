"""Classify root demand from order evidence and the supplied catalog ID inventory."""

from collections import defaultdict
from dataclasses import dataclass

from busconfig.domain.condition_overlap import MAX_SOURCE_PAIRS, compare_conditions
from busconfig.domain.contracts import (
    DemandEvidence,
    FunctionAssessment,
    ResidualDemand,
    ValueState,
)
from busconfig.domain.order_sources import (
    CUSTOM_LINK_POLICY,
    CUSTOM_OBSERVATIONS,
    LABEL_FIELDS,
    SIGNAL_PROPERTIES,
    TERMINAL_PROPERTIES,
    V4_OR_LATER,
    V5_OR_LATER,
    V6_OR_LATER,
    V7_OR_LATER,
    V8_OR_LATER,
    V9_OR_LATER,
    issue,
)
from busconfig.domain.serialization import canonical_json


@dataclass(frozen=True)
class DemandClaim:
    subject: str
    evidence: tuple[str, ...]
    required: bool
    policy_id: str | None = None
    clause_id: str | None = None


def _predicate_key(predicate):
    def normalized(node):
        children = [normalized(child) for child in node.operands]
        if node.operator in {"ALL", "ANY"}:
            children.sort(key=canonical_json)
        return node.operator, node.signal, node.value, children

    return canonical_json(normalized(predicate))


def _behavior_conflicts(order, canonical, issues):
    requirements = {r.requirement_id: r for r in order.requirements}
    actions = defaultdict(list)
    for clause in order.clauses:
        requirement = requirements.get(clause.requirement_id)
        if requirement and (behavior := requirement.behavior):
            subject = canonical.get(clause.subject_id, clause.subject_id)
            actions[subject, _predicate_key(behavior.condition), behavior.output].append(
                (clause, behavior)
            )
    remaining = MAX_SOURCE_PAIRS
    for (subject, _, output), records in actions.items():
        values = {canonical_json(b.value) for _, b in records}
        delays = {b.delay_ms for _, b in records if b.delay_ms is not None}
        # Preserve historical ledgers. For new orders the independent finite
        # comparison checks explicit resets for all trigger spellings together.
        resets = (
            set()
            if order.context.link_policy
            else {_predicate_key(b.reset) for _, b in records if b.reset is not None}
        )
        polarities = {b.polarity for _, b in records if b.polarity is not None}
        if max(len(values), len(delays), len(resets), len(polarities)) > 1:
            if order.context.link_policy in V6_OR_LATER:
                # A common predicate can have an empty truth set. Cited domains
                # need the complete linked ledger to verify their ownership.
                # Leave these and inconclusive cases to the whole-order check.
                domain = order.context.behavior_domain
                if not remaining or (domain and domain.evidence_ids):
                    continue
                remaining -= 1
                trigger = records[0][1].condition
                if compare_conditions(trigger, trigger, domain) != "EQUIVALENT":
                    continue
            issues.append(
                issue(
                    "SOURCE_CONFLICT",
                    order.order_snapshot_id,
                    subject,
                    [
                        ref
                        for clause, _ in records
                        for ref in (clause.clause_id, clause.source_span.block_id)
                    ],
                    f"Confirm the output value, polarity, delay and reset for {output}.",
                )
            )


def _policy_claims(order, registry, native, observations, canonical, functions, facts, claims):
    fields = defaultdict(dict)
    for assertion in native:
        if assertion.value_state == ValueState.KNOWN:
            fields[assertion.subject_id][assertion.property] = assertion
    fact_lookup = {(f.subject_id, f.property): f for f in facts}
    cited = {
        c.assertion_ids[0]: c.clause_id
        for c in order.clauses
        if c.template_id == "native-field-v1" and c.assertion_ids
    }
    policies = {
        (p.layout_profile, p.subject, p.function_id): p for p in registry.completeness_policies
    }
    for raw_subject, obs in observations.items():
        subject = canonical.get(raw_subject, raw_subject)
        function = functions.get(subject)
        fitted, signed = (fields[raw_subject].get(k) for k in ("Fitted", "Signed by"))
        signed_fact = fact_lookup.get((subject, "Signed by"))
        if (
            not signed
            or signed_fact.value_state != ValueState.KNOWN
            or not fitted
            or type(fitted.value) is not bool
        ):
            continue
        # Each exact label carries its own reviewed policy. A second column
        # neither cancels a signature nor substitutes for a missing one.
        for label in sorted(obs.labels):
            policy = policies.get((obs.profile, label, function))
            if not policy or signed.value != policy.signer:
                continue
            if fitted.assertion_id not in cited:
                raise ValueError("Fitment requires its native source clause")
            claims[function].append(
                DemandClaim(
                    subject,
                    (fitted.assertion_id, signed.assertion_id, policy.source_ref),
                    fitted.value,
                    policy.policy_id,
                    cited[fitted.assertion_id],
                )
            )


def _assess(
    function, entries, instances, uncertain, conflicts, scope, complete, issues, missing, scoped
):
    positives = [claim for claim in entries if claim.required]
    negatives = [claim for claim in entries if not claim.required]
    policies = tuple(sorted({claim.policy_id for claim in entries if claim.policy_id}))
    covered = {claim.subject for claim in negatives if claim.policy_id}
    evidence = tuple(
        sorted({ref for claim in entries for ref in claim.evidence} | conflicts | missing)
    )
    questions = ()
    if conflicts or (positives and negatives):
        state, resolution = "UNDETERMINED", "CONFLICT"
        question = f"Is {function} required? Resolve conflicting current applicability evidence."
        issues.append(issue("SOURCE_CONFLICT", scope, function, evidence, question))
        questions = (question,)
    elif missing and positives:
        state, resolution = "UNDETERMINED", "NEEDS_EVIDENCE"
        question = f"Verify the missing current schedule evidence before enabling {function}."
        issues.append(issue("UNKNOWN_REQUIRED_FIELD", scope, function, evidence, question))
        questions = (question,)
    elif positives:
        state, resolution = "REQUIRED", "NEEDS_EVIDENCE"
    elif covered and instances <= covered and not covered & uncertain and complete:
        state, resolution = "NOT_REQUIRED", "EXCLUDED"
    else:
        state, resolution = "UNDETERMINED", "NEEDS_EVIDENCE"
        questions = (f"Confirm whether {function} is required for this order.",)
    return (
        FunctionAssessment(
            function_id=function,
            demand_state=state,
            resolution=resolution,
            candidate_revision_ids=(),
            preferred_config_revision_id=None,
            unresolved_questions=questions,
        ),
        DemandEvidence(
            function_id=function,
            evidence_ids=evidence,
            negative_ids=tuple(sorted({ref for c in negatives for ref in c.evidence}))
            if scoped
            else (),
            unverified_ids=tuple(sorted(missing)),
            policy_id=policies[0] if len(policies) == 1 else None,
        )
        if evidence
        else None,
    )


def pending_negatives(order):
    """Return negative claims on unresolved, undisputed roots.

    Incomplete schedule evidence remains explicitly unverified. Silence
    has no DemandEvidence. A reviewed answer leaves this set. Do not promote
    a partial schedule or ABSENT to a complete exclusion.
    """
    if not order.context or order.context.link_policy not in V7_OR_LATER:
        return {}
    pending = {
        root.function_id
        for root in order.root_demands
        if root.demand_state == "UNDETERMINED" and root.resolution == "NEEDS_EVIDENCE"
    }
    result = {}
    for item in order.demand_evidence:
        # Earlier ledgers have only negative claims on an undisputed pending root.
        refs = item.negative_ids if order.context.schedule else item.evidence_ids
        if item.function_id in pending and refs:
            result[item.function_id] = refs
    return result


def _uncatalogued_rows(order, native, canonical, functions, catalog, residual, issues):
    """Keep one residual per source row with no catalog owner for its facts."""
    if (
        order.context.language_profile != "mica-v1"
        and order.context.link_policy != CUSTOM_LINK_POLICY
    ):
        return
    owners = {}
    for a in native:
        if a.property not in (*LABEL_FIELDS, "Function ID"):
            continue
        subject = a.subject_id
        function = functions.get(canonical.get(subject, subject))
        if function in catalog:
            continue
        # Old snapshots used only the explicit Function ID. The current
        # policy includes label-based owners and rows without an assignment.
        if order.context.link_policy not in V4_OR_LATER and not (
            a.property == "Function ID"
            and a.value_state == ValueState.KNOWN
            and function == a.value
        ):
            continue
        if subject not in owners or a.property == "Function ID":
            owners[subject] = a, function
    anchors = {}
    observations = set()
    if order.context.link_policy == CUSTOM_LINK_POLICY:
        # A custom table can have properties without any label column.
        # Use its first substantive source clause if no native owner exists.
        by_block = {a.source_block_ids[0]: a for a in native}
        for clause in order.clauses:
            a = by_block.get(clause.source_span.block_id)
            if (
                a is None
                or clause.kind != "FACT"
                or not (
                    clause.projects_values
                    or (a.property in CUSTOM_OBSERVATIONS and a.value_state == ValueState.KNOWN)
                )
            ):
                continue
            observations.add(clause.clause_id)
            key = a.subject_id
            function = functions.get(canonical.get(key, key))
            if key not in owners and function not in catalog:
                owners[key] = a, function
                anchors[key] = clause.clause_id
    if not owners:
        return
    # An incomplete component identity already has a blocking row question.
    # If the demand itself names a catalog function, do not ask it twice.
    incomplete = {i.resolution_target for i in issues if i.code == "IDENTITY_INCOMPLETE"}
    pending = defaultdict(list)
    explained = set()
    for clause in order.clauses:
        key = clause.subject_id
        if key not in owners or clause.statement_scope != "CURRENT_ORDER":
            continue
        owner, function = owners[key]
        # Several clauses can share a raw source assertion. Keep the fact
        # already chosen for an unlabelled row separate from its neighbours.
        if key not in anchors and owner.assertion_id in clause.assertion_ids:
            anchors[key] = clause.clause_id
        if clause.requirement_id or clause.kind == "DEMAND":
            if (
                not clause.function_id
                or clause.function_id == function
                or (not function and key in incomplete and clause.function_id in catalog)
            ):
                explained.add(key)
        elif clause.kind == "FACT" and (clause.projects_values or clause.clause_id in observations):
            pending[key].append(clause)
    for key, clauses in pending.items():
        if key in explained:
            continue
        owner, function = owners[key]
        # Anchor the question on the row's original label or ID, including
        # a blank label. Preserve the individual facts as supporting evidence.
        if key not in anchors:
            raise ValueError("The native owner needs its original row and clause")
        target = anchors[key]
        refs = [target, owner.assertion_id, *owner.source_block_ids]
        for clause in clauses:
            refs.extend((clause.source_span.block_id, *clause.assertion_ids))
        code = "CATALOG_UNKNOWN_REQUIREMENT" if function else "UNMAPPED_REQUIREMENT"
        residual.append(ResidualDemand(clause_id=target, code=code, function_id=function))
        issues.append(
            issue(
                code,
                order.order_snapshot_id,
                target,
                refs,
                f"Which reviewed function covers the current observations for {function}?"
                if function
                else "Which reviewed function covers these current observations?",
            )
        )


def _custom_ownership(order, observations, canonical, catalog, issues, conflicts):
    """A function demand alone cannot assign an observed physical component."""
    groups = defaultdict(list)
    for row in observations.values():
        groups[canonical.get(row.subject, row.subject)].append(row)
    declarations = defaultdict(list)
    for clause in order.clauses:
        if (
            clause.statement_scope == "CURRENT_ORDER"
            and clause.disposition == "PARSED"
            and clause.function_id
            and (clause.requirement_id or clause.kind == "DEMAND")
        ):
            key = canonical.get(clause.subject_id, clause.subject_id)
            if key in groups:
                declarations[key].append(clause)
    incomplete = {i.resolution_target for i in issues if i.code == "IDENTITY_INCOMPLETE"}
    assigned = {row.function_id for row in observations.values() if row.function_id}
    for subject, clauses in sorted(declarations.items()):
        rows = groups[subject]
        evidence = {ref for row in rows for ref in row.evidence}
        if not evidence:
            continue  # A function-level statement without a physical identity.
        owners = {owner for row in rows for owner in row.owner_claims}
        names = owners | {clause.function_id for clause in clauses}
        for clause in clauses:
            evidence.update((clause.clause_id, clause.source_span.block_id, *clause.assertion_ids))
        if owners and len(names) > 1:
            # Outside-catalog claims keep their own residuals. Only the
            # catalog roots below need a copy of the conflict evidence.
            for name in names & catalog:
                conflicts[name].update(evidence)
            if len(owners) > 1:
                continue  # The native row already has an identity dispute.
            code = "SOURCE_CONFLICT"
            question = "Resolve the function claims on this component before assigning its facts."
        elif (
            not owners
            and subject not in incomplete
            and (
                not names.isdisjoint(assigned)
                or any(row.entity_id or row.location or row.endpoint or row.signal for row in rows)
            )
        ):
            # Unscoped prose may list several independent functions. A named
            # component cannot use facts assigned to another instance.
            code = "IDENTITY_INCOMPLETE"
            question = "Which function owns the component named with this demand?"
        else:
            continue
        issues.append(issue(code, order.order_snapshot_id, subject, evidence, question))


def build_demands(
    order,
    registry,
    native,
    observations,
    canonical,
    instances,
    facts,
    issues,
    source_issues,
    schedule,
):
    scope = order.order_snapshot_id
    catalog = set(order.context.catalog_function_ids)
    available = {snapshot.snapshot_id for snapshot in order.context.baselines}
    baselines, residual = set(), []
    claims = defaultdict(list)
    conflicts = defaultdict(set)
    if order.context.link_policy == CUSTOM_LINK_POLICY:
        _custom_ownership(order, observations, canonical, catalog, issues, conflicts)
    if order.context.link_policy in V9_OR_LATER:
        for row in observations.values():
            if len(row.owner_claims) > 1:
                for owner in row.owner_claims:
                    conflicts[owner].update(row.evidence)
    functions = {instance.instance_id: instance.function_id for instance in instances}
    for clause in order.clauses:
        subject = canonical.get(clause.subject_id, clause.subject_id)
        function = clause.function_id or functions.get(subject)
        evidence = (clause.clause_id, clause.source_span.block_id, *clause.assertion_ids)
        if clause.baseline_id:
            if clause.baseline_id in available:
                baselines.add(clause.baseline_id)
            else:
                issues.append(
                    issue(
                        "BASELINE_MISSING",
                        scope,
                        clause.baseline_id,
                        evidence,
                        f"Supply the exact pinned baseline revision {clause.baseline_id}.",
                    )
                )
        if clause.disposition == "UNRESOLVED":
            code = "UNPARSED_REQUIREMENT"
        elif clause.requirement_id or clause.kind == "DEMAND":
            # Preserve both sides of a disputed FUNCTION, whether the native
            # owner comes from a reviewed label or a dedicated Function ID.
            # Before v8 the extended layouts marked only the row itself.
            row = observations.get(clause.subject_id)
            if (
                order.context.language_profile == "mica-v1"
                and order.context.link_policy != CUSTOM_LINK_POLICY
                and order.context.link_policy in V5_OR_LATER
                and clause.function_id
                and row
                and (row.profile == "mica-logic-v1" or order.context.link_policy in V8_OR_LATER)
                and row.function_id
            ):
                owners = (
                    row.owner_claims
                    if order.context.link_policy in V9_OR_LATER
                    else {row.function_id}
                )
                if owners != {clause.function_id}:
                    for disputed in owners | {clause.function_id}:
                        conflicts[disputed].update((*row.evidence, *evidence))
            if function in catalog:
                claims[function].append(DemandClaim(subject, evidence, bool(clause.requirement_id)))
                continue
            code = "CATALOG_UNKNOWN_REQUIREMENT" if function else "UNMAPPED_REQUIREMENT"
            question = (
                f"Which reviewed catalog function covers the demand for {function}?"
                if function
                else "Which reviewed catalog function covers this requirement?"
            )
            issues.append(issue(code, scope, clause.clause_id, evidence, question))
        else:
            continue
        residual.append(
            ResidualDemand(
                clause_id=clause.clause_id,
                code=code,
                requirement_id=clause.requirement_id,
                function_id=function,
            )
        )
    _uncatalogued_rows(order, native, canonical, functions, catalog, residual, issues)
    _behavior_conflicts(order, canonical, issues)
    _policy_claims(order, registry, native, observations, canonical, functions, facts, claims)

    # Positive fitment outside the reviewed completeness policy still needs
    # a human mapping. A missing label may have prevented any instance at all.
    mapped = {c.clause_id for group in claims.values() for c in group if c.policy_id}
    positives = {
        a.assertion_id
        for a in native
        if a.statement_scope == "CURRENT_ORDER"
        and a.property == "Fitted"
        and a.value_state == ValueState.KNOWN
        and a.value is True
    }
    residual_ids = {item.clause_id for item in residual}
    for clause in order.clauses:
        if (
            clause.template_id != "native-field-v1"
            or not positives.intersection(clause.assertion_ids)
            or clause.clause_id in mapped
            or clause.clause_id in residual_ids
        ):
            continue
        key = canonical.get(clause.subject_id, clause.subject_id)
        owner = functions.get(key)
        code = (
            "CATALOG_UNKNOWN_REQUIREMENT"
            if owner and owner not in catalog
            else "UNMAPPED_REQUIREMENT"
        )
        residual.append(ResidualDemand(clause_id=clause.clause_id, code=code, function_id=owner))
        issues.append(
            issue(
                code,
                scope,
                clause.clause_id,
                (clause.clause_id, clause.source_span.block_id, *clause.assertion_ids),
                "Confirm the fitted component's identity and reviewed schedule coverage.",
            )
        )
        residual_ids.add(clause.clause_id)
    for function in sorted(set(claims) - catalog):
        for claim in claims[function]:
            if claim.clause_id not in residual_ids:
                code = "CATALOG_UNKNOWN_REQUIREMENT"
                residual.append(
                    ResidualDemand(
                        clause_id=claim.clause_id,
                        code=code,
                        function_id=function,
                    )
                )
                issues.append(
                    issue(
                        code,
                        scope,
                        claim.clause_id,
                        (*claim.evidence, claim.clause_id),
                        f"Which reviewed function covers fitment for {function}?",
                    )
                )
                residual_ids.add(claim.clause_id)

    # Completeness limits exclusion only. Never suppress a known positive claim.
    complete = not any(i.severity == "BLOCKING" for i in source_issues)
    # Identity and behavior issues target subjects directly. Fact issues
    # target fact IDs, so use the owning subject for instance coverage.
    fact_ids = {fact.fact_id for fact in facts}
    uncertain = {
        i.resolution_target
        for i in issues
        if i.code in {"AMBIGUOUS_JOIN", "SOURCE_CONFLICT"}
        and i.resolution_target not in fact_ids
        and i.resolution_target in functions
    }
    for fact in facts:
        if fact.value_state != ValueState.CONFLICT:
            continue
        uncertain.add(fact.subject_id)
        if fact.property in {"Fitted", "Signed by", "Function ID"}:
            conflicts[functions.get(fact.subject_id)].update(fact.assertion_ids)
    connections = defaultdict(set)
    if order.context.language_profile == "mica-v1":
        # The Mica profile has no independent declaration of spare wiring.
        # A signed row covers its device. An explicit ABSENT covers
        # the function, including other instances with active wiring.
        properties = {"Current connection", "binding"}
        if order.context.link_policy:
            properties.update({"connection_mode", *SIGNAL_PROPERTIES})
        if order.context.link_policy in V6_OR_LATER:
            properties.update({"call_interface", *TERMINAL_PROPERTIES})
        for fact in facts:
            owner = functions.get(fact.subject_id)
            if (
                owner
                and (
                    fact.property in properties
                    or (
                        order.context.link_policy in V7_OR_LATER
                        and owner == "F-LAMP"
                        and fact.property == "input"
                    )
                )
                and fact.value_state in {ValueState.KNOWN, ValueState.CONFLICT}
            ):
                connections[owner].update(fact.assertion_ids)
                if any(
                    not c.required
                    and (
                        c.policy_id
                        and c.subject == fact.subject_id
                        or not c.policy_id
                        and order.context.link_policy in V7_OR_LATER
                    )
                    for c in claims[owner]
                ):
                    conflicts[owner].update(fact.assertion_ids)
    by_function = defaultdict(set)
    for instance in instances:
        if instance.function_id:
            by_function[instance.function_id].add(instance.instance_id)
    missing = defaultdict(set)
    if schedule:
        claimed = {owner for owner, entries in claims.items() if entries}
        for subject, state, refs in schedule.barriers(canonical, facts, functions):
            function = functions.get(subject)
            if function not in catalog:
                continue
            if state == "CONFLICT":
                conflicts[function].update(refs)
            elif state == "UNKNOWN":
                missing[function].update(refs)
            elif function not in claimed:
                # An idle instance is not a global exclusion. Preserve the
                # evidence when a rule alone would activate this function.
                claims[function].append(DemandClaim(subject, tuple(sorted(refs)), False))
    assessments, bases = [], []
    for function in sorted(catalog):
        assessment, basis = _assess(
            function,
            claims[function],
            by_function[function],
            uncertain,
            conflicts[function],
            scope,
            complete,
            issues,
            missing[function],
            schedule is not None,
        )
        assessments.append(assessment)
        if basis:
            bases.append(basis)
    from busconfig.domain.reviews import apply_demand_answers

    result = dict(
        root_demands=tuple(assessments),
        residual_demands=tuple(residual),
        demand_evidence=tuple(bases),
        linked_baselines=tuple(sorted(baselines)),
    )
    return apply_demand_answers(order, result, claims, connections)
