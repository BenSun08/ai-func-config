"""Check the frozen Mica observations against native cells and controlled literals.

The release uses the four visible XLSX layouts below. A parsed cell and a
normalized assertion can have the same text, origin and native block. Their
identities and purposes are distinct.
"""

import json
import re
from collections import defaultdict
from decimal import Decimal

from evals.runners.demand_evidence import verify_demands
from evals.runners.link_evidence import verify_links
from evals.runners.native_clauses import CALL_INTERFACE, verify_clause
from evals.runners.records import _identifier, _indexed, equal, key, require
from evals.runners.references import encode, read_json
from evals.runners.source_issues import verify_source_issues

_COLUMNS = {
    "logic": ("Item", "Control description", "Reset on CLEAR"),
    "pins": ("Device", "Current connection", "Loom note", "Prior order connection", "Planned use"),
    "switches": ("Component", "Mechanism", "Preferred lens", "Switch model"),
    "trim": ("Component", "Fitted", "Socket", "Signed by"),
}
_NON_FACT_FIELDS = {"Device", "Item", "Component", "Control description", "Loom note"}
_TABLES = {
    "parent-decision": ("HISTORICAL_REFERENCE", "Selections"),
    "submission": ("SUBMITTED", "Submission"),
}
_PROPERTIES = {"property-v1", "property-json-v1"}
_TOKEN = r"[A-Za-z_][A-Za-z0-9_-]*"
_STEPS = r"([0-9]{1,3}(?:/[0-9]{1,3}){1,15})"
# The registered phrases are order-language constants, independent of orders,
# configuration descriptions, reference answers and the application's matcher.
_PHRASES = {
    "While asleep ignore it.": ("asleep", dict(ignore_asleep=True)),
    "Set either beacon by momentary contact. Clear both when CLEAR rises.": (
        "pair",
        dict(paired_beacons=True, mechanism="momentary", resets_on_clear=True),
    ),
    "While the harness is powered a rising CLEAR must extinguish both beacons.": (
        "clear",
        dict(paired_beacons=True, resets_on_clear=True),
    ),
    "Illuminate continuously while enabled. Either driver technology is approved.": (
        "continuous",
        dict(while_enabled=True),
    ),
    "Keep lit whenever powered regardless of button or acknowledgement.": (
        "supply",
        dict(steady_supply=True, input="supply"),
    ),
    "Count each press once. Local or announced counting is permitted.": (
        "count",
        dict(count_once=True, mode=["local", "announced"]),
    ),
    "Replace announced counting with local-only counting. Emit no pulse. "
    "There is no separate lamp request.": ("local", dict(count_once=True, mode=["local"])),
    "Powered and initially idle, count on the press edge and light the lamp within 12 ms. "
    "Hold until ACK, then clear within 12 ms. Input edges are at least 30 ms apart.": (
        "relay",
        dict(count_once=True, mode=["announced"]),
    ),
}


def _structured(text):
    """Ordinary SET JSON admits bounded, non-null, losslessly encoded structures."""

    def supported(value, depth=0):
        if depth > 8 or value is None:
            return False
        if isinstance(value, (dict, list)):
            items = value.values() if isinstance(value, dict) else value
            return all(supported(item, depth + 1) for item in items)
        return True

    try:
        value = read_json(text)
        if isinstance(value, (dict, list)) and supported(value):
            exact = json.loads(text, parse_float=Decimal)
            if json.loads(encode(value), parse_float=Decimal) == exact:
                return value
    except (ArithmeticError, RecursionError, ValueError):
        pass  # An unsupported literal supplies no assertion.
    return None


