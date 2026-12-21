"""Mica order language v1. These rules see no catalog descriptions or candidates."""

import re
from datetime import date

from busconfig.domain.contracts import (
    AliasRegistry,
    CompletenessPolicy,
    CompositionRequest,
    ReviewedAlias,
    SourceAssertion,
    ValueState,
)
from busconfig.domain.invariants import SelectionInvariantError, validate_selection_rows
from busconfig.domain.order_sources import issue, order_id
from busconfig.orders import mica_v2
from busconfig.orders.templates import Match

RULE_AS_OF = date(2026, 1, 1)


def supported_layout(role, profile):
    return profile == f"mica-{role}-v1" or (
        profile == f"mica-{role}-v2" and profile in mica_v2.HEADERS
    )


def native_document_id(role, revision, byte_hash, parser, layout, *, versioned=False):
    """Preserve existing Mica v1 / values-v2 evidence and its frozen replays."""
    if not versioned and parser == "xlsx-values-v2" and layout == f"mica-{role}-v1":
        return order_id("DOC", role, revision, byte_hash[7:])
    return order_id("DOC", role, revision, byte_hash[7:], parser, layout)


def reading_id(document, blocks):
    """Name a proven alternate reading independently of labels and generated IDs."""
    source = document.model_dump(exclude={"document_id", "original_path"})
    reading = [
        block.model_dump(exclude={"block_id", "document_id"})
        for block in blocks
        if block.document_id == document.document_id
    ]
    return order_id("DOC-READ1", source, reading)


def has_reading_id(document):
    return bool(re.fullmatch(r"DOC-READ1-[a-f0-9]{64}", document.document_id))


def valid_native_identity(document, blocks=None):
    """Reconstruct reserved identities when their source evidence is available."""
    if has_reading_id(document):
        return blocks is None or document.document_id == reading_id(document, blocks)
    if document.layout_profile not in mica_v2.HEADERS or not re.fullmatch(
        r"DOC-[a-f0-9]{64}", document.document_id
    ):
        return True
    return document.document_id == native_document_id(
        document.role,
        document.business_revision,
        document.byte_hash,
        document.parser_version,
        document.layout_profile,
    )


def native_order_id(documents, decisions):
    return order_id("ORDER", sorted(documents, key=lambda d: d.role), decisions)


def decision_issues(snapshot, decisions):
    for table in decisions:
        try:
            validate_selection_rows(list(table.rows))
        except SelectionInvariantError as exc:
            yield issue(
                exc.code,
                snapshot,
                exc.function_id,
                (table.document.document_id,),
                "Resolve duplicate selections in the original decision rows.",
            )
        else:
            if table.scope == "SUBMITTED":
                yield issue(
                    "SUBMISSION_REVIEW_REQUIRED",
                    snapshot,
                    table.document.document_id,
                    (table.document.document_id,),
                    "Review submitted choices independently before applying them.",
                )


def uses_mica_sources(order):
    """A native workbook still uses the reviewed registry without the Mica language."""
    ctx = order.context
    return ctx is not None and bool(
        ctx.language_profile
        or ctx.selection_sources
        or any(supported_layout(d.role, d.layout_profile) for d in order.source_documents)
    )


def scope_issues(order):
    """Recheck profile metadata even when the proposal carries a fresh content hash."""
    if not uses_mica_sources(order):
        return
    ctx = order.context
    tables = ctx.selection_sources
    docs = order.source_documents
    targets = [(d.role, d.document_id) for d in (*docs, *(t.document for t in tables))]
    if (
        ctx.language_profile != "mica-v1"
        or order.registry != reviewed_aliases()
        or ctx.rule_scope != "mica"
        or ctx.rule_as_of != RULE_AS_OF
        or len({role for role, _ in targets}) != len(targets)
        or len({ref for _, ref in targets}) != len(targets)
        or len({d.business_revision for d in docs}) != 1
        or any(
            not supported_layout(d.role, d.layout_profile)
            or not valid_native_identity(d, order.source_blocks)
            for d in docs
        )
        or any(
            (t.document.role, t.scope, t.sheet)
            not in {
                ("submission", "SUBMITTED", "Submission"),
                ("parent-decision", "HISTORICAL_REFERENCE", "Selections"),
            }
            or t.document.layout_profile != f"mica-{t.document.role}-v1"
            for t in tables
        )
        or order.order_snapshot_id != native_order_id(docs, tables)
    ):
        yield issue(
            "UNVERIFIED_ORDER_SCOPE",
            order.order_snapshot_id,
            "profile",
            tuple(ref for _, ref in targets),
            "Restore the Mica source inventory, registry, rule scope and effective date.",
        )
    yield from decision_issues(order.order_snapshot_id, tables)


