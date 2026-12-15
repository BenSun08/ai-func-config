"""Shared source segmentation and evidence identifiers for extraction and replay."""

import re

from busconfig.domain.contracts import Issue
from busconfig.domain.serialization import canonical_hash

FUNCTION = r"F-[A-Z0-9][A-Z0-9_-]*"
NATIVE_ID = r"[A-Za-z0-9_-]+"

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
LINK_POLICY = "order-link-v3"
SIGNAL_PROPERTIES = frozenset({"network", "frame_format", "signal", "decoding", "communication_id"})


def placeholder(value):
    """Reserve an explicit unknown marker in a Mica property, preserving the native text."""
    return type(value) is str and value.strip().upper() in {"UNKNOWN", "未知"}


def _placeholder_claim(order):
    # Detect old projections and the corresponding unparsed replacement
    # from the same retained evidence, even before the first draft exists.
    if order.context.review and any(placeholder(r.value) for r in order.context.review.facts):
        return True
    return any(
        c.statement_scope == "CURRENT_ORDER" and placeholder(c.raw_text.rsplit("=", 1)[-1])
        for c in order.clauses
    )


def _scoped_descriptions(order):
    # A formerly flat action can now depend on a prior condition. Identify
    # affected multiline v1 descriptions from the original text as well as
    # from unresolved clauses, including on ledgers written before this rule.
    sources = {d.document_id for d in order.source_documents if d.layout_profile == "mica-logic-v1"}
    if not sources:
        return False
    # An unresolved final exception is still a blocker. It cannot change
    # the scope of a later action when no substantive text follows it.
    pending = {}
    for clause in order.clauses:
        span = clause.source_span
        if clause.disposition == "UNRESOLVED" and span.text_span is not None:
            end = span.text_span.end
            pending[span.block_id] = min(pending.get(span.block_id, end), end)
    for block in order.source_blocks:
        if (
            block.document_id in sources
            and block.effective_status == "CURRENT"
            and block.formatting.get("header") == "Control description"
            and block.formatting.get("statement_scope") == "CURRENT_ORDER"
        ):
            lines = (line for line in block.raw_text.splitlines() if line.strip())
            next(lines, None)
            if block.block_id in pending and block.raw_text[pending[block.block_id] :].strip():
                return True
            if any(line[0].isspace() for line in lines):
                return True
    return False


def link_policy(order):
    """Only change receipts whose interpretation uses the new engineering rules."""
    if sum(r.behavior is not None and r.behavior.reset is not None for r in order.requirements) > 1:
        return LINK_POLICY
    if order.context and order.context.language_profile == "mica-v1":
        if any(d.layout_profile == f"mica-{d.role}-v2" for d in order.source_documents):
            return LINK_POLICY
        if (
            _scoped_descriptions(order)
            or _placeholder_claim(order)
            or any(a.property in {"connection_mode", "communication_id"} for a in order.assertions)
        ):
            return LINK_POLICY
    return None


def outdated_links(order):
    return order.context is not None and order.context.link_policy != link_policy(order)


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


def clause_text(block, native):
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


def is_explicit_function_id(value):
    """An explicit Function ID cell may use a wider grammar than a label."""
    return type(value) is str and re.fullmatch(NATIVE_ID, value) is not None


def is_function_id(value):
    return type(value) is str and re.fullmatch(FUNCTION, value) is not None
