"""Check Mica source observations before grading, without interpreting the language.

The release uses the four visible XLSX layouts below. A parsed cell and a
normalized assertion can have the same text, origin and native block. Their
identities and purposes are distinct.
"""

from collections import defaultdict

from evals.runners.records import _identifier, _indexed, equal, key, require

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
        [meta["header"], meta["statement_scope"], meta["scope_text"], meta["row_hidden"]],
        [field, scope, scope, False],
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


def parse_receipts(audit):
    """Check the common input before trusting either interpretation's totals."""
    order = audit["source"]["order"]
    primary = _cells(audit)
    for parsed in audit["native_receipts"]:
        document = parsed["document"]["document_id"]
        blocks = [b for b in order["source_blocks"] if b["document_id"] == document]
        equal(parsed["source_blocks"], blocks, "Native blocks assigned to another document")
        equal(
            parsed["assertions"],
            [primary[b["block_id"]] for b in blocks],
            "Common receipt must contain only the original cell assertions",
        )
    for name, arm in audit["normalization"].items():
        contents = arm["contents"]
        equal([contents["facts"], contents["instances"]], [[], []], "Already linked interpretation")
        if name == "without":
            # The ordinary SET grammar survives the switch. All other disabled
            # clauses, including unresolved Mica phrases, cite the literal cell.
            for c in contents["clauses"]:
                if c["template_id"] in _PROPERTIES:
                    expected = _identifier("ASSERT", c["clause_id"])
                else:
                    expected = primary[c["source_span"]["block_id"]]["assertion_id"]
                equal(c["assertion_ids"], [expected], "Projected value in disabled control")
                if c["template_id"] in {None, "native-field-v1"}:
                    equal([c["function_id"], c["baseline_id"]], [None, None], "Unbound owner")


def _bindings(order, cells, representatives):
    """Distinguish native fields, free text and the projections that may enter a fact."""
    assertions = _indexed(order["assertions"], "assertion_id")
    claims = {a["assertion_id"] for a in cells.values()}
    reserved = set(claims)
    linked = _indexed(order["requirements"], "requirement_id")
    consumed = []
    for c in order["clauses"]:
        block = c["source_span"]["block_id"]
        origin = cells[block]
        equal(
            [c["subject_id"], c["statement_scope"]],
            [origin["subject_id"], origin["statement_scope"]],
            "Unbound clause subject or scope",
        )
        refs = c["assertion_ids"]
        template = c["template_id"] or ""
        ordinary = template in _PROPERTIES
        projected = ordinary or (template.startswith("mica.") and c["kind"] in {"FACT", "BEHAVIOR"})
        if projected:
            require(
                refs and c["statement_scope"] == "CURRENT_ORDER" and c["disposition"] == "PARSED",
                "Unusable projection",
            )
            for ref in refs:
                require(ref in assertions and ref not in claims, "Repeated or missing projection")
                a = assertions[ref]
                parts = [c["clause_id"]] if ordinary else [c["clause_id"], a["property"]]
                expected = dict(
                    origin,
                    assertion_id=_identifier("ASSERT", *parts),
                    property=a["property"],
                    value=a["value"],
                    value_state="KNOWN",
                    raw_text=c["raw_text"],
                )
                require(a["value"] is not None, "Missing projection value")
                equal(a, expected, "Projection does not cite its native clause")
                claims.add(ref)
        else:
            equal(refs, [origin["assertion_id"]], "Incorrect native reference")
        if rid := c["requirement_id"]:
            require(
                rid in linked and rid == _identifier("REQ", c["clause_id"]), "Wrong requirement"
            )
            req = linked[rid]
            equal(req["scope"], c["subject_id"], "Wrong requirement subject")
            equal(sorted(req["source_assertion_ids"]), sorted(refs), "Changed requirement sources")
            consumed.append(rid)
    equal(sorted(consumed), sorted(linked), "Unbound requirement")
    equal(sorted(claims), sorted(assertions), "Unbound assertion")
    # The agreement value is a domain decision. Check the input inventory
    # independently so an omitted or noncurrent claim cannot change the metric.
    groups = defaultdict(list)
    for ref, a in assertions.items():
        field = a["property"]
        if ref in reserved and field in _NON_FACT_FIELDS:
            continue
        if a["statement_scope"] == "CURRENT_ORDER":
            subject = a["subject_id"]
            groups[representatives.get(subject, subject), field].append(ref)
    for fact in order["facts"]:
        group = fact["subject_id"], fact["property"]
        equal(
            fact["fact_id"], _identifier("FACT", order["order_snapshot_id"], *group), "Wrong fact"
        )
        require(group in groups, "Unexpected or repeated fact")
        equal(sorted(fact["assertion_ids"]), sorted(groups.pop(group)), "Wrong fact inputs")
    require(not groups, "Missing native fact")
    return assertions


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


def _context_sources(order, context, subjects, links, excerpts, sources, assertions, blocks):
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
    for field, values in expected.items():
        equal(context.get(field, []), values, f"Incomplete or foreign packet {field}")


def verify(receipt, rows, representatives, lineages, owners, sources, uncertain):
    """Audit the projections of recorded row identities, without choosing any links."""
    source = receipt["source"]
    order = source["order"]
    cells = _cells(receipt)
    blocks = _indexed(order["source_blocks"], "block_id")
    assertions = _bindings(order, cells, representatives)
    disputed = _contrary(order, assertions)
    entities = {row: representatives.get(row, row) for row in rows}
    instances = _indexed(order["instances"], "instance_id")
    equal(sorted(set(entities.values())), sorted(instances), "Changed instance inventory")
    for edge in order["links"]:
        pair = edge["source_entity_id"], edge["target_entity_id"]
        require(pair[0] < pair[1] and all(i in rows for i in pair), "Invalid link endpoints")
        equal(edge["link_id"], _identifier("LINK", order["order_snapshot_id"], *pair), "Wrong link")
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
            order, packet["context"], subjects, links, excerpts, sources, assertions, blocks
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