# A label is a reviewed identity only in the named layout with NO location column.
# The endpoint labels below are two different physical keys under one function.
_IDENTITIES = (
    ("F-LEVEL", "SHELF", "Shelf light", ("logic", "trim")),
    ("F-LEVEL", "SHELF", "Shelf dial", ("pins", "logic")),
    ("F-LEVEL", "SHELF", "Shelf dial with petal cap", ("switches",)),
    ("F-BEACON", "PAIR", "Aisle and desk beacons", ("logic", "pins", "trim")),
    ("F-BEACON", "PAIR", "Beacon keys", ("switches", "logic")),
    ("F-BEACON", "AISLE", "Aisle beacon at LOAM/K2.1", ("switches",)),
    ("F-BEACON", "DESK", "Desk beacon at LOAM/K2.2", ("switches",)),
    ("F-TAG", "TAG", "Route tag", ("logic", "trim")),
    ("F-CALL", "BUTTON", "Call button and lamp", ("pins",)),
    ("F-CALL", "BUTTON", "Stop request", ("logic", "trim")),
    ("F-CALL", "BUTTON", "Counter change", ("logic",)),
    ("F-LAMP", "LIGHT", "Call lamp", ("logic", "trim")),
)
_REVIEWER = "Fictional Mica wiring desk"


def reviewed_aliases() -> AliasRegistry:
    aliases = []
    policies = []
    for owner, device, label, roles in _IDENTITIES:
        for role in roles:
            aliases.append(
                ReviewedAlias(
                    layout_profile=f"mica-{role}-v1",
                    location=None,
                    label=label,
                    function_id=owner,
                    entity_id=f"MICA-{device}",
                    reviewer=_REVIEWER,
                    source_ref=f"MICA-ALIAS-{device}-{role}.1",
                )
            )
        if "trim" in roles:
            tag = device == "TAG"
            policies.append(
                CompletenessPolicy(
                    policy_id="FIT.1" if tag else f"FIT-{device}.1",
                    layout_profile="mica-trim-v1",
                    subject=label,
                    function_id=owner,
                    signer="trim desk",
                    reviewer=_REVIEWER,
                    source_ref="MICA-FIT-SCHEDULE.1" if tag else f"MICA-FIT-{device}.1",
                )
            )
    return AliasRegistry(aliases=tuple(aliases), completeness_policies=tuple(policies))


INTERFACE = "BUTTON, NACRE/local-event-6, ACK and CALL-LIGHT"
COLUMNS = {
    "mica-logic-v1": {"Control description", "Reset on CLEAR"},
    "mica-switches-v1": {"Mechanism", "Switch model", "Preferred lens"},
    "mica-trim-v1": {"Socket"},
    "mica-pins-v1": {"Current connection", "Loom note"},
    **mica_v2.COLUMNS,
}


def _rule(code, **values):
    return Match(f"mica.{code}.1", "BEHAVIOR", fields=tuple(values.items()))


def _property(key, value):
    return Match(f"mica.{key}.1", "FACT", fields=((key, value),))