def _description(text, enabled):
    # Ordinary properties retain their exact types with either vocabulary.
    if match := re.fullmatch(rf"(?:SET|设置) ({_TOKEN}) = (.+)", text):
        field, literal = match.groups()
        if literal.startswith("JSON "):
            value = _structured(literal[5:])
            if value is not None:
                return "property-json-v1", "FACT", {field: value}
        elif re.fullmatch(rf"{_TOKEN}|真|假|-?[0-9]{{1,18}}", literal):
            values = {"TRUE": True, "真": True, "FALSE": False, "假": False}
            value = int(literal) if literal.lstrip("-").isdigit() else values.get(literal, literal)
            return "property-v1", "FACT", {field: value}
    if not enabled:
        return None
    if text in _PHRASES:
        code, fields = _PHRASES[text]
    elif dial := re.fullmatch(
        rf"Use (DIAL-[A-Z]) with a (momentary|latching) contact\. While awake step "
        rf"{_STEPS}, otherwise ignore presses\.",
        text,
    ):
        code = "dial"
        fields = dict(
            binding=dial[1],
            mechanism=dial[2],
            sequence=list(map(int, dial[3].split("/"))),
            awake_step=True,
            ignore_asleep=True,
        )
    elif awake := re.fullmatch(
        rf"Tide step\. While the gallery is awake advance through {_STEPS}, once per actuation\.",
        text,
    ):
        code = "awake"
        fields = dict(sequence=list(map(int, awake[1].split("/"))), awake_step=True)
    else:
        return None
    return f"mica.{code}.1", "BEHAVIOR", fields


def _projection(origin, text, enabled):
    if origin["statement_scope"] != "CURRENT_ORDER" or origin["value_state"] != "KNOWN":
        return None
    field, value = origin["property"], origin["value"]
    if (
        (field == "Control description" or (field == "Loom note" and not enabled))
        and isinstance(value, str)
        and len(text) <= 4096
    ):
        return _description(text, enabled)
    if not enabled:
        return None
    if field == "Reset on CLEAR" and type(value) is bool:
        return "mica.resets_on_clear.1", "FACT", dict(resets_on_clear=value)
    if not isinstance(value, str):
        return None
    if field == "Mechanism" and value in {"momentary", "latching"}:
        return "mica.installed.1", "BEHAVIOR", dict(mechanism=value)
    models = {"PETAL": "momentary", "CREST": "latching"}
    if field == "Switch model" and value in models:
        return "mica.mechanism.1", "FACT", dict(mechanism=models[value])
    if field == "Current connection" and value == CALL_INTERFACE:
        return "mica.call_interface.1", "FACT", dict(call_interface=value)
    names = {"Current connection": "binding", "Preferred lens": "lens", "Socket": "socket"}
    if field in names and re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", value):
        name = names[field]
        return f"mica.{name}.1", "FACT", {name: value}
    return None


def _primary(document, block, assertions):
    """There is one literal observation per visible, mapped Mica cell."""
    role = document["role"]
    loc, meta, raw = block["locator"], block["formatting"], block["raw_text"]
    require(role in _COLUMNS and len(loc["cells"]) == 1, "Unsupported native layout")
    cell = loc["cells"][0]
    column = ord(cell[0]) - ord("A")
    require(0 <= column < len(_COLUMNS[role]) and cell[1:].isdigit(), "Invalid native address")
    field = _COLUMNS[role][column]
    scope = {"Prior order connection": "HISTORICAL_REFERENCE", "Planned use": "PLANNED_USE"}.get(
        field, "CURRENT_ORDER"
    )
    equal(
        loc,
        dict(sheet=role, kind="xlsx", cells=[cell], text_span=dict(start=0, end=len(raw))),
        "Different native locator",
    )
    equal(
        [
            meta["header"],
            meta["statement_scope"],
            meta["scope_text"],
            meta["row_hidden"],
            meta.get("column_hidden", False),
            meta.get("scope_hidden", False),
        ],
        [field, scope, scope, False, False, False],
        "Different native field",
    )
    identity = dict(
        schema_version="1.0",
        document_id=document["document_id"],
        document_hash=document["byte_hash"],
        business_revision=document["business_revision"],
        locator=loc,
    )
    bid = "SRC-" + key(identity).removeprefix("sha256:")
    equal(
        [block["block_id"], block["document_hash"], block["effective_status"]],
        [bid, document["byte_hash"], "CURRENT"],
        "Unbound source block",
    )
    subject = _identifier(
        "ROW",
        document["document_id"],
        document["byte_hash"],
        document["business_revision"],
        role,
        int(cell[1:]),
    )
    ref = _identifier("ASSERT", document["parser_version"], document["layout_profile"], bid)
    require(ref in assertions, "Missing native assertion")
    claim = assertions[ref]
    value = claim["value"]
    if raw == "" or raw.strip() == "/":
        require(value is None, "Value supplied for blank cell")
        if raw:
            require(meta["data_type"] in ("s", "inlineStr"), "Invalid slash token")
    else:
        kinds = {"s": (str,), "inlineStr": (str,), "b": (bool,), "n": (int, float)}
        require(
            type(value) in kinds.get(meta["data_type"], ()) and str(value) == raw,
            "Changed native scalar",
        )
    equal(
        claim,
        dict(
            assertion_id=ref,
            subject_id=subject,
            property=field,
            source_block_ids=[bid],
            statement_scope=scope,
            value_state="MISSING" if value is None else "KNOWN",
            value=value,
            raw_text=raw,
            origin="NATIVE_DOCUMENT",
            review_state="UNREVIEWED",
        ),
        "Rewritten primary assertion",
    )
    return claim


