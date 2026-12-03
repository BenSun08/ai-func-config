"""Build the order-side source ledger before examining the catalog or entity aliases."""

import re

from busconfig.domain.contracts import (
    Issue,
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
from busconfig.domain.serialization import canonical_hash
from busconfig.orders.templates import FUNCTION, REGISTRY_VERSION, parse_clause

# Recognized fixed columns. Other mapped text still needs a controlled clause.
NATIVE_FIELDS = frozenset(
    {
        "Item",
        "Device",
        "Component",
        "Component ID",
        "Location",
        "Function ID",
        "Current connection",
        "Signal ID",
        "Network ID",
        "Frame ID",
        "Frame format",
        "Mechanism",
        "Preferred lens",
        "Switch model",
        "Reset on CLEAR",
        "Fitted",
        "Socket",
        "Signed by",
    }
)
LABEL_FIELDS = ("Item", "Device", "Component")


def order_id(prefix, *parts):
    return f"{prefix}-{canonical_hash(parts).removeprefix('sha256:')}"


def issue(code, scope, target, evidence, message):
    return Issue(
        issue_id=order_id(code, scope, target, sorted(set(evidence))),
        code=code,
        scope=scope,
        resolution_target=target,
        evidence_ids=tuple(set(evidence)),
        message=message,
    )


def _clause_text(block, native):
    # Data columns and unsupported blocks keep their full native span.
    if (
        native is None
        or native.property in NATIVE_FIELDS
        or native.statement_scope != "CURRENT_ORDER"
        or block.effective_status != "CURRENT"
    ):
        return ((0, len(block.raw_text), block.raw_text),)
    spans = []
    offset = 0
    for line in block.raw_text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped:
            start = offset + len(line) - len(line.lstrip())
            spans.append((start, start + len(stripped), stripped))
        offset += len(line)
    return spans or [(0, len(block.raw_text), block.raw_text)]


def _ledger(result, context, signals):
    primary = {a.source_block_ids[0]: a for a in result.assertions}
    clauses, derived, requirements, issues = [], [], [], []
    for block in result.source_blocks:
        native = primary.get(block.block_id)
        scope = native.statement_scope if native else block.formatting.get("statement_scope")
        subject = native.subject_id if native else None
        for start, end, raw in _clause_text(block, native):
            span = SourceSpan(block_id=block.block_id, text_span=TextSpan(start=start, end=end))
            clause_id = order_id("CLAUSE", context.order_snapshot_id, REGISTRY_VERSION, span)
            disposition, kind, basis = "UNRESOLVED", "CONTEXT", "No supported source clause"
            refs = (native.assertion_id,) if native else ()
            function_id = requirement_id = baseline_id = template_id = None
            match = None
            if block.effective_status in {"DELETED", "SUPERSEDED"}:
                disposition, basis = "IRRELEVANT", f"Effective status is {block.effective_status}"
            elif block.effective_status == "UNRESOLVED":
                basis = "Native content is unresolved"
            elif not raw.strip() or native and native.value_state is ValueState.MISSING:
                disposition, basis = "IRRELEVANT", "Blank value supplies no clause"
            elif scope in {"HISTORICAL_REFERENCE", "PLANNED_USE"}:
                disposition, basis = "IRRELEVANT", f"{scope} supplies no current-order clause"
            elif native and native.property in NATIVE_FIELDS:
                disposition, kind, basis = "PARSED", "FACT", "Scoped native field"
                template_id = "native-field-v1"
            elif native and type(native.value) is str:
                match = parse_clause(raw, signals)
            if match:
                disposition, kind, basis = "PARSED", match.kind, "Registered controlled clause"
                template_id = match.template_id
                if kind == "REFERENCE":
                    baseline_id = match.key
                elif kind == "FACT":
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
                elif kind == "BEHAVIOR" or match.value is True:
                    requirement_id = order_id("REQ", clause_id)
                    behavior = match.behavior
                    requirements.append(
                        Requirement(
                            requirement_id=requirement_id,
                            order_snapshot_id=context.order_snapshot_id,
                            scope=subject,
                            condition=behavior.condition.model_dump_json()
                            if behavior
                            else "always",
                            action=f"Set {behavior.output}" if behavior else f"Require {match.key}",
                            timing=(
                                f"{behavior.delay_ms} ms"
                                if behavior and behavior.delay_ms is not None
                                else None
                            ),
                            source_assertion_ids=refs,
                            extraction_status="CONFIRMED",
                            behavior=behavior,
                        )
                    )
                if kind == "DEMAND":
                    function_id = match.key
            if disposition == "UNRESOLVED":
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
    for result in results:
        ledger, derived, extracted, blockers = _ledger(result, context, signals)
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


def is_function_id(value):
    return type(value) is str and re.fullmatch(FUNCTION, value) is not None
