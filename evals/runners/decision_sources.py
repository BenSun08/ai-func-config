"""Read Mica decision tables independently of the application's order snapshot."""

from contextlib import closing
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from evals.runners.records import _indexed, equal, require
from evals.runners.references import digest, read_json

_HEADERS = {
    "Decision": ("Revision", "Order", "Knowledge", "Scope", "Root demand", "Active rules"),
    "Selections": ("Parent revision", "Function", "Historical selection"),
    "Submission": ("Submission revision", "Function", "Submitted revision"),
}
_ORDINARY = {"logic", "pins", "switches", "trim"}


def _rows(sheet, revision):
    """Keep positional rows, including repeated owners and identical choices."""
    require(
        sheet.sheet_state == "visible"
        and not sheet.merged_cells.ranges
        and not any(d.hidden for d in sheet.row_dimensions.values())
        and not any(d.hidden for d in sheet.column_dimensions.values()),
        "Unsupported decision layout",
    )
    header, *rows = sheet.values
    equal(header, _HEADERS[sheet.title], "Unexpected decision columns")
    require(rows and all(r[0] == revision for r in rows), "Missing or mixed decision revisions")
    for row in sheet:
        require(
            all(
                c.data_type == "s" and c.value.strip() and not c.comment and not c.hyperlink
                for c in row
            ),
            "Expected literal decision cells",
        )
    return rows


def _table(book, entry):
    role, revision = entry["role"], entry["business_revision"]
    order = knowledge = demand = None
    rules = []
    if role == "parent-decision":
        equal(sorted(book.sheetnames), ["Decision", "Selections"], "Unexpected parent sheets")
        [(_, order, knowledge, scope, demand, raw)] = _rows(book["Decision"], revision)
        equal([scope, entry.get("scope")], ["HISTORICAL_REFERENCE"] * 2, "Wrong parent scope")
        rules = read_json(raw.encode())
        require(
            isinstance(rules, list) and all(type(r) is str and r.strip() for r in rules),
            "Expected parent rule IDs",
        )
        name = "Selections"
    else:
        equal(book.sheetnames, ["Submission"], "Unexpected submission sheets")
        name, scope = "Submission", "SUBMITTED"
    rows = _rows(book[name], revision)
    return dict(
        document=role,
        scope=scope,
        sheet=name,
        rows=[dict(function_id=f, config_revision_id=c) for _, f, c in rows],
        parent_order=order,
        parent_knowledge=knowledge,
        parent_demand=demand,
        parent_rules=rules,
    )


def read_sources(folder, files, documents):
    """Bind each manifest revision to its native title or decision rows."""
    entries = _indexed([f for f in files if f["path"] in documents], "role")
    equal(sorted(f["path"] for f in entries.values()), sorted(documents), "Missing workbooks")
    revisions = {e["business_revision"] for role, e in entries.items() if role in _ORDINARY}
    require(len(revisions) == 1, "Missing or mixed order revisions")
    sources, tables = {}, []
    for role, entry in sorted(entries.items()):
        path, revision = Path(entry["path"]), entry["business_revision"]
        require(
            role in _ORDINARY | {"submission", "parent-decision"}
            and len(path.parts) == 3
            and path.parts[0] == "orders"
            and path.parts[1] != ".."
            and path.name == role + ".xlsx",
            "Unexpected order member",
        )
        data = (folder / path).read_bytes()
        sha = documents[entry["path"]]
        equal([digest(data), entry["sha256"]], [sha, sha], "Changed order bytes")
        sources[role] = dict(
            role=role,
            original_path=path.name,
            byte_hash="sha256:" + sha,
            business_revision=revision,
            layout_profile=entry["layout_profile"],
        )
        with closing(load_workbook(BytesIO(data), data_only=False, keep_links=False)) as book:
            if role in _ORDINARY:
                equal(book[role]["A1"].value, f"{revision}  ·  {role}", "Wrong workbook title")
            else:
                require(entry.get("order_id") in revisions, "Wrong decision owner")
                tables.append(_table(book, entry))
    return dict(documents=sources, tables=tables)


def verify_sources(pins, receipt):
    """Check the original rows before internal document IDs and snapshots are reconciled."""
    order = receipt["source"]["order"]
    tables = order["context"].get("selection_sources", [])
    docs = _indexed([*order["source_documents"], *(t["document"] for t in tables)], "role")
    expected = pins["sources"]
    equal(sorted(docs), sorted(expected["documents"]), "Native workbook inventory changed")
    for role, doc in docs.items():
        # native_evidence verifies document_id and the derived order snapshot.
        equal(
            {k: v for k, v in doc.items() if k != "document_id"},
            dict(
                expected["documents"][role],
                parser_version=pins["components"]["parser"],
                schema_version="1.0",
            ),
            "Native document metadata changed",
        )
    equal(
        [dict(t, document=t["document"]["role"]) for t in tables],
        expected["tables"],
        "Native decision rows or metadata changed",
    )