def _documents(record):
    """Reconcile every workbook, including the separate historical and submitted rows."""
    order = record["source"]["order"]
    ordinary = order["source_documents"]
    require(len({d["business_revision"] for d in ordinary}) == 1, "Mixed order revisions")
    require(all(d["role"] in _COLUMNS for d in ordinary), "Invalid order source role")
    tables = order["context"].get("selection_sources", [])
    for table in tables:
        role = table["document"]["role"]
        equal([table["scope"], table["sheet"]], _TABLES.get(role), "Wrong decision source scope")
        require(table["rows"], "No decision rows")
    docs = [*ordinary, *(t["document"] for t in tables)]
    files = record["files"]
    equal(sorted(d["role"] + ".xlsx" for d in docs), sorted(files), "Wrong source inventory")
    parser = record["components"]["parser"]
    for doc in docs:
        role, revision = doc["role"], doc["business_revision"]
        path, layout = role + ".xlsx", f"mica-{role}-v1"
        digest = files[path]
        # The original reader predates versioned document identities.
        version = [] if parser == "xlsx-values-v2" else [parser, layout]
        equal(
            doc,
            dict(
                role=role,
                business_revision=revision,
                byte_hash="sha256:" + digest,
                parser_version=parser,
                layout_profile=layout,
                original_path=path,
                document_id=_identifier("DOC", role, revision, digest, *version),
                schema_version="1.0",
            ),
            "Unbound native document",
        )
    snapshot = _identifier("ORDER", sorted(ordinary, key=lambda d: d["role"]), tables)
    equal(order["order_snapshot_id"], snapshot, "Unbound order snapshot")
    equal(order["context"]["order_snapshot_id"], snapshot, "Unbound native context")
    return _indexed(ordinary, "document_id")


def _cells(record):
    order = record["source"]["order"]
    documents = _documents(record)
    assertions = _indexed(order["assertions"], "assertion_id")
    return {
        bid: _primary(documents[b["document_id"]], b, assertions)
        for bid, b in _indexed(order["source_blocks"], "block_id").items()
    }


def verify_headers(receipt, expected):
    """Bind every mapped cell to the actual scope and field, even if its value is blank."""
    seen = set()
    for block in receipt["source"]["order"]["source_blocks"]:
        locator = block["locator"]
        field = f"{locator['sheet']}/{locator['cells'][0][0]}"
        meta = block["formatting"]
        require(field in expected, "Missing native header or scope")
        column = expected[field]
        equal(
            {k: meta[k] for k in column if k in meta},
            column,
            "Different native header or scope",
        )
        seen.add(field)
    equal(sorted(seen), sorted(expected), "Incomplete native header or scope inventory")


