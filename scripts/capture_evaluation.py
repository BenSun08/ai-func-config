"""Record one model-free run in a staged application process with no evaluator."""

import importlib.util
import sys
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

import busconfig
from busconfig.domain import behavior_evidence, order_sources
from busconfig.domain.contracts import SearchBudget
from busconfig.domain.decisions import decision_from_plan
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.xlsx_parser import PACKAGE_VERSION, PARSER_VERSION
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.native import inspect_order_sources, load_native_order
from busconfig.orders.templates import REGISTRY_VERSION
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import DiscoveryTrace
from busconfig.retrieval.evidence import OrderIndex, prepare_assessments
from busconfig.selection.planner import plan_selection
from busconfig.validation import behavior, candidate, composition, source_behavior
from busconfig.validation.order import report_version, validate_order

LIMIT = 500
BUDGET = SearchBudget(max_nodes=10000, timeout_seconds=30)


def _location(index, clause):
    block = index.blocks[clause.source_span.block_id]
    role = index.documents[block.document_id].role
    return f"{role}/{block.locator.sheet}/{block.locator.cells[0]}"


def _source_rows(order, preparation):
    index = OrderIndex(order)
    subjects = {}
    cells = defaultdict(list)
    sources = defaultdict(set)
    for c in order.clauses:
        key = _location(index, c)
        cells[key].append(c)
        if key.split("/")[-1].startswith("A"):
            subjects[index.row_ids[c.clause_id]] = key
        for ref in c.assertion_ids:
            sources[ref].add(key)
    evidence = {}
    origin = {}
    coverage = {}
    for key, clauses in cells.items():
        clauses.sort(key=lambda c: c.source_span.text_span.start)
        block = index.blocks[clauses[0].source_span.block_id]
        base = block.raw_text
        end = 0
        for c in clauses:
            span = c.source_span.text_span
            if (
                c.source_span.block_id != block.block_id
                or base[span.start : span.end] != c.raw_text
                or base[end : span.start].strip()
                or span.start < end
                or c.statement_scope != clauses[0].statement_scope
            ):
                raise ValueError(f"Incomplete clause ledger at {key}")
            end = span.end
        if base[end:].strip():
            raise ValueError(f"Lost trailing evidence at {key}")
        evidence[key] = clauses[0].statement_scope
        origin[key] = canonical_hash([index.lineage(c) for c in clauses])
        coverage[key] = dict(
            id=block.block_id,
            text=canonical_hash(base),
            length=len(base),
            spans=len(clauses),
            clause_ids=canonical_hash([c.clause_id for c in clauses]),
            clause_hash=canonical_hash(clauses),
            last=canonical_hash(clauses[-1].raw_text),
        )
    joins = sorted(
        [subjects[link.source_entity_id], subjects[link.target_entity_id]]
        for link in order.links
        if link.disposition == "ACCEPTED"
    )
    facts = sorted({key for f in order.facts for ref in f.assertion_ids for key in sources[ref]})

    # An allocated obligation can associate a pin row with a participant even
    # when the input labels do not denote the same physical component.
    assigned = defaultdict(set)
    for owner, packet in preparation.packets.items():
        for e in packet.context.excerpts:
            c = e.clause
            if c.statement_scope == "CURRENT_ORDER" and c.source_span.block_id in index.blocks:
                address = _location(index, c)
                if address.split("/")[-1].startswith("A"):
                    assigned[owner].add(address)
    assemblies = set()
    for allocation in preparation.allocations:
        owner = allocation.function_id
        for ref in allocation.source_assertion_ids:
            for cell in sources[ref]:
                if cell.startswith("pins/") and evidence[cell] == "CURRENT_ORDER":
                    left = "pins/pins/A" + cell.split("/")[-1][1:]
                    assemblies.update(
                        (left, right)
                        for right in assigned[owner]
                        if right.startswith("logic/") and left in evidence
                    )
    residuals = sorted(
        _location(index, index.clauses[d.clause_id]) + "@" + d.clause_id
        for d in order.residual_demands
    )
    return dict(
        evidence=evidence,
        coverage=coverage,
        query_rows=sorted(
            {
                index.row_ids[c.clause_id]
                for c in order.clauses
                if (
                    c.statement_scope == "CURRENT_ORDER"
                    and c.raw_text.strip()
                    and c.disposition != "IRRELEVANT"
                )
                or (
                    c.statement_scope is None
                    and any(d.clause_id == c.clause_id for d in order.residual_demands)
                )
            }
        ),
        joins=joins,
        lineages=origin,
        fact_inputs=facts,
        assemblies=sorted(assemblies),
        residuals=residuals,
    )


