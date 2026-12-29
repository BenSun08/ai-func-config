"""Native library-v1 drafts. Each alternative carries every original cell and its ordinal."""

import re
from collections import defaultdict

from busconfig.desktop import SYSTEMS
from busconfig.desktop.boundary import Fault, milliseconds
from busconfig.desktop.storage import hex_digest, read_file
from busconfig.desktop.workbooks import LIBRARY, TOKEN, read_rows, source, stable
from busconfig.domain.contracts import (
    AttributeSpec,
    AttributeValue,
    CandidateSource,
    ConfigRevision,
    SourceBlock,
    SourceDocument,
    ValueState,
    XlsxLocator,
)
from busconfig.domain.invariants import source_block_id
from busconfig.domain.order_sources import FUNCTION
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.tabular import TabularSnapshot, identity
from busconfig.orders.templates import parse_clause

SHEET = "功能配置"


def cell(document, row, columns, text):
    locator = XlsxLocator(sheet=SHEET, cells=tuple(f"{col}{row}" for col in columns))
    return SourceBlock(
        block_id=source_block_id(document, locator),
        document_id=document.document_id,
        document_hash=document.byte_hash,
        locator=locator,
        raw_text=text or "",
        effective_status="CURRENT",
    )


def conditions(text, row):
    fields = {}
    for line in (text or "").splitlines():
        clause = parse_clause(line, frozenset())
        if (
            not clause
            or clause.kind != "FACT"
            or not clause.key
            or type(clause.value) not in {str, int, bool}
            or clause.key in fields
        ):
            raise Fault(f"INVALID_CONDITION_F{row}")
        fields[clause.key] = clause.value
    return fields


def read_library(path, *, key=None, template=False):
    document = source(path, "template" if template else "library", "library-v1", key)
    meta, header, *rows = read_rows(document, SHEET, len(LIBRARY))
    label, version, layout, *extra = meta
    if (
        label != ("交付模板" if template else "功能库")
        or not version
        or not TOKEN.fullmatch(version)
        or layout != "library-v1"
        or any(v is not None for v in extra)
        or header != LIBRARY
    ):
        raise Fault("LIBRARY_PROFILE")
    families, seen, records = {}, set(), []
    types = defaultdict(dict)
    for n, (system, function, name, choice, description, text, selected) in enumerate(rows, 3):
        if system not in SYSTEMS or not re.fullmatch(FUNCTION, function or ""):
            raise Fault(f"INVALID_FUNCTION_B{n}")
        if (
            not name
            or not name.strip()
            or not description
            or not description.strip()
            or not TOKEN.fullmatch(choice or "")
            or selected is not None
        ):
            raise Fault(f"INVALID_LIBRARY_ROW_{n}")
        if choice in seen:
            raise Fault(f"DUPLICATE_CONFIG_D{n}")
        if families.setdefault(function, (system, name)) != (system, name):
            raise Fault(f"FUNCTION_OWNER_B{n}")
        seen.add(choice)
        fields = conditions(text, n)
        for prop, value in fields.items():
            if value in ("UNKNOWN", "NOT_APPLICABLE"):
                continue
            kind = {bool: "BOOLEAN", int: "INTEGER", str: "STRING_ID"}[type(value)]
            if types[function].setdefault(prop, kind) != kind:
                raise Fault(f"CONDITION_TYPE_F{n}")
        records.append(
            {
                "row": n,
                "system": system,
                "function": function,
                "name": name,
                "choice": choice,
                "description": description,
                "condition": text,
                "fields": fields,
            }
        )
    if {row["system"] for row in records} != set(SYSTEMS):
        raise Fault("INCOMPLETE_SYSTEMS")
    for r in records:
        for prop in r["fields"]:
            types[r["function"]].setdefault(prop, "STRING_ID")
    for r in records:
        specs = types[r["function"]]
        if not specs:
            raise Fault(f"MISSING_CONDITIONS_F{r['row']}")
        r["unknown"] = sorted(
            prop for prop in specs if r["fields"].get(prop, "UNKNOWN") == "UNKNOWN"
        )
    return {
        "document": stable(document, version).model_dump(mode="json"),
        "version": version,
        "scope": version.split(".", 1)[0],
        "rows": records,
        "types": dict(types),
    }


