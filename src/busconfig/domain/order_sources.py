"""Shared source segmentation and evidence identifiers for extraction and replay."""

import json
import re
from collections.abc import Mapping

from busconfig.domain.contracts import Issue, ValueState
from busconfig.domain.serialization import canonical_hash

SCHEDULE_PARSER = "calibrated-schedules-v1"
MAX_LINK_GROUP = 128


def schedule_literal(block):
    """Only the designated requirement column carries controlled language."""
    return (
        block.formatting.get("schedule") == SCHEDULE_PARSER
        and block.formatting.get("header") != "要求"
    )


def schedule_reference(block):
    """Only an exact historical or planned column can be excluded by calibration."""
    return block.formatting.get("schedule") == SCHEDULE_PARSER and block.formatting.get(
        "statement_scope"
    ) in {"HISTORICAL_REFERENCE", "PLANNED_USE"}


def schedule_marker(text):
    """Explicit schedule markers retain the spelling that distinguishes them from a blank."""
    text = text.strip().upper()
    if text in {"", "/", "未知", "UNKNOWN"}:
        return ValueState.MISSING
    if text in {"不适用", "NOT_APPLICABLE"}:
        return ValueState.NOT_APPLICABLE
    return None


FUNCTION = r"F-[A-Z0-9][A-Z0-9_-]*"
NATIVE_ID = r"[A-Za-z0-9_-]+"
ENDPOINT = re.compile(rf"{NATIVE_ID}/{NATIVE_ID}\.{NATIVE_ID}(?:@{NATIVE_ID})?")
SIGNAL_IDENTITY = ("Network ID", "Frame ID", "Frame format", "Signal ID")

SCHEDULE_UNITS = {"count": "件", "window_ms": "ms"}
_SCHEDULE_IDS = {
    "Item",
    "Component ID",
    "controller",
    "pin",
    "direction",
    "message_role",
    "channel",
}
_SCHEDULE_ENUMS = {"direction": {"输入", "输出", "双向"}, "message_role": {"标识", "事件", "反馈"}}


def schedule_problem(key, value):
    """Require the same field type and wording on intake and clarification."""
    if value is None or (type(value) is str and schedule_marker(value)):
        return "missing identity" if key in _SCHEDULE_IDS else None
    if type(value) is str and any(
        word in value
        for word in (
            "?",
            "？",
            "是否",
            "待定",
            "取消",
            "作废",
            "撤销",
            "删除",
            "已停用",
            "已失效",
            "已废止",
        )
    ):
        return "unresolved wording"
    if type(value) is str and any(word in value for word in ("见图", "如图", "附图")):
        return "missing image"
    if key in {"option_selected", "enabled"}:
        valid = type(value) is bool
    elif key in SCHEDULE_UNITS:
        valid = type(value) is int and 0 <= value <= 2**31 - 1
    else:
        valid = type(value) is str and bool(value.strip()) and len(value) <= 4096
        if valid and key in _SCHEDULE_ENUMS:
            valid = value in _SCHEDULE_ENUMS[key]
        if valid and key in {"Item", "Component ID"}:
            valid = re.fullmatch(FUNCTION if key == "Item" else NATIVE_ID, value)
    if not valid:
        raise ValueError("Invalid schedule field value")
    return None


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
        *SIGNAL_IDENTITY,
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
CUSTOM_OBSERVATIONS = NATIVE_FIELDS.difference(
    {*LABEL_FIELDS, "Component ID", "Location", "Function ID", "Fitted", "Signed by"}
)
LINK_POLICY = "order-link-v9"
CUSTOM_LINK_POLICY = "order-link-v11"
# This order is also part of the worker execution version.
CURRENT_LINK_POLICIES = (LINK_POLICY, CUSTOM_LINK_POLICY)
V9_OR_LATER = frozenset(CURRENT_LINK_POLICIES)
V8_OR_LATER = V9_OR_LATER | {"order-link-v8"}
V7_OR_LATER = V8_OR_LATER | {"order-link-v7"}
V6_OR_LATER = V7_OR_LATER | {"order-link-v6"}
V5_OR_LATER = V6_OR_LATER | {"order-link-v5"}
V4_OR_LATER = V5_OR_LATER | {"order-link-v4"}
TERMINAL_PROPERTIES = frozenset(
    {"controller", "connector", "pin", "hardware_revision", "port_role", "direction", "bindings"}
)
SIGNAL_PROPERTIES = frozenset({"network", "frame_format", "signal", "decoding", "communication_id"})


def empty_review_slot(claim):
    """Only the business slot is empty. Keep the literal value on its assertion."""
    return (
        claim.property in {"Current connection", "Mechanism"}
        and claim.value_state == "KNOWN"
        and type(claim.value) is str
        and not claim.value.strip()
    )


