"""Reopen an approved Mica workbook and check the five sheets against the HTTP records."""

from collections import defaultdict
from datetime import UTC, datetime
from io import BytesIO
from zipfile import ZipFile

from openpyxl import load_workbook

from busconfig.domain.serialization import canonical_hash
from busconfig.export.columns import SHEETS
from scripts.demo_api import Api, digest, identity, require, require_fields


def read_tables(data, order, revision):
    # Only the small, fixed synthetic demonstration is in scope.
    with ZipFile(BytesIO(data)) as package:
        files = package.infolist()
        require(
            len(files) <= 64 and sum(item.file_size for item in files) <= 16 * 1024**2,
            "oversized workbook",
        )
        require(len({item.filename for item in files}) == len(files), "duplicate workbook part")
    book = load_workbook(BytesIO(data), read_only=True, keep_links=False)
    tables, hashes = {}, {}
    try:
        require(book.sheetnames == [sheet.title for sheet in SHEETS], "wrong workbook sheets")
        for spec in SHEETS:
            sheet = book[spec.title]
            require(
                sheet.sheet_state == "visible"
                and sheet.max_column == len(spec.keys)
                and 5 <= sheet.max_row <= 2000,
                "invalid worksheet dimensions",
            )
            rows = []
            for row in sheet:
                require(
                    all(cell.data_type not in ("f", "e") for cell in row),
                    "unexpected formula or error in workbook",
                )
                rows.append(tuple(cell.value for cell in row))
            require(
                rows[0][0] == "APPROVED"
                and rows[1][0] == f"{order}   /   G1"
                and rows[1][2] == "Revision   ·   " + revision,
                "wrong workbook banner",
            )
            require(rows[4] == spec.keys, "wrong workbook fields")
            tables[spec.title] = [dict(zip(spec.keys, row, strict=True)) for row in rows[5:]]
            hashes[spec.title] = canonical_hash(rows)
    finally:
        book.close()
    return tables, hashes


def check_manifest(rows, decision, knowledge, version):
    values = defaultdict(dict)
    for row in rows:
        section = values[row["section"]]
        require(row["key"] not in section, "duplicate Run Manifest key")
        section[row["key"]] = row["value"]
    receipt = decision["approval"]
    require_fields(values["Export"], label="APPROVED", scope="CURRENT", workbook_version=version)
    require_fields(
        values["Order"],
        order_id=decision["order_id"],
        input_generation=1,
        order_snapshot_id=decision["order_snapshot_id"],
    )
    require_fields(
        values["Decision"],
        decision_revision_id=decision["decision_revision_id"],
        parent_revision_id=decision["parent_revision_id"],
        actor="reviewer",
        action="REPLACE",
        payload_hash=decision["payload_hash"],
        selected_count=1,
        required_count=1,
        issue_count=0,
        unresolved_count=0,
        coverage_count=1,
    )
    require_fields(
        values["Validation"],
        validation_hash=decision["validation_hash"],
        report_id=decision["report"]["report_id"],
        approval_eligible=True,
    )
    require_fields(
        values["Approval"],
        reviewer=receipt["reviewer"],
        approved_at=datetime.fromisoformat(receipt["timestamp"]).astimezone(UTC).isoformat(),
        signed_payload_hash=receipt["payload_hash"],
        signed_validation_hash=receipt["validation_hash"],
    )
    require_fields(values["Knowledge"], knowledge_snapshot_id=knowledge["snapshot_id"])
    require_fields(values["Run"], discovery_policy="function", model_profile="NO_WORKFLOW_RECORD")
    sections = [fields for name, fields in values.items() if name.startswith("Document ")]
    documents = decision["documents"] + knowledge["documents"]
    require(len(sections) == len(documents) == 6, "wrong document count")
    for fields, doc in zip(sections, documents, strict=True):
        require_fields(
            fields,
            document_id=doc["document_id"],
            byte_hash=doc["byte_hash"],
            original_filename=doc["original_path"],
            business_revision=doc["business_revision"],
            parser_version=doc["parser_version"],
            layout_profile=doc["layout_profile"],
        )