def verify_scalars(receipt, expected):
    """The workbook reader returns populated cells. Each such row has a fixed width."""
    wanted = {}
    for address, cell in expected.items():
        role, sheet, coord = address.split("/")
        for column in range(len(_COLUMNS[role])):
            wanted.setdefault(f"{role}/{sheet}/{chr(65 + column)}{coord[1:]}", key(None))
        wanted[address] = cell["typed"]

    primary = _cells(receipt)
    actual = {}
    for block in receipt["source"]["order"]["source_blocks"]:
        loc = block["locator"]
        address = f"{loc['sheet']}/{loc['sheet']}/{loc['cells'][0]}"
        claim = primary[block["block_id"]]
        # The parser keeps a slash as raw text but deliberately assigns it no value.
        raw = block["raw_text"]
        actual[address] = key(raw if raw.strip() == "/" else claim["value"])
    equal(actual, wanted, "Different native scalar or mapped cell inventory")


def _parse_inventory(parsed, blocks):
    # Each frozen Mica sheet places its header just above the first
    # data row. The rows move between originals. Preserve those offsets.
    sheet = parsed["document"]["role"]
    columns = [f"{sheet}!{chr(65 + i)}" for i in range(len(_COLUMNS[sheet]))]
    cells = [b["locator"]["cells"][0] for b in blocks]
    require(cells, "Empty native parse inventory")
    header = min(int(cell[1:]) for cell in cells) - 1
    require(header >= 3, "Invalid native parse inventory")
    equal(
        [b["formatting"]["header_cell"] for b in blocks],
        [f"{cell[0]}{header}" for cell in cells],
        "Wrong native parse inventory header",
    )
    addresses = [f"{sheet}!{cell}" for cell in cells]
    expected = dict(
        schema_version="1.0",
        archive_limits=dict(max_file_bytes=16777216, max_expanded_bytes=67108864, max_members=2048),
        completeness=dict(
            complete=True,
            mandatory_sections_found=True,
            mapped_columns=columns,
            unmapped_columns=[],
            supported_regions=[f"{c}{header}" for c in columns] + addresses,
            unsupported_regions=[],
        ),
        issues=[],
    )
    metadata = {
        k: v for k, v in parsed.items() if k not in {"document", "source_blocks", "assertions"}
    }
    equal(metadata, expected, "Wrong native parse inventory")


def parse_receipts(audit):
    """Check the common input before trusting either interpretation's totals."""
    order = audit["source"]["order"]
    primary = _cells(audit)
    for parsed in audit["native_receipts"]:
        document = parsed["document"]["document_id"]
        blocks = [b for b in order["source_blocks"] if b["document_id"] == document]
        equal(parsed["source_blocks"], blocks, "Native blocks assigned to another document")
        _parse_inventory(parsed, blocks)
        equal(
            parsed["assertions"],
            [primary[b["block_id"]] for b in blocks],
            "Common receipt must contain only the original cell assertions",
        )
    for name, arm in audit["normalization"].items():
        contents = arm["contents"]
        equal([contents["facts"], contents["instances"]], [[], []], "Already linked interpretation")
        _claims(contents, primary, enabled=name == "with")


def _native_lines(cells):
    """Both controls must cite whole lines of prose or the entire scalar cell."""
    expected = {}
    for bid, origin in cells.items():
        text = origin["raw_text"]
        entries = []
        if origin["property"] in {"Control description", "Loom note"}:
            offset = 0
            for line in text.splitlines(keepends=True):
                if stripped := line.strip():
                    left = offset + line.index(stripped)
                    entries.append((left, left + len(stripped), stripped))
                offset += len(line)
        expected[bid] = entries or [(0, len(text), text)]
    return expected


def reserved(value):
    """Read the scalar leaves. JSON field names do not contribute values."""
    todo = [value]
    while todo:
        item = todo.pop()
        if isinstance(item, dict):
            todo.extend(item.values())
        elif isinstance(item, list):
            todo.extend(item)
        elif isinstance(item, str) and item.strip().upper() in {"未知", "UNKNOWN"}:
            return True
    return False


def reserved_literal(text):
    if not text.startswith(("SET ", "设置 ")) or len(text) > 4096:
        return False
    _, sep, raw = text.partition(" = JSON ")
    if not sep:
        return False
    try:
        return reserved(json.loads(raw))
    except (ValueError, RecursionError):
        return False