def _issue_records(report, preparation):
    # Keep the actual target. A fact conflict can be attributed to a function
    # only when the same fact occurs in that participant's evidence context.
    facts = defaultdict(set)
    for owner, packet in preparation.packets.items():
        for fact in packet.context.facts:
            facts[fact.fact_id].add(owner)
    records = []
    for issue in report.issues:
        for identifier in sorted(facts.get(issue.resolution_target, {issue.resolution_target})):
            records.append(dict(code=issue.code, target=identifier, severity=issue.severity))
    return records


def _obligations(order, preparation):
    return dict(
        requirements=canonical_hash(order.requirements),
        root=canonical_hash(order.root_demands),
        residual=canonical_hash(order.residual_demands),
        clauses=canonical_hash(order.clauses),
        allocations=canonical_hash(preparation.allocations),
        guards=canonical_hash(preparation.guards),
    )


def _decisions(plan, report, preparation, trace):
    checks = {}
    for group in preparation.assessments.values():
        for assessment in group:
            ref = assessment.config_revision_id
            if ref in checks:
                raise ValueError("Unexpected repeated candidate across contexts")
            checks[ref] = dict(
                context=assessment.context_hash,
                eligible=assessment.eligible,
                issues=sorted({i.code for i in assessment.issues}),
                checks=[
                    dict(
                        id=c.check_id,
                        method=c.effective_method,
                        role=c.decision_role,
                        result=c.outcome,
                        applicable=c.applicable,
                        proven_failure=c.proven_failure,
                        field=c.operands.target if c.operands else c.reason,
                        proof=canonical_hash(c),
                    )
                    for c in assessment.checks
                ],
            )
    return dict(
        decisions=sorted(plan.selections.items()),
        assessments={a.function_id: [a.demand_state, a.resolution] for a in plan.assessments},
        issues=_issue_records(report, preparation),
        required_checks=[
            dict(
                config_revision_id=c.config_revision_id,
                method=c.effective_method,
                outcome=c.outcome,
                applicable=c.applicable,
                evidence_ids=list(c.evidence_ids),
            )
            for c in report.checks
            if c.decision_role == "REQUIRED_CONDITION"
        ],
        dependencies=sorted(
            [e.source_function_id, e.target_function_id, e.rule_revision_id]
            for e in plan.dependency_edges
            if e.origin == "RULE"
        ),
        connections=sorted(
            [e.source_function_id, e.target_function_id, e.rule_revision_id]
            for e in plan.dependency_edges
            if e.origin == "COMPOSITION"
        ),
        checked=sorted(checks),
        raw=trace.raw_revision_ids,
        expanded=(
            trace.expanded_revision_ids
            if preparation.candidate_pool is None
            else preparation.candidate_pool
        ),
        complete=plan.search.complete,
        approval_eligible=report.approval_eligible,
        checks=checks,
    )


def _normalization(folder, knowledge, order):
    docs = [*order.source_documents, *(s.document for s in order.context.selection_sources)]
    local = [d.model_copy(update={"original_path": str(folder / d.original_path)}) for d in docs]
    same, receipts = inspect_order_sources(local, knowledge)
    if order != same:
        raise ValueError("Native control did not reproduce")
    arms = {}
    for name, language in (("with", order.context.language_profile), ("without", None)):
        context = order.context.model_copy(update={"language_profile": language})
        start = perf_counter_ns()
        result = interpret_order(list(receipts), context)
        elapsed = perf_counter_ns() - start
        arms[name] = dict(
            native=canonical_hash(receipts),
            language=language,
            control=canonical_hash(context.model_dump(mode="json", exclude={"language_profile"})),
            clauses=len(result.clauses),
            unparsed=sum(c.disposition == "UNRESOLVED" for c in result.clauses),
            requirements=len(result.requirements),
            assertions=len(result.assertions),
            issues=sorted({i.code for i in result.issues}),
            interpretation=canonical_hash(result),
            contents=result,
            elapsed_ns=elapsed,
        )
    return arms, receipts


