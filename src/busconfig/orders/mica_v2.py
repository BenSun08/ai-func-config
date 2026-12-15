"""Explicit v2 Mica layouts within the existing controlled order language."""

import re
from collections import defaultdict
from collections.abc import Mapping

from busconfig.domain.contracts import ValueState
from busconfig.domain.order_sources import (
    LABEL_FIELDS,
    LINK_POLICY,
    NATIVE_ID,
    SIGNAL_PROPERTIES,
    issue,
    placeholder,
)
from busconfig.orders.templates import Match

_IDENTITY = ("Component ID", "Function ID", "Location")
_CAN_FIELDS = ("Network ID", "Frame format", "Signal ID", "Decoding")
HEADERS = {
    "mica-pins-v2": (
        "Device",
        *_IDENTITY,
        "Controller endpoint",
        "Current connection",
        "Direction",
        "Port role",
        "Logic description",
    ),
    "mica-logic-v2": (
        "Item",
        *_IDENTITY,
        "Control description",
        "Change indicator",
        "Baseline revision",
    ),
    "mica-switches-v2": (
        "Component",
        *_IDENTITY,
        "Functional logic",
        "Physical positions",
        "Mechanism",
        "Controlled state sequence",
        "Indicator color",
        "Backlight color",
        "Switch type",
        "Rocker switch ID",
        *_CAN_FIELDS,
    ),
}
# The label and three identity cells go through the existing scoped native resolver.
COLUMNS = {
    profile: set(headers).difference(LABEL_FIELDS, _IDENTITY)
    for profile, headers in HEADERS.items()
}
DESCRIPTIONS = {"Control description", "Logic description", "Functional logic"}
_TEXT_FIELDS = {
    # Keep the Mica v1 product binding, including its missing-value review target.
    "Current connection": "binding",
    "Port role": "port_role",
    "Indicator color": "indicator_color",
    "Backlight color": "backlight_color",
    "Switch type": "switch_type",
    "Network ID": "network",
    "Signal ID": "signal",
    "Decoding": "decoding",
}
_ENDPOINT = re.compile(
    rf"(?P<controller>{NATIVE_ID})/(?P<connector>{NATIVE_ID})\.(?P<pin>{NATIVE_ID})"
    rf"(?:@(?P<hardware_revision>{NATIVE_ID}))?"
)

BINDING_FIELDS = tuple(_ENDPOINT.groupindex)


def _fact(code, **values):
    return Match(f"mica.{code}.2", "FACT", fields=tuple(values.items()))


def _known_token(value):
    return type(value) is str and not placeholder(value)


def _identity(value):
    return _known_token(value) and re.fullmatch(NATIVE_ID, value) is not None


def valid_bindings(items):
    """Grouped comparisons require the full endpoint, including hardware revision."""
    return isinstance(items, tuple) and all(
        isinstance(item, Mapping)
        and set(item) == set(BINDING_FIELDS)
        and all(_identity(value) for value in item.values())
        for item in items
    )


def _blank(field):
    # Preserve the native text, including whitespace-only strings, in the ledger.
    return field.value_state == ValueState.MISSING or (
        type(field.value) is str and not field.value.strip()
    )


def _connection(raw, data_type):
    """A frame number is distinct from its network, format, signal and decoding."""
    text = data_type in {"s", "inlineStr"}
    if text and raw in {"硬线", "HARDWIRED"}:
        return _fact("hardwired", connection_mode="HARDWIRED")
    if text and raw == "CAN":
        return _fact("can", connection_mode="CAN", communication_id=None)
    token = None
    if text and re.fullmatch(r"0[xX][0-9a-fA-F]{1,8}", raw):
        token = int(raw, 16)
    elif (text or data_type == "n") and re.fullmatch(r"[0-9]{1,9}", raw):
        token = int(raw)
    if token is not None and token <= 0x1FFFFFFF:
        return _fact("can", connection_mode="CAN", communication_id=f"0x{token:X}")
    # UNKNOWN must never be a known string usable for exact comparison.
    return _fact("connection.UNKNOWN", connection_mode=None)


