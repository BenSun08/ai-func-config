"""Inspect actual saved XML, independent of the runtime exporter and openpyxl."""

import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SHEETS = ["Configuration Results", "Match Evidence", "Open Issues", "Coverage", "Run Manifest"]
X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def value(cell):
    raw = cell.findtext(X + "v")
    kind = cell.get("t", "n")
    if kind == "b":
        assert raw in ("0", "1")
        return raw == "1"
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(X + "t"))
    assert kind == "n" and (raw is None or re.fullmatch(r"-?\d+", raw)), (kind, raw)
    return int(raw) if raw else None


def inspect_xlsx(
    file, label, revision, selected, payload_hash, validation_hash, configurations, approval=None
):
    assert label in {"DRAFT", "APPROVED"}
    banner = "DRAFT — UNRESOLVED" if label == "DRAFT" else "APPROVED"
    tables = {}
    with ZipFile(file) as z:
        assert z.testzip() is None and len(set(z.namelist())) == len(z.namelist())
        assert not any(
            name.startswith("xl/externalLinks") or name.endswith(".bin") for name in z.namelist()
        )
        for name in z.namelist():
            if name.endswith(".rels"):
                assert all(i.get("TargetMode") != "External" for i in ET.fromstring(z.read(name)))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        assert [i.get("name") for i in wb.find(X + "sheets")] == SHEETS
        assert all(i.get("state", "visible") == "visible" for i in wb.find(X + "sheets"))
        for index, name in enumerate(SHEETS, 1):
            ws = ET.fromstring(z.read(f"xl/worksheets/sheet{index}.xml"))
            assert not list(ws.iter(X + "f"))
            assert ws.find(X + "autoFilter") is not None
            pane = ws.find(".//" + X + "pane")
            assert pane is not None and pane.get("state") == "frozen" and pane.get("ySplit") == "5"
            assert not any(i.get("hidden") == "1" for i in ws.iter(X + "col"))
            rows = []
            for rr in ws.find(X + "sheetData"):
                assert rr.get("hidden") != "1"
                entries = {
                    re.sub(r"\d+", "", c.attrib["r"]): value(c) for c in rr if c.tag == X + "c"
                }
                assert int(rr.get("r")) == len(rows) + 1
                rows.append(entries)
            assert rows[0]["A"] == banner and revision in " ".join(str(v) for v in rows[1].values())
            hdr = rows[4]
            assert len(set(hdr.values())) == len(hdr)
            tables[name] = [{heading: r.get(col) for col, heading in hdr.items()} for r in rows[5:]]
    results = tables[SHEETS[0]]
    assert Counter((r["function_id"], r["config_revision_id"]) for r in results) == Counter(
        map(tuple, configurations)
    )
    assert all(type(r["selected"]) is bool for r in results)
    active = [(r["function_id"], r["config_revision_id"]) for r in results if r["selected"]]
    assert (
        all(n <= 1 for n in Counter(fid for fid, _ in active).values()) and dict(active) == selected
    )
    assert all(
        (r["selection_state"] == "SELECTED")
        == r["selected"]
        == (r["candidate_status"] == "SELECTED")
        for r in results
    )
    manifest = json.dumps(tables["Run Manifest"], ensure_ascii=False)
    assert all(d in manifest for d in (revision, payload_hash, validation_hash))
    if approval:
        assert (
            approval["validation_hash"] == validation_hash
            and approval["payload_hash"] == payload_hash
        )
        assert approval["reviewer"] in manifest and approval["timestamp"] in manifest
    return tables


