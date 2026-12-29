"""Extract and seal the native four-source ledger before consulting a catalog."""

from datetime import date

from busconfig.desktop.boundary import Fault
from busconfig.desktop.layouts import read_schedule
from busconfig.desktop.library import validate_library
from busconfig.desktop.storage import hex_digest, read_file
from busconfig.desktop.workbooks import HEADERS, ROLES, TOKEN, read_rows, source, stable
from busconfig.domain.contracts import AliasRegistry, LayoutProfile, OrderContext
from busconfig.domain.order_sources import issue, order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.xlsx_parser import parse_xlsx
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.linker import resolve_links
from busconfig.orders.templates import REGISTRY_VERSION

MAPPING = "exact-function-v1"
SCOPES = ("CURRENT_ORDER", "CURRENT_ORDER", "CURRENT_ORDER", "HISTORICAL_REFERENCE")


def read_order(path, role, key):
    if role not in ROLES:
        raise Fault("UNKNOWN_ROLE")
    profile = LayoutProfile(
        profile_id=role + "-v1",
        role=role,
        sheet=ROLES[role],
        preamble_rows=1,
        required_headers={"CURRENT_ORDER": HEADERS[:3], "HISTORICAL_REFERENCE": HEADERS[3:]},
    )
    doc = source(path, role, profile.profile_id, key)
    meta, scopes, headers, *rows = read_rows(doc, profile.sheet, 4, order=True)
    order, revision, layout, as_of = meta
    if (
        layout != profile.profile_id
        or not TOKEN.fullmatch(revision or "")
        or not order
        or not order.strip()
        or len(order) > 128
        or scopes != SCOPES
        or headers != HEADERS
    ):
        raise Fault("ORDER_PROFILE")
    try:
        when = date.fromisoformat(as_of)
        if when.isoformat() != as_of:
            raise Fault("ORDER_DATE")
    except (ValueError, TypeError) as exc:
        raise Fault("ORDER_DATE") from exc
    doc = doc.model_copy(update={"business_revision": revision})
    parsed = parse_xlsx(doc, profile)
    issues = list(parsed.issues)
    for n, row in enumerate(rows, 4):
        for col, value in zip("ABC", row[:3], strict=True):
            if value is None or (isinstance(value, str) and value.strip() in ("", "/")):
                address = f"{col}{n}"
                refs = [b.block_id for b in parsed.source_blocks if address in b.locator.cells]
                issues.append(
                    issue(
                        "PARSE_INCOMPLETE",
                        doc.document_id,
                        address,
                        refs,
                        "A current identity, device or requirement is blank.",
                    )
                )
    return (order, revision, when), parsed.model_copy(
        update={"document": stable(doc, revision), "issues": tuple(issues)}
    )


def _check_paths(paths):
    if set(paths) != set(ROLES):
        raise Fault("FOUR_INPUTS_REQUIRED")
    if len({key for path, key in paths.values()}) != 4:
        raise Fault("DUPLICATE_INPUT")


def extract(paths):
    _check_paths(paths)
    return _interpret([read_order(paths[role][0], role, paths[role][1]) for role in ROLES])


def extract_native(paths, *, profiles=None):
    """Read only the four original schedules. No aliases, catalog or answers."""
    _check_paths(paths)
    if profiles is not None and set(profiles) != set(ROLES):
        raise Fault("FOUR_LAYOUTS_REQUIRED")
    parts, layouts = [], {}
    for role in ROLES:
        path, key = paths[role]
        expected = profiles[role] if profiles is not None else None
        if profiles is not None and not isinstance(expected, dict):
            raise Fault("INVALID_LAYOUT")
        try:
            info, result, layouts[role] = read_schedule(path, role, key, expected)
        except Fault as exc:
            raise Fault(f"{role.upper()}_{exc.code}") from exc
        parts.append((info, result))
    return (*_interpret(parts), layouts)


def _interpret(parts):
    if len({meta for meta, _ in parts}) != 1:
        raise Fault("MIXED_ORDERS")
    name, revision, when = parts[0][0]
    parsed = [result for _, result in parts]
    pins = [result.document for result in parsed]
    context = OrderContext(
        order_snapshot_id=order_id("ORDER", REGISTRY_VERSION, pins),
        catalog_function_ids=(),
    )
    ledger = interpret_order(parsed, context)
    metadata = {
        "title": name + " · " + revision,
        "order": name,
        "revision": revision,
        "as_of": when.isoformat(),
        "language": REGISTRY_VERSION,
    }
    return metadata, ledger