def unassigned_rows(order):
    """Only an original label cell can supply a v1 row's declared owner."""
    pending = {
        c["subject_id"]
        for c in order["clauses"]
        if c.get("kind") == "FACT"
        and c["statement_scope"] == "CURRENT_ORDER"
        and (c["template_id"] in _PROPERTIES or (c["template_id"] or "").startswith("mica."))
    }
    if not pending:
        return False
    catalog = set(order["context"]["catalog_function_ids"])
    names = {
        (a["layout_profile"], a["label"])
        for a in order["registry"]["aliases"]
        if a.get("location") is None and a["function_id"] in catalog
    }
    profiles = {d["document_id"]: d["layout_profile"] for d in order["source_documents"]}
    cells = {
        b["block_id"]: (profiles[b["document_id"]], b["raw_text"])
        for b in order["source_blocks"]
        if b["effective_status"] == "CURRENT"
        and b["formatting"]["header"] in {"Item", "Component", "Device"}
    }
    for claim in order["assertions"]:
        subject = claim["subject_id"]
        if subject not in pending or claim["statement_scope"] != "CURRENT_ORDER":
            continue
        source = cells.get(claim["source_block_ids"][0])
        if not source or source[1] != claim["value"]:
            continue
        if source in names or (
            source[1] in catalog and re.fullmatch(r"F-[A-Z0-9][A-Z0-9_-]*", source[1])
        ):
            pending.remove(subject)
    return bool(pending)


def _blocked_basis(clause, origin, projected, prior):
    """An earlier unresolved condition takes precedence even over a reserved value."""
    basis = "No supported source clause" if projected and reserved(projected[2]) else None
    if origin["property"] != "Control description":
        return basis
    block = clause["source_span"]["block_id"]
    span = clause["source_span"]["text_span"]
    unresolved, condition, last_end = prior.get(block, (False, None, 0))
    prefix = (origin["raw_text"][last_end : span["start"]] + "x").splitlines()[-1]
    indent = len(prefix.expandtabs()) - 1
    if unresolved or (condition is not None and indent > condition):
        basis = "An earlier clause may supply a condition for this action"
    prior[block] = (
        clause["disposition"] == "UNRESOLVED",
        indent if clause["kind"] == "BEHAVIOR" else None,
        span["end"],
    )
    return basis


def _claims(order, cells, *, enabled):
    """Distinguish native fields, free text and the projections that may enter a fact."""
    equal(order["context"].get("language_profile"), "mica-v1" if enabled else None, "Wrong profile")
    assertions = _indexed(order["assertions"], "assertion_id")
    claims = {a["assertion_id"] for a in cells.values()}
    requirements = {}
    lines = defaultdict(list)
    prior = {}
    for c in order["clauses"]:
        block = c["source_span"]["block_id"]
        span = c["source_span"]["text_span"]
        lines[block].append((span["start"], span["end"], c["raw_text"]))
        origin = cells[block]
        projected = _projection(origin, c["raw_text"], enabled)
        blocked_basis = _blocked_basis(c, origin, projected, prior) if enabled else None
        if blocked_basis is not None:
            projected = None
        expected_refs = [origin["assertion_id"]]
        if projected is not None:
            template, _, fields = projected
            expected_refs = []
            for field, value in fields.items():
                parts = [] if template in _PROPERTIES else [field]
                ref = _identifier("ASSERT", c["clause_id"], *parts)
                expected_refs.append(ref)
                require(ref in assertions and ref not in claims, "Repeated or missing projection")
                expected = dict(
                    origin,
                    assertion_id=ref,
                    property=field,
                    value=value,
                    value_state="KNOWN",
                    raw_text=c["raw_text"],
                )
                equal(assertions[ref], expected, "Unsupported native projection")
                claims.add(ref)
        request = verify_clause(
            order["order_snapshot_id"],
            c,
            origin,
            expected_refs,
            projected,
            enabled=enabled,
            blocked_basis=blocked_basis,
        )
        if request is not None:
            requirements[request["requirement_id"]] = request
    equal(lines, _native_lines(cells), "Changed native clause or span")
    equal(
        _indexed(order["requirements"], "requirement_id"),
        requirements,
        "Different native requirement",
    )
    equal(sorted(claims), sorted(assertions), "Unbound assertion")
    return assertions