def check_results(tables, decision, knowledge):
    choice = decision["selections"]["F-TAG"]
    expected = sorted(
        (r["function_id"], r["config_revision_id"]) for r in knowledge["configurations"]
    )
    rows = tables["Configuration Results"]
    require(len({cid for _, cid in expected}) == len(expected), "duplicate catalog revision")
    selected_rows = [
        (r["function_id"], r["config_revision_id"]) for r in rows if r["selected"] is True
    ]
    require(selected_rows == [("F-TAG", choice)], "duplicate or incorrect selected rows")
    require(
        sorted((r["function_id"], r["config_revision_id"]) for r in rows) == expected,
        "wrong workbook catalog or duplicate configuration",
    )
    for row in rows:
        tag = row["function_id"] == "F-TAG"
        option = row["config_revision_id"]
        selected = tag and option == choice
        status = "OUT_OF_SCOPE"
        if tag:
            status = (
                "SELECTED" if selected else ("FAILED_CHECK" if option == "INK.1" else "NOT_CHOSEN")
            )
        require_fields(
            row,
            selected=selected,
            candidate_status=status,
            selection_state="SELECTED" if selected else "NOT_SELECTED",
            demand_state="REQUIRED" if tag else "NOT_REQUIRED",
        )
    require(not tables["Open Issues"], "unexpected open issue on approved order")
    coverage = tables["Coverage"]
    require(len(coverage) == 1, "unexpected requirement count")
    require_fields(
        coverage[0],
        coverage_state="VERIFIED",
        function_id="F-TAG",
        covered_revisions=choice,
        config_revision_ids=choice,
    )
    evidence = tables["Match Evidence"]
    require(
        any(
            r["entry_kind"] == "HUMAN"
            and r["actor"] == "reviewer"
            and r["config_revision_id"] == choice
            and r["version"] == decision["parent_revision_id"]
            for r in evidence
        ),
        "missing reviewed selection",
    )
    documents = {d["role"]: d["document_id"] for d in decision["documents"]}
    for target, role, cell in (("socket", "trim", "C4"), ("while_enabled", "logic", "B4")):
        locator = f"{role}!{cell} "
        require(
            any(
                r["entry_kind"] == "SOURCE"
                and r["document_id"] == documents[role]
                and r["scope"] == "CURRENT"
                and r["source_locator"].startswith(locator)
                for r in evidence
            ),
            "missing native order evidence",
        )
        require(
            any(
                r["entry_kind"] == "CHECK"
                and r["scope"] == "VALIDATION"
                and r["target"] == target
                and r["config_revision_id"] == choice
                and r["method"] == "EXACT_FIELD"
                and r["outcome"] == "PASS"
                and locator in r["source_locator"]
                for r in evidence
            ),
            "missing verified comparison",
        )


def download(api: Api, decision, knowledge, *, previous=None):
    """A fresh job may differ in ZIP bytes. Verify each file against its own signed decision."""
    revision = identity(decision["decision_revision_id"])
    binding = dict(
        payload_hash=decision["payload_hash"], validation_hash=decision["validation_hash"]
    )
    if previous is None:
        job = api.post(
            f"/decisions/{revision}/exports",
            dict(**binding, expected_generation=1, kind="APPROVED", scope="CURRENT"),
            202,
        )
        require_fields(job, status="QUEUED")
        path = "/exports/" + identity(job["export_id"])
        result = api.wait(path, "READY")
    else:
        # Do not wait for or resubmit a lost original job on the restored target.
        job = previous
        path = "/exports/" + identity(job["export_id"])
        result = api.get(path)
    require_fields(
        result,
        **binding,
        export_id=job["export_id"],
        status="READY",
        order_id=decision["order_id"],
        decision_revision_id=revision,
        knowledge_snapshot_id=knowledge["snapshot_id"],
        input_generation=1,
        current=True,
        kind="APPROVED",
        scope="CURRENT",
        error_code=None,
    )
    data = api.request("GET", path + "?download=true", download=True)
    file_hash = digest(data)
    manifest = dict(
        **binding,
        schema_version="1.0",
        decision_revision_id=revision,
        label="APPROVED",
        file_hash=file_hash,
        destination="objects/" + file_hash.removeprefix("sha256:"),
    )
    require_fields(
        result, file_hash=file_hash, manifest=manifest, manifest_hash=canonical_hash(manifest)
    )
    if previous is not None:
        require_fields(
            previous, manifest_hash=result["manifest_hash"], manifest=manifest, file_hash=file_hash
        )
    tables, sheets = read_tables(data, decision["order_id"], revision)
    check_manifest(tables["Run Manifest"], decision, knowledge, result["version"])
    check_results(tables, decision, knowledge)
    record = dict(
        export_id=result["export_id"],
        manifest_hash=result["manifest_hash"],
        manifest=manifest,
        file_hash=file_hash,
        workbook_version=result["version"],
        sheet_hashes=sheets,
        workbook_semantic_hash=canonical_hash(sheets),
    )
    if previous is not None:
        require_fields(previous, **record)
    return record, data