BASE = Path("tests/fixtures/exports")


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def check_native_evidence(tables):
    files = [r["value"] for r in tables["Run Manifest"] if r["key"] == "original_filename"]
    assert len(files) == 6 and {"合成记录 · trim.xlsx", "合成记录 · logic.xlsx"} <= set(files)
    assert all("/" not in name and "\\" not in name for name in files)
    issues = {r["issue_key"]: r["issue_id"] for r in tables["Open Issues"]}
    assert len(issues) == len(tables["Open Issues"])
    entries = [r for r in tables["Match Evidence"] if r["evidence_key"]]
    index = {r["evidence_key"]: r["record_id"] for r in entries}
    assert len(index) == len(entries) == len(set(index.values()))
    for row in tables["Configuration Results"]:
        if row["function_id"] != "F-TAG":
            continue
        keys = (row["issue_keys"] or "").splitlines()
        assert set(keys) == set(issues)
        assert [issues[k] for k in keys] == (row["issue_ids"] or "").splitlines()
        cid = row["config_revision_id"]
        assert cid in [index[k] for k in row["evidence_keys"].split()]
        assert "/word/document.xml" in row["source_locator"]
        checks = [
            r for r in entries if r["entry_kind"] == "CHECK" and r["config_revision_id"] == cid
        ]
        assert {r["target"] for r in checks} == {"socket", "while_enabled"}
        for check in checks:
            assert check["evidence_key"] in row["evidence_keys"].split()
            if check["target"] == "socket":
                assert "trim!C4 " in check["source_locator"]
                assert check["order_value"] == '"chalk"'
                assert check["outcome"] == ("FAIL" if cid == "INK.1" else "PASS")
            else:
                assert "logic!B4 " in check["source_locator"]
                assert check["outcome"] == "PASS"


def test_workbook_examples_match_the_approved_revision():
    archive = json.loads((BASE / "reload.json").read_text(encoding="utf-8"))
    assert len(archive["catalog"]) == 13
    assert set(archive["examples"]) == {"draft", "approved"}
    signed = archive["examples"]["approved"]["manifest"]["decision_revision_id"]
    for name, expected in (("draft", {}), ("approved", {"F-TAG": "INK.2"})):
        example = archive["examples"][name]
        manifest = example["manifest"]
        verify = example["reload"]
        path = BASE / (name + ".xlsx")
        assert example["file"] == path.name
        assert example["manifest_hash"] == digest(
            json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        )
        assert manifest["file_hash"] == digest(path.read_bytes())
        assert manifest["destination"] == "objects/" + manifest["file_hash"][7:]
        assert manifest["label"] == name.upper()
        assert example["selected"] == expected
        tables = inspect_xlsx(
            path,
            manifest["label"],
            manifest["decision_revision_id"],
            expected,
            manifest["payload_hash"],
            manifest["validation_hash"],
            archive["catalog"],
            example["approval"],
        )
        meta = {
            r["key"]: r["value"]
            for r in tables["Run Manifest"]
            if not r["section"].startswith("Document ")
        }
        assert all(type(meta[key]) is type(v) and meta[key] == v for key, v in verify.items())
        check_native_evidence(tables)
        assert meta["knowledge_snapshot_id"] == archive["knowledge_snapshot_id"]
        assert meta["selected_count"] == len(expected)
        assert meta["required_count"] == 1
        assert meta["coverage_count"] == len(tables["Coverage"]) == 1
        assert meta["issue_count"] == len(tables["Open Issues"])
        assert meta["unresolved_count"] == 1 - len(expected)
        keys = {
            r["evidence_key"]: r["record_id"] for r in tables["Match Evidence"] if r["evidence_key"]
        }
        assert len(keys) > 100 and len(keys) == len(set(keys.values()))
        for rows in tables.values():
            for row in rows:
                for key in ("evidence_keys", "demand_keys"):
                    assert all(k in keys for k in (row.get(key) or "").split())
        if expected:
            assert meta["approval_eligible"] is True and meta["scope"] == "HISTORICAL"
            approval = example["approval"]
            assert approval["decision_revision_id"] == signed
            assert (
                meta["approved_at"] == approval["timestamp"]
                and meta["reviewer"] == approval["reviewer"]
            )
            assert meta["signed_payload_hash"] == manifest["payload_hash"]
            assert meta["signed_validation_hash"] == manifest["validation_hash"]
            assert not tables["Open Issues"]
            assert tables["Coverage"][0]["coverage_state"] == "VERIFIED"
        else:
            assert example["approval"] is None and "signed_payload_hash" not in meta
            assert meta["approval_eligible"] is False and meta["scope"] == "CURRENT"
            assert meta["parent_revision_id"] == signed
            assert meta["decision_revision_id"] != signed
            assert tables["Coverage"][0]["coverage_state"] == "UNKNOWN"
            assert {r["code"] for r in tables["Open Issues"]} == {
                "MISSING_REQUIRED_SELECTION",
                "SELECTION_CLEARED",
                "UNCOVERED_REQUIREMENT",
            }