def _agreement(claims):
    """A missing cell supplies no vote. Compare typed states, including nested scalars."""
    distinct = {
        encode([a["value_state"], a["value"]]): (a["value_state"], a["value"])
        for a in claims
        if a["value_state"] != "MISSING"
    }
    if not distinct:
        return "MISSING", None
    if len(distinct) > 1:
        return "CONFLICT", None
    return next(iter(distinct.values()))


_SCALARS = {
    "Current connection": "binding",
    "Mechanism": "mechanism",
    "Preferred lens": "lens",
    "Reset on CLEAR": "resets_on_clear",
    "Socket": "socket",
}


def competing_values(assertions):
    fields = defaultdict(set)
    for claim in assertions:
        prop = claim["property"]
        if (
            prop in _SCALARS
            and claim["statement_scope"] == "CURRENT_ORDER"
            and claim["value_state"] == "KNOWN"
        ):
            fields[prop].add(encode(claim["value"]))
    return any(len(v) > 1 for v in fields.values())


def _shared_targets(assertions, groups):
    """A v1 raw conflict can be answered through its exact typed cell projections."""
    for device, field in list(groups):
        target = device, _SCALARS.get(field)
        if target not in groups:
            continue
        raw = [assertions[ref] for ref in groups[device, field]]
        blanks = [item["assertion_id"] for item in raw if item["value_state"] == "MISSING"]
        if not (blanks and field in {"Current connection", "Mechanism"}) and not competing_values(
            raw
        ):
            continue

        def signature(item):
            return encode([item["source_block_ids"], item["value"]])

        available = {signature(assertions[ref]) for ref in groups[target]}
        if all(
            item["value_state"] == "MISSING"
            or item["value_state"] == "KNOWN"
            and signature(item) in available
            for item in raw
        ):
            groups[target].extend(blanks)
            del groups[device, field]


def _bindings(order, cells, representatives):
    assertions = _claims(order, cells, enabled=True)
    reserved = {a["assertion_id"] for a in cells.values()}
    snapshot = order["order_snapshot_id"]
    conflicts = {}
    groups = defaultdict(list)
    for ref, a in assertions.items():
        field = a["property"]
        if ref in reserved and field in _NON_FACT_FIELDS:
            continue
        if a["statement_scope"] == "CURRENT_ORDER":
            subject = a["subject_id"]
            groups[representatives.get(subject, subject), field].append(ref)
    if order["context"].get("link_policy") == "order-link-v9":
        _shared_targets(assertions, groups)
    for fact in order["facts"]:
        group = fact["subject_id"], fact["property"]
        require(group in groups, "Unexpected or repeated fact")
        refs = groups.pop(group)
        state, value = _agreement(assertions[ref] for ref in refs)
        expected = dict(
            fact_id=_identifier("FACT", snapshot, *group),
            order_snapshot_id=snapshot,
            subject_id=group[0],
            property=group[1],
            assertion_ids=sorted(refs),
            value_state=state,
            value=value,
            resolution_method="CURRENT_ASSERTION_AGREEMENT",
            review_state="UNREVIEWED",
        )
        equal(fact, expected, "Wrong fact inputs or typed agreement")
        if state == "CONFLICT":
            conflicts[fact["fact_id"]] = set(refs) | {
                b for ref in refs for b in assertions[ref]["source_block_ids"]
            }
    require(not groups, "Missing native fact")
    return assertions, conflicts


def _contrary(order, assertions):
    # A dispute is narrowed by its most precise citations. An applicability
    # dispute does not contest the behavior mentioned as a reason for demand.
    disputed = {d["function_id"] for d in order["root_demands"] if d["resolution"] == "CONFLICT"}
    clauses = _indexed(order["clauses"], "clause_id")
    result = set()
    for issue in order["issues"]:
        if issue["code"] != "SOURCE_CONFLICT":
            continue
        refs = set(issue["evidence_ids"])
        for i in issue["evidence_ids"]:
            if i in clauses:
                c = clauses[i]
                refs.difference_update(c["assertion_ids"], [c["source_span"]["block_id"]])
                if issue["resolution_target"] in disputed and c["kind"] == "BEHAVIOR":
                    refs.discard(i)
            elif i in assertions:
                refs.difference_update(assertions[i]["source_block_ids"])
        result.update(refs)
    return result