def parse_field(header, raw, data_type):
    """Interpret one scoped scalar. Free text is allowed only in description columns."""
    if header == "Rocker switch ID":
        return _connection(raw, data_type)
    if header == "Physical positions":
        if data_type == "n" and re.fullmatch(r"[1-9][0-9]{0,2}", raw):
            return _fact("positions", positions=int(raw))
        return None
    if data_type not in {"s", "inlineStr"}:
        return None
    if header == "Change indicator" and raw in {
        "No change",
        "Changed",
        "New",
        "无变化",
        "变更",
        "新增",
    }:
        return Match("mica.change.2", "CONTEXT")
    if header == "Baseline revision" and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", raw):
        return Match("mica.baseline.2", "REFERENCE", raw)
    if header == "Controller endpoint":
        # All endpoints on this native row share its product, port role and direction.
        lines = raw.split("|")
        if not 1 <= len(lines) <= 16 or len(set(lines)) != len(lines):
            return None
        endpoints = []
        # Compare as a set of complete bindings. Keep the original text on the assertion.
        for line in sorted(lines):
            match = _ENDPOINT.fullmatch(line)
            if not match or not all(_known_token(v) for v in match.groups() if v):
                return None
            endpoints.append({key: value for key, value in match.groupdict().items() if value})
        if len(endpoints) == 1:
            return _fact("endpoint", **endpoints[0])
        return _fact("endpoints", bindings=tuple(endpoints))
    if header == "Direction" and raw in {"IN", "OUT"}:
        return _fact("direction", direction=raw)
    if header == "Mechanism" and raw in {"momentary", "latching"}:
        return _fact("mechanism", mechanism=raw)
    if header == "Controlled state sequence" and re.fullmatch(
        r"[0-9]{1,3}(?:/[0-9]{1,3}){1,15}", raw
    ):
        return _fact("sequence", sequence=tuple(map(int, raw.split("/"))))
    if header == "Frame format" and raw in {"STANDARD", "EXTENDED"}:
        return _fact("frame_format", frame_format=raw)
    if (
        header in _TEXT_FIELDS
        and re.fullmatch(r"[A-Za-z0-9_.\u4e00-\u9fff-]{1,96}", raw)
        and _known_token(raw)
    ):
        key = _TEXT_FIELDS[header]
        return _fact(key, **{key: raw})
    return None


_ASSIGNMENT_HEADERS = {
    **{key: header for header, key in _TEXT_FIELDS.items()},
    "direction": "Direction",
    "mechanism": "Mechanism",
    "frame_format": "Frame format",
}


def _known_predicate(predicate):
    if predicate is None:
        return True
    return (
        not placeholder(predicate.signal)
        and not placeholder(predicate.value)
        and all(_known_predicate(operand) for operand in predicate.operands)
    )


def valid_claim(match, *, extended):
    """Check controlled and legacy fields before projecting a Mica claim."""
    if not match:
        return True
    if action := match.behavior:
        return (
            not placeholder(action.output)
            and not placeholder(action.value)
            and _known_predicate(action.condition)
            and _known_predicate(action.reset)
        )
    if match.template_id in {"property-v1", "property-json-v1"}:
        fields = ((match.key, match.value),)
    elif match.template_id.startswith("mica.") and match.template_id.endswith(".1"):
        fields = match.fields
    else:
        # Native extended fields have already passed their dedicated
        # parser, including fields which a SET must never supply.
        return True
    return all(
        not placeholder(value) and (not extended or valid_property(key, value))
        for key, value in fields
    )


NATIVE_ONLY = frozenset({"bindings", "communication_id"})


