"""Independent clause and requirement witnesses for the four frozen Mica v1 layouts."""

import re

from evals.runners.records import _identifier, equal

_LABELS_AND_FIT = {"Item", "Device", "Component", "Fitted", "Signed by"}
_TOKEN = r"[A-Za-z_][A-Za-z0-9_-]*"
CALL_INTERFACE = "BUTTON, NACRE/local-event-6, ACK and CALL-LIGHT"


def _ordinary(text):
    """The frozen order has no signal registry. SET is checked as a typed projection."""
    for form in (
        r"FUNCTION (F-[A-Z0-9][A-Z0-9_-]*) (REQUIRED|ABSENT)",
        r"功能 (F-[A-Z0-9][A-Z0-9_-]*) (必需|缺席)",
    ):
        if demand := re.fullmatch(form, text):
            owner, state = demand.groups()
            request = dict(action=f"Require {owner}") if state in {"REQUIRED", "必需"} else None
            return dict(template_id="function-demand-v1", kind="DEMAND", function_id=owner), request
    if ref := re.fullmatch(r"(?:BASELINE|基线) ([A-Za-z0-9][A-Za-z0-9_.-]*)", text):
        return dict(template_id="baseline-v1", kind="REFERENCE", baseline_id=ref[1]), None
    if joint := re.fullmatch(
        rf"COMPOSE ({_TOKEN}) CLAUSES ({_TOKEN}(?:,{_TOKEN})*) "
        rf"DOMAIN ({_TOKEN}) INTERFACE ({_TOKEN})",
        text,
    ):
        clauses = joint[2].split(",")
        if len(clauses) == len(set(clauses)):
            return dict(template_id="compose-v1", kind="BEHAVIOR"), dict(
                action="Compose " + joint[1],
                composition=dict(
                    pattern=joint[1],
                    clauses=sorted(clauses),
                    operating_domain=joint[3],
                    interface_assumptions=joint[4],
                ),
            )
    return {}, None


def _meaning(origin, text, projected, enabled):
    # The caller accepts only current, visible source blocks. A current block
    # may still contain a historical value or a planned observation.
    scope, field = origin["statement_scope"], origin["property"]
    if origin["value_state"] == "MISSING" or not text.strip():
        return dict(disposition="IRRELEVANT", basis="Blank value supplies no clause"), None
    if scope != "CURRENT_ORDER":
        return dict(
            disposition="IRRELEVANT", basis=f"{scope} supplies no current-order clause"
        ), None
    if projected is not None:
        template, kind, fields = projected
        request = None
        if kind == "BEHAVIOR":
            request = dict(action="Apply " + ", ".join(fields), property_keys=sorted(fields))
            if template == "mica.relay.1":
                request.update(
                    action="Compose COUNT_AND_LIGHT",
                    composition=dict(
                        pattern="COUNT_AND_LIGHT",
                        clauses=["activate", "clear", "count", "emit"],
                        operating_domain="Powered, initially idle. BUTTON and ACK rising edges "
                        "occur at least 30 ms apart.",
                        interface_assumptions=CALL_INTERFACE,
                        interface_property="call_interface",
                    ),
                )
        return dict(template_id=template, kind=kind), request
    prose = field in {"Control description", "Loom note"}
    if field in _LABELS_AND_FIT or (not enabled and not prose):
        return dict(template_id="native-field-v1", kind="FACT", basis="Scoped native field"), None
    if prose and type(origin["value"]) is str and len(text) <= 4096:
        if enabled and field == "Loom note":
            if text == "Reed collar":
                return dict(template_id="mica.collar.1"), None
        else:
            return _ordinary(text)
    return {}, None


def verify_clause(snapshot, clause, origin, refs, projected, *, enabled, blocked_basis):
    """Check every ledger field and derive the only request the cited line can supply."""
    text = clause["raw_text"]
    span = clause["source_span"]["text_span"]
    source = dict(
        block_id=origin["source_block_ids"][0],
        text_span=dict(start=span["start"], end=span["end"]),
    )
    cid = _identifier("CLAUSE", snapshot, "order-language-v1", source)
    if blocked_basis is not None:
        meaning, request = dict(basis=blocked_basis), None
    else:
        meaning, request = _meaning(origin, text, projected, enabled)
    expected = dict(
        clause_id=cid,
        source_span=source,
        raw_text=text,
        assertion_ids=refs,
        subject_id=origin["subject_id"],
        statement_scope=origin["statement_scope"],
        kind="CONTEXT",
        template_id=None,
        function_id=None,
        baseline_id=None,
        disposition="UNRESOLVED",
        basis="No supported source clause",
        requirement_id=None,
    )
    if meaning.get("template_id"):
        expected.update(disposition="PARSED", basis="Registered controlled clause")
    expected.update(meaning)
    if request is not None:
        expected["requirement_id"] = _identifier("REQ", cid)
        request.update(
            requirement_id=expected["requirement_id"],
            order_snapshot_id=snapshot,
            scope=origin["subject_id"],
            source_assertion_ids=refs,
            extraction_status="CONFIRMED",
            condition="always",
            timing=None,
        )
    equal(clause, expected, "Different native clause")
    return request
