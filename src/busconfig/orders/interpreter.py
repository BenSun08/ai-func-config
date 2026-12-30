"""Build the order-side source ledger before examining the catalog or entity aliases."""

from busconfig.domain.contracts import (
    OrderContext,
    OrderInterpretation,
    ParseResult,
    Requirement,
    SourceAssertion,
    SourceClause,
    SourceSpan,
    TextSpan,
    ValueState,
)
from busconfig.domain.invariants import validate_source_ids
from busconfig.domain.order_sources import (
    NATIVE_FIELDS,
    SCHEDULE_PARSER,
    clause_text,
    issue,
    order_id,
    schedule_literal,
    schedule_reference,
)
from busconfig.orders import mica_v2
from busconfig.orders.mica import COLUMNS, parse_mica, projections
from busconfig.orders.templates import REGISTRY_VERSION, parse_clause


def schedule_id(documents, reading):
    """Pin the reading and day before a catalog, experience or review can be attached."""
    by_role = {doc.role: doc for doc in documents}
    roles = ("vehicle", "pins", "switches", "logic")
    if (
        len(documents) != len(roles)
        or set(by_role) != set(roles)
        or any(d.parser_version != SCHEDULE_PARSER for d in documents)
    ):
        raise ValueError("Expected all four calibrated schedule roles")
    pins = [by_role[role] for role in roles]
    if reading is None:
        return order_id("ORDER", REGISTRY_VERSION, pins)  # pre-D16 bindings
    return order_id("ORDER", REGISTRY_VERSION, pins, reading)


def valid_schedule(order):
    reading = order.context.schedule if order.context else None
    if not reading and not any(d.parser_version == SCHEDULE_PARSER for d in order.source_documents):
        return True
    try:
        return schedule_id(order.source_documents, reading) == order.order_snapshot_id
    except ValueError:
        return False


def native_requirement(snapshot, clause_id, subject, refs, match):
    """Shared projection for extraction and source replay at a trust boundary."""
    behavior = match.behavior
    action = f"Require {match.key}"
    if behavior:
        action = f"Set {behavior.output}"
    elif match.composition:
        action = f"Compose {match.composition.pattern}"
    elif match.fields:
        action = "Apply " + ", ".join(k for k, _ in match.fields)
    return Requirement(
        requirement_id=order_id("REQ", clause_id),
        order_snapshot_id=snapshot,
        scope=subject,
        condition=behavior.condition.model_dump_json() if behavior else "always",
        action=action,
        composition=match.composition,
        property_keys=tuple(k for k, _ in match.fields),
        timing=f"{behavior.delay_ms} ms" if behavior and behavior.delay_ms is not None else None,
        source_assertion_ids=refs,
        extraction_status="CONFIRMED",
        behavior=behavior,
    )