def valid_property(key, value):
    """The same profile applies to description claims and human corrections."""
    if key == "positions":
        return type(value) is int and 1 <= value <= 999
    if key == "sequence":
        return (
            isinstance(value, (list, tuple))
            and 2 <= len(value) <= 16
            and all(type(v) is int and 0 <= v <= 999 for v in value)
        )
    if key == "connection_mode":
        return type(value) is str and value in {"HARDWIRED", "CAN"}
    if key in NATIVE_ONLY:
        # An endpoint set or message identity must come from its native field.
        return False
    if key in _ENDPOINT.groupindex:
        return _identity(value)
    if header := _ASSIGNMENT_HEADERS.get(key):
        return type(value) is str and parse_field(header, value, "s") is not None
    return True


class InvalidReviewedFact(ValueError):
    """A correction is not supported by the retained native engineering data."""


def extended_order(order):
    return order.context.language_profile == "mica-v1" and any(
        d.layout_profile in HEADERS for d in order.source_documents
    )


def _fits_frame(message_id, frame_format):
    return (
        type(message_id) is str
        and re.fullmatch(r"0x[0-9A-F]{1,8}", message_id)
        and frame_format in ("STANDARD", "EXTENDED")
        and int(message_id, 16) <= (0x7FF if frame_format == "STANDARD" else 0x1FFFFFFF)
    )


def _width_conflict(snapshot, rocker, frame_format):
    return issue(
        "SOURCE_CONFLICT",
        snapshot,
        rocker.subject_id,
        (*rocker.source_block_ids, *frame_format.source_block_ids),
        "The CAN message ID exceeds the standard frame range.",
    )


def effective_frame_issues(context, assertions, issues):
    """Recheck only the native cell pairs covered by a frame correction."""
    # Fresh imports pin their policy in resolve_links. Do not change the
    # original source findings before that point or on a historical replay.
    if (
        not issues
        or not context
        or context.language_profile != "mica-v1"
        or context.link_policy != LINK_POLICY
        or not context.review
    ):
        return issues
    formats = {
        ref: edit.value
        for edit in context.review.facts
        if edit.property == "frame_format"
        for ref in edit.assertion_ids
    }
    if not formats:
        return issues
    # A linked fact can include several rows and SET statements. Each width
    # issue belongs to one switch's own message ID and dedicated format cell.
    frames = {a.subject_id: a for a in assertions if a.property == "communication_id"}
    resolved = set()
    for claim in assertions:
        if claim.assertion_id not in formats or claim.property != "frame_format":
            continue
        frame = frames.get(claim.subject_id)
        if (
            frame
            and claim.value == "STANDARD"
            and _fits_frame(frame.value, formats[claim.assertion_id])
        ):
            resolved.add(_width_conflict(context.order_snapshot_id, frame, claim).issue_id)
    return tuple(i for i in issues if i.issue_id not in resolved)


def check_review(order):
    """Validate the resolved facts on each affected device without joining signals."""
    state = order.context.review
    if not state or not state.facts or order.context.language_profile != "mica-v1":
        return
    if any(placeholder(edit.value) for edit in state.facts):
        raise InvalidReviewedFact("An unknown marker cannot confirm a reviewed value")
    if not extended_order(order):
        return
    affected = set()
    for edit in state.facts:
        if not valid_property(edit.property, edit.value):
            raise InvalidReviewedFact("Invalid reviewed engineering value")
        if edit.property == "connection_mode" or edit.property in SIGNAL_PROPERTIES:
            affected.add(edit.subject_id)
    if not affected:
        return
    signals = defaultdict(dict)
    for fact in order.facts:
        if fact.subject_id in affected and (
            fact.property == "connection_mode" or fact.property in SIGNAL_PROPERTIES
        ):
            signals[fact.subject_id][fact.property] = fact.value
    for subject in affected:
        values = signals[subject]
        if values == {"connection_mode": "HARDWIRED"}:
            continue
        # A message ID is native-only. A reviewed mode cannot create a bus,
        # supply an absent switch row or import another switch's fields.
        if (
            values.get("connection_mode") != "CAN"
            or not all(values.get(k) for k in SIGNAL_PROPERTIES)
            or not _fits_frame(values.get("communication_id"), values.get("frame_format"))
        ):
            raise InvalidReviewedFact("Incomplete or inconsistent reviewed signal")