def _role(c, primary, disputed, uncertain):
    if c["statement_scope"] != "CURRENT_ORDER":
        return "REFERENCE"
    if disputed.intersection([c["clause_id"], c["source_span"]["block_id"], *c["assertion_ids"]]):
        return "CONTRARY"
    if uncertain or c["disposition"] == "UNRESOLVED":
        return "UNRESOLVED"
    if primary["value_state"] == "MISSING":
        return "MISSING"
    return "SUPPORT" if c["disposition"] == "PARSED" else "REFERENCE"


def _questions(owner, order, knowledge, expected, uncertain):
    """Each open question needs a source issue, an open root or a required operand."""
    questions = {q["question"] for q in expected["clarifications"]}
    for root in order["root_demands"]:
        if root["function_id"] == owner:
            questions.update(root["unresolved_questions"])
    codes = {
        name.rsplit("/", 1)[-1]
        for revision in knowledge["config_revisions"]
        if revision["function_id"] == owner
        for name in revision["attributes"]
    }
    available = {
        (f["subject_id"], f["property"])
        for f in expected["facts"]
        if f["value_state"] in {"KNOWN", "NOT_APPLICABLE"}
    }
    devices = [i["instance_id"] for i in expected["instances"] if i["function_id"] == owner]
    for definition in knowledge["contents"]["attributes"]["definitions"]:
        code = definition["attribute_code"]
        if code not in codes or definition["decision_role"] != "REQUIRED_CONDITION":
            continue
        for device in devices or [None]:
            if device in uncertain or (device, code) not in available:
                questions.add(
                    f"Confirm {code} for {owner} {device or '(unmapped device)'} "
                    f"(see {definition['order_evidence_hints']})."
                )
    return sorted(questions)


def _context_sources(
    order,
    context,
    subjects,
    links,
    excerpts,
    sources,
    assertions,
    blocks,
    owner,
    knowledge,
    uncertain,
):
    """Exact closure from excerpt, fact, requirement and link references."""
    requirement_ids = {e["clause"]["requirement_id"] for e in excerpts}
    requirements = [r for r in order["requirements"] if r["requirement_id"] in requirement_ids]
    facts = [f for f in order["facts"] if f["subject_id"] in subjects]
    refs = {i for f in facts for i in f["assertion_ids"]}
    refs.update(i for r in requirements for i in r["source_assertion_ids"])
    refs.update(i for e in excerpts for i in e["clause"]["assertion_ids"])
    bids = {e["clause"]["source_span"]["block_id"] for e in excerpts}
    bids.update(b for ref in refs for b in assertions[ref]["source_block_ids"])
    bids.update(b for edge in links for b in edge["evidence_ids"] if b in blocks)
    # Disputes were independently checked against native applicability and joins.
    # The opposing cell is shown even when the requirement belongs to another owner.
    for issue in order["issues"]:
        if issue["code"] == "SOURCE_CONFLICT" and issue["resolution_target"] == owner:
            bids.update(blocks.keys() & set(issue["evidence_ids"]))
    docs = {blocks[b]["document_id"] for b in bids}
    expected = {
        "facts": facts,
        "links": links,
        "instances": [i for i in order["instances"] if i["instance_id"] in subjects],
        "requirements": requirements,
        "assertions": [assertions[i] for i in sorted(refs)],
        "source_blocks": [blocks[i] for i in sorted(bids)],
        "source_documents": sorted(
            (d for d in order["source_documents"] if d["document_id"] in docs),
            key=lambda d: d["document_id"],
        ),
        "identity_sources": sorted({ref for s in subjects for ref in sources[s]}),
        "excerpts": sorted(excerpts, key=lambda e: e["clause"]["clause_id"]),
    }
    # Bind the local issues to the same verified evidence as the excerpts.
    scope = refs | bids | requirement_ids | subjects | {owner}
    scope.update(e["clause"]["clause_id"] for e in excerpts)
    scope.update(f["fact_id"] for f in facts)
    expected["issues"] = [
        i
        for i in order["issues"]
        if i["resolution_target"] in scope
        or not scope.isdisjoint(i["evidence_ids"])
        or i["code"] == "PARSE_INCOMPLETE"
        and i["scope"] in docs
    ]
    relevant = {i["issue_id"] for i in expected["issues"]}
    expected["clarifications"] = [
        q for q in order.get("clarifications", []) if q["issue_id"] in relevant
    ]
    expected["unresolved_items"] = [i for i in order["unresolved_items"] if i in relevant]
    expected["unanswered_questions"] = _questions(owner, order, knowledge, expected, uncertain)
    for field, values in expected.items():
        equal(context.get(field, []), values, f"Incomplete or foreign packet {field}")