def catalog(release, details, *, experience=None, rules=None):
    """Build exact per-family comparison specs without a user-authored attribute sheet."""
    document = SourceDocument.model_validate_json(canonical_json(details["document"]))
    revisions, sources = [], []
    for row in sorted(details["rows"], key=lambda item: item["choice"]):
        n, choice, owner = row["row"], row["choice"], row["function"]
        heading = cell(document, n, "D", choice)
        definition = cell(document, n, "E", row["description"])
        required = cell(document, n, "F", row["condition"])
        sources.append(
            CandidateSource(
                config_revision_id=choice,
                document=document,
                function_heading=cell(document, n, "BC", owner + " " + row["name"]),
                configuration_heading=heading,
                body=(definition, required),
            )
        )
        attributes, specs = {}, []
        for prop, kind in sorted(details["types"][owner].items()):
            spec = AttributeSpec(attribute_code=prop, value_type=kind)
            specs.append(spec)
            value = row["fields"].get(prop, "UNKNOWN")
            state = {
                "UNKNOWN": ValueState.MISSING,
                "NOT_APPLICABLE": ValueState.NOT_APPLICABLE,
            }.get(value, ValueState.KNOWN)
            attributes[spec.key] = AttributeValue(
                value_state=state,
                value=value if state == ValueState.KNOWN else None,
                evidence_ids=(required.block_id,),
                review_state="CONFIRMED",
            )
        revisions.append(
            ConfigRevision(
                config_revision_id=choice,
                configuration_id=choice,
                function_id=owner,
                revision=document.business_revision,
                behavior=row["description"],
                applicability="always",
                attributes=attributes,
                conditions=tuple(specs),
                source_block_ids=(heading.block_id, definition.block_id, required.block_id),
            )
        )
    return TabularSnapshot(
        snapshot_id=identity(release, experience, revisions, sources, rules),
        library=release,
        experience=experience,
        config_revisions=tuple(revisions),
        sources=tuple(sources),
        function_ids=tuple(sorted(details["types"])),
        attribute_revision_ids=(),
        composition_template_revision_ids=(),
        rule_revision_ids=tuple(r.rule_revision_id for r in rules.rules) if rules else (),
        rules=rules,
    )


def import_library(store, path):
    key = store.put(read_file(path))
    details = read_library(store.objects / hex_digest(key), key=key)
    draft = store.save(details)
    catalog(draft, details)
    store.db.execute(
        "INSERT INTO drafts VALUES(?,'library',?,NULL,NULL) ON CONFLICT DO NOTHING",
        (draft, key),
    )
    store.db.execute("UPDATE project SET library_draft=?", (draft,))
    return {
        "draft": draft,
        "version": details["version"],
        "rows": len(details["rows"]),
        "unknown": sum(bool(row["unknown"]) for row in details["rows"]),
    }


def validate_library(store, key):
    row = store.db.execute(
        "SELECT source FROM drafts WHERE digest=? AND kind='library'", (key,)
    ).fetchone()
    if not row:
        raise Fault("MISSING_LIBRARY")
    raw = row[0]
    store.get(raw)
    details = read_library(store.objects / hex_digest(raw), key=raw)
    if canonical_hash(details) != key or store.load(key) != details:
        raise Fault("LIBRARY_CHANGED")
    return details


def publish_release(store, key):
    store.db.execute(
        "INSERT INTO releases VALUES(?,?,?) ON CONFLICT DO NOTHING",
        (key, store.state()["actor"], milliseconds()),
    )


def rebind(store, library, experience):
    state = store.state()
    if (state["library"], state["experience"]) != (library, experience):
        store.db.execute(
            "UPDATE project SET library=?,experience=?,generation=generation+1,"
            "run=NULL,revision=NULL,confirmed=NULL",
            (library, experience),
        )


def publish_library(store, key):
    state = store.state()
    if state["library_draft"] != key:
        raise Fault("STALE_DRAFT")
    details = validate_library(store, key)
    publish_release(store, key)
    store.db.executemany(
        "INSERT INTO catalog VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
        ((key, row["function"], row["choice"], row["row"]) for row in details["rows"]),
    )
    if state["library"] != key:
        rebind(store, key, None)
        store.db.execute("UPDATE project SET experience_draft=NULL")
    return {"library": key, "generation": store.state()["generation"]}