_TEXT = {
    "While asleep ignore it.": _rule("asleep", ignore_asleep=True),
    "Set either beacon by momentary contact. Clear both when CLEAR rises.": _rule(
        "pair", paired_beacons=True, mechanism="momentary", resets_on_clear=True
    ),
    "While the harness is powered a rising CLEAR must extinguish both beacons.": _rule(
        "clear", paired_beacons=True, resets_on_clear=True
    ),
    "Illuminate continuously while enabled. Either driver technology is approved.": _rule(
        "continuous", while_enabled=True
    ),
    "Count each press once. Local or announced counting is permitted.": _rule(
        "count", count_once=True, mode=("local", "announced")
    ),
    "Keep lit whenever powered regardless of button or acknowledgement.": _rule(
        "supply", steady_supply=True, input="supply"
    ),
    "Replace announced counting with local-only counting. Emit no pulse. "
    "There is no separate lamp request.": _rule("local", count_once=True, mode=("local",)),
    "Powered and initially idle, count on the press edge and light the lamp within 12 ms. "
    "Hold until ACK, then clear within 12 ms. Input edges are at least 30 ms apart.": Match(
        "mica.relay.1",
        "BEHAVIOR",
        fields=(("count_once", True), ("mode", ("announced",))),
        composition=CompositionRequest(
            pattern="COUNT_AND_LIGHT",
            clauses=("count", "emit", "activate", "clear"),
            operating_domain="Powered, initially idle. BUTTON and ACK rising edges occur at "
            "least 30 ms apart.",
            interface_assumptions=INTERFACE,
            interface_property="call_interface",
        ),
    ),
}
_STEPS = r"([0-9]{1,3}(?:/[0-9]{1,3}){1,15})"


def _description(raw):
    if raw in _TEXT:
        return _TEXT[raw]
    if match := re.fullmatch(
        r"Use (DIAL-[A-Z]) with a (momentary|latching) contact\. While awake step "
        + _STEPS
        + r", otherwise ignore presses\.",
        raw,
    ):
        return _rule(
            "dial",
            binding=match[1],
            mechanism=match[2],
            sequence=tuple(map(int, match[3].split("/"))),
            awake_step=True,
            ignore_asleep=True,
        )
    if match := re.fullmatch(
        r"Tide step\. While the gallery is awake advance through "
        + _STEPS
        + r", once per actuation\.",
        raw,
    ):
        return _rule("awake", sequence=tuple(map(int, match[1].split("/"))), awake_step=True)
    return None


def parse_mica(profile, header, raw, data_type):
    """Exact profile, data type and full-clause matching, including replay."""
    if header not in COLUMNS.get(profile, ()) or len(raw) > 4096:
        return None
    if profile in mica_v2.HEADERS and header not in mica_v2.DESCRIPTIONS:
        return mica_v2.parse_field(header, raw, data_type)
    if header == "Reset on CLEAR" and data_type == "b" and raw in {"True", "False"}:
        return _property("resets_on_clear", raw == "True")
    if data_type not in {"s", "inlineStr"}:
        return None
    if header in mica_v2.DESCRIPTIONS:
        return _description(raw)
    if header == "Loom note" and raw == "Reed collar":
        return Match("mica.collar.1", "CONTEXT")
    if header == "Current connection" and raw == INTERFACE:
        return _property("call_interface", raw)
    if header == "Mechanism" and raw in {"momentary", "latching"}:
        return _rule("installed", mechanism=raw)
    switches = {"PETAL": "momentary", "CREST": "latching"}
    if header == "Switch model" and raw in switches:
        return _property("mechanism", switches[raw])
    names = {"Current connection": "binding", "Preferred lens": "lens", "Socket": "socket"}
    if header in names and re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", raw):
        return _property(names[header], raw)
    return None


def projections(match, clause_id, subject, block_id, raw):
    return tuple(
        SourceAssertion(
            assertion_id=order_id("ASSERT", clause_id, key),
            subject_id=subject,
            property=key,
            source_block_ids=(block_id,),
            statement_scope="CURRENT_ORDER",
            value_state=ValueState.KNOWN if value is not None else ValueState.MISSING,
            value=value,
            raw_text=raw,
            origin="NATIVE_DOCUMENT",
        )
        for key, value in match.fields
    )