def _marginal(order, knowledge, plan, report):
    def record(candidate_plan, validation):
        return dict(
            plan_hash=canonical_hash(candidate_plan),
            planner_only=(
                candidate_plan.search.complete
                and candidate_plan.preference_optimal
                and candidate_plan.best_plan_count == 1
                and not any(i.severity == "BLOCKING" for i in candidate_plan.issues)
            ),
            validated=validation.approval_eligible,
            planner_codes=sorted({i.code for i in candidate_plan.issues}),
            codes=sorted({i.code for i in validation.issues}),
            check_count=len(validation.checks),
        )

    result = record(plan, report)
    if plan.coverage_claims:
        damaged = plan.model_copy(update={"coverage_claims": ()})
        recalculated = validate_order(order, damaged, knowledge)
        result["coverage_removed"] = record(damaged, recalculated)
        result["removed_report"] = recalculated
    return result


def _optional_comparison(packet):
    # Match the bounded single-comparison worker setting. The ModelClient
    # records attempted, rejected and sent requests separately.
    from busconfig.models.client import ModelClient, ModelFailure
    from busconfig.models.compare import compare_with_model
    from busconfig.models.endpoint import SERVED
    from busconfig.settings import Settings
    from busconfig.workflow.advice import bounded, pin

    settings = bounded(
        Settings(model_mode="http", model_name=SERVED, model_base_url="http://127.0.0.1:18193/v1")
    )
    client = ModelClient(settings)
    status = "NO_COMPARISON"
    comparison = None
    start = perf_counter_ns()
    if packet:
        try:
            comparison = compare_with_model(packet, client)
            status = "VALID_PROPOSAL"
        except ModelFailure as exc:
            status = exc.code
    return dict(
        profile=pin(settings),
        status=status,
        proposal=canonical_hash(comparison) if comparison else None,
        suggestion=[comparison.candidate_config_revision_id, comparison.recommendation]
        if comparison
        else None,
        elapsed_ns=perf_counter_ns() - start,
        usage=client.report(),
    )