def link(ledger, metadata, details, review=None):
    context = ledger.context.model_copy(
        update={
            "catalog_function_ids": tuple(sorted(details["types"])),
            "rule_scope": details["scope"],
            "rule_as_of": date.fromisoformat(metadata["as_of"]),
            "review": review,
        }
    )
    return resolve_links(ledger.model_copy(update={"context": context}), AliasRegistry())


def bind(store, files, command):
    state = store.state()
    library, experience = state["library"], state["experience"]
    if not library:
        raise Fault("PUBLISH_LIBRARY_FIRST")
    source_paths = {}
    for role in ROLES:
        path = files.resolve(getattr(command, role), role)
        key = store.put(read_file(path))
        source_paths[role] = (store.objects / hex_digest(key), key)
    metadata, ledger = extract(source_paths)
    ledger_key = store.save(ledger)
    # Never pass a catalog or rules to the extraction path above.
    details = validate_library(store, library)
    linked = link(ledger, metadata, details)
    binding = store.save(
        {
            **metadata,
            "ledger": ledger_key,
            "mapping": MAPPING,
            "library": library,
            "experience": experience,
            "linked": store.save(linked),
        }
    )
    generation = state["generation"] + 1
    store.db.execute(
        "INSERT INTO generations VALUES(?,?,?,?,?)",
        (generation, library, experience, ledger_key, binding),
    )
    roles = {d.document_id: d.role for d in ledger.source_documents}
    for document in ledger.source_documents:
        store.db.execute(
            "INSERT INTO sources VALUES(?,?,?,?)",
            (generation, document.role, document.byte_hash, store.save(document)),
        )
    store.db.executemany(
        "INSERT INTO evidence VALUES(?,?,?,?)",
        (
            (generation, b.block_id, canonical_json(b.locator).decode(), roles[b.document_id])
            for b in ledger.source_blocks
        ),
    )
    store.db.execute(
        "UPDATE project SET generation=?,run=NULL,revision=NULL,confirmed=NULL", (generation,)
    )
    return {
        "generation": generation,
        "binding": binding,
        "ledger": ledger_key,
        "title": metadata["title"],
        "requirements": len(ledger.requirements),
        "issues": len(linked.issues),
        "unresolved": len(linked.residual_demands),
    }


def current_binding(store):
    state = store.state()
    row = store.db.execute(
        "SELECT binding FROM generations WHERE generation=? AND library=? AND experience IS ?",
        (state["generation"], state["library"], state["experience"]),
    ).fetchone()
    if not row:
        raise Fault("BIND_ORDER_FIRST")
    return store.load(row[0])


def replay(store):
    """Re-read pinned originals, never an edited working copy or a UI-supplied link."""
    state = store.state()
    binding = current_binding(store)
    paths, pins = {}, {}
    for role, content, pin in store.db.execute(
        "SELECT role,content,pin FROM sources WHERE generation=?", (state["generation"],)
    ):
        store.get(content)
        paths[role] = store.objects / hex_digest(content), content
        pins[role] = store.load(pin)
    metadata, ledger = extract(paths)
    if (
        canonical_hash(ledger) != binding["ledger"]
        or store.get(binding["ledger"]) != canonical_json(ledger)
        or pins != {d.role: d.model_dump(mode="json") for d in ledger.source_documents}
    ):
        raise Fault("SOURCE_REPLAY_MISMATCH")
    details = validate_library(store, state["library"])
    linked = link(ledger, metadata, details)
    expected = {
        **metadata,
        "ledger": canonical_hash(ledger),
        "mapping": MAPPING,
        "library": state["library"],
        "experience": state["experience"],
        "linked": canonical_hash(linked),
    }
    if canonical_json(binding) != canonical_json(expected) or store.get(
        binding["linked"]
    ) != canonical_json(linked):
        raise Fault("BINDING_CHANGED")
    return binding, ledger, details, linked