def _ledger(result, context, signals, *, primary=None, extended=False):
    if primary is None:
        primary = {a.source_block_ids[0]: a for a in result.assertions}
    documents = (
        result.source_documents if hasattr(result, "source_documents") else (result.document,)
    )
    profiles = {d.document_id: d.layout_profile for d in documents}
    clauses, derived, requirements, issues = [], [], [], []
    for block in result.source_blocks:
        native = primary.get(block.block_id)
        profile = profiles[block.document_id] if context.language_profile == "mica-v1" else None
        scope = native.statement_scope if native else block.formatting.get("statement_scope")
        subject = native.subject_id if native else None
        prior_unresolved = False
        prior_condition_indent = None
        previous_end = 0
        for start, end, raw in clause_text(block, native):
            gap = block.raw_text[previous_end:start]
            # clause_text strips all Unicode whitespace. Measure the complete
            # prefix of this line, including tabs, without moving the source span.
            indent = len((gap + "x").splitlines()[-1].expandtabs()) - 1 if gap else 0
            previous_end = end
            span = SourceSpan(block_id=block.block_id, text_span=TextSpan(start=start, end=end))
            clause_id = order_id("CLAUSE", context.order_snapshot_id, REGISTRY_VERSION, span)
            disposition, kind, basis = "UNRESOLVED", "CONTEXT", "No supported source clause"
            refs = (native.assertion_id,) if native else ()
            function_id = requirement_id = baseline_id = template_id = None
            match = None
            if block.effective_status in {"DELETED", "SUPERSEDED"}:
                disposition, basis = "IRRELEVANT", f"Effective status is {block.effective_status}"
            elif schedule_reference(block):
                # The reviewed scope is literal even when its data cell is not.
                disposition, basis = "IRRELEVANT", f"{scope} supplies no current-order clause"
            elif block.effective_status == "UNRESOLVED":
                basis = "Native content is unresolved"
            elif (
                profile == "mica-switches-v2"
                and native
                and native.property == "Rocker switch ID"
                and scope == "CURRENT_ORDER"
                and (native.value_state == ValueState.MISSING or not raw.strip())
            ):
                match = parse_mica(profile, native.property, raw, block.formatting.get("data_type"))
            elif (
                native
                and block.formatting.get("schedule") == SCHEDULE_PARSER
                and native.value_state != ValueState.KNOWN
                and raw.strip() not in {"", "/"}
            ):
                if native.value_state == ValueState.NOT_APPLICABLE:
                    disposition, basis = "IRRELEVANT", "Schedule marks this field not applicable"
                elif native.property == "要求" and scope == "CURRENT_ORDER":
                    basis = "Current requirement explicitly unknown"
                else:
                    disposition, basis = "IRRELEVANT", "Schedule marks this field unknown"
            elif not raw.strip() or native and native.value_state is ValueState.MISSING:
                disposition, basis = "IRRELEVANT", "Blank value supplies no clause"
            elif scope in {"HISTORICAL_REFERENCE", "PLANNED_USE"}:
                disposition, basis = "IRRELEVANT", f"{scope} supplies no current-order clause"
            elif (
                profile in COLUMNS
                and native
                and native.property in mica_v2.DESCRIPTIONS
                and (
                    prior_unresolved
                    or (prior_condition_indent is not None and indent > prior_condition_indent)
                )
            ):
                basis = "An earlier clause may supply a condition for this action"
            elif (
                native
                and scope == "CURRENT_ORDER"
                and native.property in COLUMNS.get(profile, ())
                and native.value_state != ValueState.NOT_APPLICABLE
            ):
                if native.value_state == ValueState.KNOWN and (
                    profile not in mica_v2.HEADERS
                    or native.property in mica_v2.DESCRIPTIONS
                    or raw == block.raw_text
                ):
                    match = parse_mica(
                        profile, native.property, raw, block.formatting.get("data_type")
                    )
                    if (
                        not match
                        and native.property in mica_v2.DESCRIPTIONS
                        and type(native.value) is str
                    ):
                        match = parse_clause(raw, signals)
            elif native and (native.property in NATIVE_FIELDS or schedule_literal(block)):
                disposition, kind, basis = "PARSED", "FACT", "Scoped native field"
                template_id = "native-field-v1"
            elif native and type(native.value) is str:
                match = parse_clause(raw, signals)
            if context.language_profile == "mica-v1" and not mica_v2.valid_claim(
                match, extended=extended
            ):
                match = None
            if match:
                disposition, kind, basis = "PARSED", match.kind, "Registered controlled clause"
                template_id = match.template_id
                if match.fields:
                    projected = projections(match, clause_id, subject, block.block_id, raw)
                    derived.extend(projected)
                    refs = tuple(a.assertion_id for a in projected)
                if kind == "REFERENCE":
                    baseline_id = match.key
                elif kind == "FACT" and not match.fields:
                    assertion = SourceAssertion(
                        assertion_id=order_id("ASSERT", clause_id),
                        subject_id=subject,
                        property=match.key,
                        source_block_ids=(block.block_id,),
                        statement_scope=scope,
                        value_state=ValueState.KNOWN,
                        value=match.value,
                        raw_text=raw,
                        origin="NATIVE_DOCUMENT",
                    )
                    derived.append(assertion)
                    refs = (assertion.assertion_id,)
                elif kind == "BEHAVIOR" or kind == "DEMAND" and match.value is True:
                    requirement_id = order_id("REQ", clause_id)
                    requirements.append(
                        native_requirement(
                            context.order_snapshot_id, clause_id, subject, refs, match
                        )
                    )
                if kind == "DEMAND":
                    function_id = match.key
                prior_condition_indent = indent if kind == "BEHAVIOR" else None
            if disposition == "UNRESOLVED":
                prior_unresolved = True
                issues.append(
                    issue(
                        "UNPARSED_REQUIREMENT",
                        context.order_snapshot_id,
                        clause_id,
                        (clause_id, block.block_id),
                        f"Confirm the intended requirement or purpose of this clause: {raw}",
                    )
                )
            clauses.append(
                SourceClause(
                    clause_id=clause_id,
                    source_span=span,
                    raw_text=raw,
                    statement_scope=scope,
                    disposition=disposition,
                    kind=kind,
                    basis=basis,
                    template_id=template_id,
                    subject_id=subject,
                    assertion_ids=refs,
                    requirement_id=requirement_id,
                    function_id=function_id,
                    baseline_id=baseline_id,
                )
            )
    if context.language_profile == "mica-v1" and any(
        p in mica_v2.HEADERS for p in profiles.values()
    ):
        issues.extend(
            mica_v2.row_issues(
                context.order_snapshot_id, profiles, result.source_blocks, primary, clauses, derived
            )
        )
        issues = mica_v2.effective_source_issues(context, (*primary.values(), *derived), issues)
    return clauses, derived, requirements, issues


def interpret_order(parsed: list[ParseResult], context: OrderContext) -> OrderInterpretation:
    """Interpret only native order sources and the registered signal vocabulary."""
    results = sorted(parsed, key=lambda item: item.document.document_id)
    documents = [result.document for result in results]
    blocks = [block for result in results for block in result.source_blocks]
    assertions = [a for result in results for a in result.assertions]
    validate_source_ids(documents, blocks, assertions)
    clauses, requirements, issues = [], [], []
    signals = frozenset(context.signal_ids)
    if not results:
        issues.append(
            issue(
                "PARSE_INCOMPLETE",
                context.order_snapshot_id,
                "order-sources",
                (),
                "Supply the native documents for this order revision.",
            )
        )
    extended = context.language_profile == "mica-v1" and any(
        d.layout_profile in mica_v2.HEADERS for d in documents
    )
    for result in results:
        ledger, derived, extracted, blockers = _ledger(result, context, signals, extended=extended)
        clauses.extend(ledger)
        assertions.extend(derived)
        requirements.extend(extracted)
        issues.extend((*result.issues, *blockers))
        if not result.completeness.complete and not any(
            i.severity == "BLOCKING" for i in result.issues
        ):
            target = result.document.document_id
            issues.append(
                issue(
                    "PARSE_INCOMPLETE",
                    context.order_snapshot_id,
                    target,
                    (),
                    f"Resolve incomplete native parsing of {target}.",
                )
            )
    return OrderInterpretation(
        order_snapshot_id=context.order_snapshot_id,
        context=context,
        source_documents=tuple(documents),
        source_blocks=tuple(blocks),
        assertions=tuple(assertions),
        clauses=tuple(clauses),
        requirements=tuple(requirements),
        facts=(),
        instances=(),
        unresolved_items=tuple(i.issue_id for i in issues if i.severity == "BLOCKING"),
        issues=tuple(issues),
    )