def row_issues(snapshot, profiles, blocks, primary, clauses, derived):
    """Check row-dependent evidence without inventing inherited or decoded facts."""
    rows = defaultdict(dict)
    for block in blocks:
        if profiles[block.document_id] not in HEADERS or block.effective_status != "CURRENT":
            continue
        assertion = primary.get(block.block_id)
        if assertion and assertion.statement_scope == "CURRENT_ORDER":
            rows[assertion.subject_id][assertion.property] = assertion
    # Index by the native block so a generic SET clause in another cell cannot
    # complete the identity of a signal or supply its decoding.
    projected = defaultdict(dict)
    for assertion in derived:
        projected[assertion.source_block_ids[0]][assertion.property] = assertion.value
    by_block = defaultdict(list)
    for clause in clauses:
        by_block[clause.source_span.block_id].append(clause)
    for subject, fields in rows.items():

        def problem(code, message, *keys):
            refs = [ref for k in keys if k in fields for ref in fields[k].source_block_ids]
            return issue(code, snapshot, subject, refs, message)

        for key in _IDENTITY:
            if (
                key == "Location"
                and key in fields
                and fields[key].value_state == ValueState.MISSING
            ):
                continue
            if key in fields and not _identity(fields[key].value):
                yield problem("IDENTITY_INCOMPLETE", f"Supply an exact {key}.", key)
        for key in (
            "Current connection",
            "Controller endpoint",
            "Direction",
            "Port role",
            "Physical positions",
            "Mechanism",
            "Switch type",
        ):
            if key in fields and _blank(fields[key]):
                yield problem("MISSING_ORDER_FIELD", f"Supply the current {key}.", key)
        for key in ("Logic description", "Control description", "Functional logic"):
            if key not in fields:
                continue
            cell = fields[key]
            statements = by_block[cell.source_block_ids[0]]
            if _blank(cell) or all(
                c.kind == "REFERENCE" or c.disposition == "IRRELEVANT" for c in statements
            ):
                yield problem(
                    "CURRENT_DESCRIPTION_MISSING",
                    "Supply current logic. A change marker or baseline does not establish it.",
                    key,
                    "Change indicator",
                    "Baseline revision",
                )
            function = fields.get("Function ID")
            if (
                function
                and _identity(function.value)
                and any(c.function_id and c.function_id != function.value for c in statements)
            ):
                yield problem(
                    "SOURCE_CONFLICT",
                    "Confirm the function named by this description.",
                    "Function ID",
                    key,
                )
        if "Rocker switch ID" in fields:
            yield from _signal_issues(snapshot, fields, projected, problem)


def _signal_issues(snapshot, fields, projected, problem):
    rocker = fields["Rocker switch ID"]
    values = projected[rocker.source_block_ids[0]]
    mode = values.get("connection_mode")
    supplied = [
        key for key in _CAN_FIELDS if key in fields and projected[fields[key].source_block_ids[0]]
    ]
    if mode is None:
        yield problem(
            "CONNECTION_MODE_UNKNOWN",
            "Confirm HARDWIRED or CAN and the message identifier for this switch.",
            "Rocker switch ID",
        )
    elif mode == "HARDWIRED" and supplied:
        yield problem(
            "SOURCE_CONFLICT",
            "Resolve the CAN fields on a hardwired switch.",
            "Rocker switch ID",
            *supplied,
        )
    if mode != "CAN":
        return
    frame = values.get("communication_id")
    if not frame or len(supplied) < len(_CAN_FIELDS):
        yield problem(
            "SIGNAL_DEFINITION_MISSING",
            "Supply the CAN message ID, network, frame format, signal ID and decoding.",
            "Rocker switch ID",
            *_CAN_FIELDS,
        )
    if (
        frame
        and "Frame format" in fields
        and fields["Frame format"].value == "STANDARD"
        and not _fits_frame(frame, "STANDARD")
    ):
        yield _width_conflict(snapshot, rocker, fields["Frame format"])