def placeholder(value):
    """Reserve unknown scalar values, including values nested in a typed operand."""
    if isinstance(value, Mapping):
        return any(placeholder(v) for v in value.values())
    if isinstance(value, (tuple, list)):
        return any(placeholder(v) for v in value)
    return type(value) is str and value.strip().upper() in {"UNKNOWN", "未知"}


_BEHAVIOR_MARKER = re.compile(r"(?:^|[\s(,=])(?:UNKNOWN|未知)(?=$|[\s),=])", re.IGNORECASE)


def _structured_marker(text):
    # Inspect the same bounded input before or after projection. A key
    # bearing a marker's spelling is not itself a value.
    if len(text) > 4096 or not text.startswith(("SET ", "设置 ")) or " = JSON " not in text:
        return False
    try:
        return placeholder(json.loads(text.split(" = JSON ", 1)[1]))
    except (ValueError, RecursionError):
        return False  # Invalid JSON already requires clarification.


def reserved_review(context):
    return context.language_profile == "mica-v1" and bool(
        context.review and any(placeholder(r.value) for r in context.review.facts)
    )


def _placeholder_claim(order):
    # Detect old projections and the corresponding unparsed replacement
    # from the same retained evidence, even before the first draft exists.
    if reserved_review(order.context):
        return True
    return any(
        c.statement_scope == "CURRENT_ORDER"
        and (
            placeholder(c.raw_text.rsplit("=", 1)[-1])
            or _structured_marker(c.raw_text)
            or (c.raw_text.startswith(("WHEN ", "当 ")) and _BEHAVIOR_MARKER.search(c.raw_text))
        )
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


def _unassigned_observations(order, registry):
    """Detect v1 fact rows whose ownership needs the new mapping check."""
    pending = {
        c.subject_id
        for c in order.clauses
        if c.statement_scope == "CURRENT_ORDER" and c.projects_values and c.kind == "FACT"
    }
    if not pending:
        return False
    # The v1 layouts have one label and no location column. Extended
    # layouts already carry a policy marker, independently of their labels.
    catalog = set(order.context.catalog_function_ids)
    registry = registry or getattr(order, "registry", None)
    aliases = (
        {
            (a.layout_profile, a.label)
            for a in registry.aliases
            if a.location is None and a.function_id in catalog
        }
        if registry
        else set()
    )
    profiles = {d.document_id: d.layout_profile for d in order.source_documents}
    cells = {
        b.block_id: profiles[b.document_id]
        for b in order.source_blocks
        if b.formatting.get("header") in LABEL_FIELDS and b.effective_status == "CURRENT"
    }
    for a in order.assertions:
        if a.subject_id not in pending or a.property not in LABEL_FIELDS:
            continue
        if a.statement_scope != "CURRENT_ORDER" or type(a.value) is not str:
            continue
        label = a.value
        profile = cells.get(a.source_block_ids[0])
        if profile and (
            (profile, label) in aliases or (label in catalog and is_function_id(label))
        ):
            pending.discard(a.subject_id)
    return bool(pending)


def _competing_scalars(order):
    """Identify old Mica rows with two answers to the same native field."""
    from busconfig.domain.reviews import MISSING_MICA

    seen = {}
    for a in order.assertions:
        if (
            a.statement_scope == "CURRENT_ORDER"
            and a.property in MISSING_MICA
            and a.value_state == "KNOWN"
        ):
            digest = canonical_hash(a.value)
            if seen.setdefault(a.property, digest) != digest:
                return True
    return False


def projected_assertion_ids(order):
    """Keep properties derived from text distinct from the original schedule cells."""
    return {ref for c in order.clauses if c.projects_values for ref in c.assertion_ids}


def _shared_fitment_scope(order, registry):
    """Version v1 schedules whose function also occurs outside the signed row.

    This is only a receipt discriminator. The link and demand stages
    decide actual identity, signer validity and instance coverage.
    """
    projected = projected_assertion_ids(order)
    native = [
        a
        for a in order.assertions
        if a.statement_scope == "CURRENT_ORDER"
        and a.assertion_id not in projected
        and a.review_state != "REJECTED"
    ]
    negatives = {a.subject_id for a in native if a.property == "Fitted" and a.value is False}
    if not negatives:
        return False
    if not order.context or order.context.language_profile != "mica-v1":
        return True
    registry = registry or getattr(order, "registry", None)
    if not registry:
        return True
    profiles = {d.document_id: d.layout_profile for d in order.source_documents}
    fields = {
        b.block_id: (profiles[b.document_id], b.formatting.get("header"))
        for b in order.source_blocks
        if b.effective_status == "CURRENT"
    }
    # Only the original native identity column can name a covered device.
    # In particular, SET Component = ... is a property, not the trim label.
    labels = {}
    for a in native:
        if a.property in LABEL_FIELDS and type(a.value) is str:
            profile, field = fields.get(a.source_block_ids[0], (None, None))
            if field == a.property:
                labels[a.subject_id] = profile, a.value
    signed = {labels[key] for key in negatives if key in labels}
    owners = {
        p.function_id
        for p in registry.completeness_policies
        if (p.layout_profile, p.subject) in signed
    }
    # Count every row, including a second negative whose label is not
    # covered by the first row's policy. Only the linker can join them.
    by_label = {
        (a.layout_profile, a.label): a.function_id for a in registry.aliases if a.location is None
    }
    seen = set()
    for profile, label in labels.values():
        owner = by_label.get((profile, label), label)
        if owner in owners:
            if owner in seen:
                return True
            seen.add(owner)
    return False


def invalid_identity(claim):
    """A supplied but unusable identity cannot stand for an absent field."""
    name = claim.property
    if name in SIGNAL_IDENTITY or name == "Current connection":
        if claim.value_state in {"MISSING", "NOT_APPLICABLE"}:
            return False
        value = claim.value
        if type(value) is not str or not value.strip():
            return True
        if name == "Current connection":
            return not ENDPOINT.fullmatch(value) or any(
                placeholder(part) for part in re.split(r"[/@.]", value)
            )
        return placeholder(value)
    if (
        name not in (*LABEL_FIELDS, "Location", "Component ID", "Function ID")
        or claim.value_state == "MISSING"
    ):
        return False
    value = claim.value
    if type(value) is not str or not value.strip() or placeholder(value):
        return True
    return name in {"Component ID", "Function ID"} and not re.fullmatch(NATIVE_ID, value)


def _custom_scope(order):
    if not order.context or not order.source_documents:
        return False
    if order.context.language_profile == "mica-v1" and all(
        d.layout_profile in {f"mica-{d.role}-v1", f"mica-{d.role}-v2"}
        for d in order.source_documents
    ):
        return False
    if any(
        c.statement_scope == "CURRENT_ORDER" and (c.function_id or c.projects_values)
        for c in order.clauses
    ):
        return True
    labels = set()
    for a in order.assertions:
        if a.statement_scope != "CURRENT_ORDER" or a.review_state == "REJECTED":
            continue
        if invalid_identity(a) or a.property == "Function ID" or a.property in CUSTOM_OBSERVATIONS:
            return True
        if a.property in LABEL_FIELDS and a.value_state == "KNOWN":
            if a.subject_id in labels:
                return True
            labels.add(a.subject_id)
    return False


def link_policy(order, registry=None):
    """Select the reader from the native source profile before resolving owners."""
    if (order.context and order.context.schedule) or _custom_scope(order):
        return CUSTOM_LINK_POLICY
    if any(
        c.kind == "DEMAND"
        and not c.requirement_id
        and c.disposition == "PARSED"
        and c.statement_scope == "CURRENT_ORDER"
        for c in order.clauses
    ):
        return LINK_POLICY
    if _shared_fitment_scope(order, registry):
        return LINK_POLICY
    actions = [r.behavior for r in order.requirements if r.behavior]
    if (
        len({a.output for a in actions}) < len(actions)
        or sum(a.reset is not None for a in actions) > 1
    ):
        return LINK_POLICY
    if order.context and order.context.language_profile == "mica-v1":
        if any(d.layout_profile == f"mica-{d.role}-v2" for d in order.source_documents):
            return LINK_POLICY
        if (
            _scoped_descriptions(order)
            or _competing_scalars(order)
            or _placeholder_claim(order)
            or _unassigned_observations(order, registry)
            or any(c.function_id for c in order.clauses if c.kind == "DEMAND")
            or any(
                a.property == "connection_mode"
                or a.property in SIGNAL_PROPERTIES
                or a.property in TERMINAL_PROPERTIES
                or (
                    a.property in {"call_interface", "input"}
                    and (a.raw_text or "").startswith(("SET ", "设置 "))
                )
                for a in order.assertions
            )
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


def applicability_issue(scope, owner, instances):
    """The pending applicability question belongs to every instance of its owner."""
    return issue(
        "UNKNOWN_REQUIRED_FIELD",
        scope,
        owner,
        tuple(i.instance_id for i in instances),
        f"Confirm applicability of {owner} for this order.",
    )


def clause_text(block, native):
    # Data columns and unsupported blocks keep their full native span.
    if (
        native is None
        or native.property in NATIVE_FIELDS
        or schedule_literal(block)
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