def run(name, policy, limit, action):
    start = perf_counter_ns()
    assets = Path("inputs")
    folder = assets / "orders" / name
    library = assets / "knowledge"
    if (
        importlib.util.find_spec("evals") is not None
        or Path(busconfig.__file__).resolve().parent != Path.cwd() / "busconfig"
        or list((assets / "orders").iterdir()) != [folder]
    ):
        raise ValueError("Expected an isolated runtime and one order")
    inputs = KnowledgeInputs.model_validate_json((library / "knowledge-inputs.json").read_bytes())
    knowledge = compile_knowledge(inputs, directory=library).validated_snapshot()
    order = load_native_order(folder, knowledge)
    before = perf_counter_ns()
    if policy == "fixed":
        trace = DiscoveryTrace.model_validate_json(Path("row.json").read_bytes())
        if trace.policy != "row" or trace.row_limit != limit:
            raise ValueError("Wrong replay trace")
        prep = prepare_assessments(order, knowledge, LIMIT, discovery=trace, freeze_row_pool=True)
        plan = plan_selection(order, prep, knowledge, BUDGET)
        report = validate_order(order, plan, knowledge)
    else:
        draft = run_pipeline(
            order, knowledge, policy=policy, row_limit=limit, preparation_limit=LIMIT, budget=BUDGET
        )
        trace, prep, plan, report = draft.discovery, draft.preparation, draft.plan, draft.validation
        draft.check_binding()
    done = perf_counter_ns()
    observed = _decisions(plan, report, prep, trace)
    observed.update(case_id=name, **_source_rows(order, prep))
    missing = (
        sorted(
            {r for p in prep.packets.values() for r in p.candidates.search.searched_revision_ids}
            - set(prep.candidate_pool)
        )
        if policy == "fixed"
        else []
    )
    checks = [c for group in prep.assessments.values() for a in group for c in a.checks]
    result = dict(
        isolation=dict(orders=[name], reference_visible=False),
        source=dict(
            order=order,
            knowledge=knowledge,
            preparation=prep,
            plan=plan,
            report=report,
            decision=decision_from_plan(order, plan, knowledge),
        ),
        policy=policy,
        limit=limit,
        preparation_limit=LIMIT,
        budget=BUDGET,
        order_hash=canonical_hash(order),
        knowledge_id=knowledge.snapshot_id,
        knowledge_hash=canonical_hash(knowledge),
        trace_hash=canonical_hash(trace),
        row_hit_hash=canonical_hash(trace.queries),
        obligations=_obligations(order, prep),
        preparation_hash=prep.preparation_hash,
        plan_hash=canonical_hash(plan),
        decision_hash=report.payload_hash,
        report_hash=report.report_hash,
        order_snapshot_id=order.order_snapshot_id,
        trace=trace,
        files={f.name: sha256(f.read_bytes()).hexdigest() for f in folder.iterdir()},
        pool=prep.candidate_pool,
        missing=missing,
        knowledge_files={f.name: sha256(f.read_bytes()).hexdigest() for f in library.iterdir()},
        families={
            k: sorted(p.candidates.search.searched_revision_ids) for k, p in prep.packets.items()
        },
        preparation_complete=prep.completeness.complete,
        search_complete=plan.search.complete,
        observed=observed,
        targets={i.issue_id: [i.code, i.resolution_target] for i in report.issues},
        components=dict(
            parser=PARSER_VERSION,
            package=PACKAGE_VERSION,
            link_policy=order_sources.LINK_POLICY,
            source_actions=source_behavior.VERSION,
            domain_evidence=behavior_evidence.VERSION,
            language=REGISTRY_VERSION,
            index=trace.index_version,
            scoring=trace.scoring_version,
            planner="bounded-selection-v1",
            candidate=candidate.VERSION,
            behavior=behavior.VERSION,
            composition=composition.VERSION,
            validator=report_version(),
            catalog_date=str(order.context.rule_as_of),
        ),
        usage=dict(
            input_ns=before - start,
            elapsed_ns=done - before,
            row_queries=0 if policy == "fixed" else len(trace.queries),
            replayed_queries=len(trace.queries) if policy == "fixed" else 0,
            zero_hits=sum(not q.hits for q in trace.queries),
            truncated_queries=sum(not q.search.complete for q in trace.queries),
            unique_hits=len(trace.raw_revision_ids),
            unique_expanded=len(observed["expanded"]),
            unique_retrieved=len(
                set(trace.raw_revision_ids) | set(observed["checked"]) | set(observed["expanded"])
            ),
            candidate_checks=len(checks),
            unique_definitions=len(observed["checked"]),
            nodes=plan.search.nodes_visited,
            search_exhausted=plan.search.budget_exhausted,
            incomplete_comparisons=sum(
                c.outcome == "UNKNOWN" and c.decision_role == "REQUIRED_CONDITION" for c in checks
            ),
            model_calls=0,
            total_input_tokens=0,
            total_output_tokens=0,
            peak_input_tokens=0,
            splits=0,
            service_cost=0,
            review_seconds=None,
            human_corrections=None,
        ),
    )
    packet = next(
        (p for _, p in sorted(prep.packets.items()) if p.assessments and p.context.requirements),
        None,
    )
    result["advisory_packet"] = canonical_hash(packet) if packet else None
    if policy == "function" and action == "advice":
        result["advice"] = _optional_comparison(packet)
        draft.check_binding()
    if policy == "function" and action == "audit":
        normalization, receipts = _normalization(folder, knowledge, order)
        result.update(
            normalization=normalization,
            native_receipts=receipts,
            order_check=_marginal(order, knowledge, plan, report),
        )
    return result


if __name__ == "__main__":
    case, arm, k, action = sys.argv[1:]
    sys.stdout.buffer.write(canonical_json(run(case, arm, int(k), action)))