def verify(receipt, rows, representatives, lineages, owners, sources, uncertain):
    """Audit the projections of recorded row identities, without choosing any links."""
    source = receipt["source"]
    order = source["order"]
    cells = _cells(receipt)
    blocks = _indexed(order["source_blocks"], "block_id")
    assertions, conflicts = _bindings(order, cells, representatives)
    entities = {row: representatives.get(row, row) for row in rows}
    instances = _indexed(order["instances"], "instance_id")
    by_row, layouts, ambiguous, origins = verify_links(order, cells, entities)
    applicability, covered = verify_demands(
        order, cells, entities, by_row, layouts, ambiguous, origins
    )
    verify_source_issues(source, entities, cells, covered, conflicts | applicability, ambiguous)
    disputed = _contrary(order, assertions)
    assemblies = set()
    for owner, packet in source["preparation"]["packets"].items():
        demand = {
            r
            for d in order.get("demand_evidence", [])
            if d["function_id"] == owner
            for r in d["evidence_ids"]
        }
        subjects = {i for i, item in instances.items() if item["function_id"] == owner}
        subjects.update(
            entities[row]
            for row, group in rows.items()
            if owner in owners[row]
            or any(
                c["clause_id"] in demand or c["source_span"]["block_id"] in demand for c in group
            )
        )
        selected = {row for row in rows if entities[row] in subjects}
        links = [
            edge
            for edge in order["links"]
            if edge["source_entity_id"] in selected or edge["target_entity_id"] in selected
        ]
        competing = {
            endpoint
            for edge in links
            if edge["disposition"] == "UNCERTAIN"
            for endpoint in (edge["source_entity_id"], edge["target_entity_id"])
        } - selected
        excerpts = []
        logic = set()
        for row in selected | competing:
            entity = entities[row]
            for c in rows[row]:
                if c["function_id"] not in (None, owner):
                    continue
                if c["requirement_id"] and (
                    row in competing
                    or (c["function_id"] or instances[entity]["function_id"]) != owner
                ):
                    continue
                bid = c["source_span"]["block_id"]
                role = _role(c, cells[bid], disputed, row in competing or entity in uncertain)
                lineage = key([lineages[row], c["statement_scope"], c["raw_text"]])
                excerpts.append(dict(clause=c, lineage_id=lineage, role=role))
                if cells[bid]["property"] == "Item":
                    logic.add("logic/logic/" + blocks[bid]["locator"]["cells"][0])
        _context_sources(
            order,
            packet["context"],
            subjects,
            links,
            excerpts,
            sources,
            assertions,
            blocks,
            owner,
            source["knowledge"],
            uncertain,
        )
        # A connection belongs to the assigned participant. Its current pin row
        # and the participant's logic labels need not denote the same device.
        for obligation in packet["obligations"]:
            equal(obligation["function_id"], owner, "Foreign assembly allocation")
            for ref in obligation["source_assertion_ids"]:
                require(ref in assertions, "Unknown assembly source")
                claim = assertions[ref]
                require(claim["statement_scope"] == "CURRENT_ORDER", "Noncurrent assembly source")
                loc = blocks[claim["source_block_ids"][0]]["locator"]
                if loc["sheet"] == "pins":
                    left = "pins/pins/A" + loc["cells"][0][1:]
                    assemblies.update((left, right) for right in logic)
    equal(receipt["observed"]["assemblies"], sorted(assemblies), "Unbound assembly observation")
