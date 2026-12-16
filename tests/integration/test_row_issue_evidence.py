"""Locate blocked source rows without changing the linked demand inventory."""

from tests.integration.test_native_profiles import LOGIC, PINS, REVISION, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE


def baseline_sources(folder, label="Pond"):
    row = LOGIC | {
        "Item": label,
        "Function ID": "F-WATER",
        "Component ID": "WATER-1",
        "Location": "under-seat",
        "Control description": "BASELINE MICA-A",
        "Baseline revision": "MICA-A",
    }
    other = row | {"Component ID": "WATER-2", "Location": "ceiling"}
    first = LOGIC | {"Control description": BASE}
    return [scoped_trial(folder)[0], workbook(folder, "logic", first, row, other)]


def test_shared_missing_baseline_preserves_the_exact_row_and_clause(site, release, tmp_path):
    docs = baseline_sources(tmp_path)
    preview, _, info = run_sources(site, release, docs)
    deny_signature(site, info)
    assert not info["residual_demands"]
    codes = {"BASELINE_MISSING", "CURRENT_DESCRIPTION_MISSING"}
    pending = {i["issue_id"]: i for i in info["issues"] if i["code"] in codes}
    assert len(pending) == 6
    [doc] = [d for d in info["documents"] if d["role"] == "logic"]
    assert doc["business_revision"] == REVISION
    assert doc["document_id"] == docs[1].document_id
    rows = info["residual_evidence"]
    assert len(rows) == 2
    subjects = set()
    for row in rows:
        assert not row["clauses"]
        subjects.add(row["subject_id"])
        cells = {b["locator"]["cells"][0]: b for b in row["blocks"]}
        [number] = {cell[1:] for cell in cells}
        assert len(cells) == len(row["blocks"]) == 7
        assert cells["A" + number]["raw_text"] == "Pond"
        assert cells["B" + number]["raw_text"] == {"5": "WATER-1", "6": "WATER-2"}[number]
        assert cells["C" + number]["raw_text"] == "F-WATER"
        assert cells["D" + number]["raw_text"] == {"5": "under-seat", "6": "ceiling"}[number]
        assert cells["E" + number]["raw_text"] == "BASELINE MICA-A"
        assert cells["F" + number]["raw_text"] == "No change"
        assert cells["G" + number]["raw_text"] == "MICA-A"
        for block in cells.values():
            assert block["document_id"] == doc["document_id"]
            assert block["document_hash"] == doc["byte_hash"]
            assert block["locator"]["sheet"] == "logic"
            assert block["formatting"]["statement_scope"] == "CURRENT_ORDER"
        assert len(row["source_issues"]) == 3
        for finding in row["source_issues"]:
            issue = pending.pop(finding["issue_id"])
            refs = {b["block_id"] for b in row["blocks"]}.intersection(issue["evidence_ids"])
            assert refs and set(finding["block_ids"]) == refs
            if issue["code"] == "BASELINE_MISSING":
                assert issue["resolution_target"] == "MICA-A"
                [clause] = finding["clauses"]
                assert clause["clause_id"] in issue["evidence_ids"]
                assert clause["subject_id"] == row["subject_id"]
                assert clause["baseline_id"] == "MICA-A"
                assert clause["source_span"]["block_id"] in refs
                assert clause["kind"] == "REFERENCE"
                assert clause["source_span"]["text_span"] == {
                    "start": 0,
                    "end": len(clause["raw_text"]),
                }
            else:
                assert issue["resolution_target"] == row["subject_id"]
                assert len(refs) == 3 and not finding["clauses"]
    assert not pending and len(subjects) == 2
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert site.get("/decisions/" + info["decision_revision_id"], role="viewer") == info


def test_identical_baseline_lines_and_blank_descriptions_are_independent(site, release, tmp_path):
    line = "BASELINE MICA-A"
    raw = f"  {line}\n{line}"
    records = (
        LOGIC | {"Control description": raw},
        LOGIC | {"Component ID": "PAD-B", "Function ID": "/", "Control description": None},
        LOGIC | {"Component ID": "PAD-C", "Function ID": "F-WATER", "Control description": "/"},
    )
    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "logic", *records)]
    _, _, info = run_sources(site, release, docs)
    deny_signature(site, info)
    pending = {i["issue_id"]: i for i in info["issues"]}
    missing = {k for k, i in pending.items() if i["code"] == "CURRENT_DESCRIPTION_MISSING"}
    assert len(missing) == 3
    spans = set()
    for row in info["residual_evidence"]:
        cells = {b["locator"]["cells"][0]: b for b in row["blocks"]}
        [number] = {cell[1:] for cell in cells}
        block = cells["E" + number]
        assert block["raw_text"] == {"4": raw, "5": "", "6": "/"}[number]
        for finding in row["source_issues"]:
            issue = pending[finding["issue_id"]]
            if issue["code"] == "CURRENT_DESCRIPTION_MISSING":
                assert block["block_id"] in finding["block_ids"]
                missing.remove(issue["issue_id"])
            if issue["code"] == "BASELINE_MISSING":
                [clause] = finding["clauses"]
                assert clause["clause_id"] in issue["evidence_ids"]
                assert clause["source_span"]["block_id"] == block["block_id"]
                span = clause["source_span"]["text_span"]
                assert raw[span["start"] : span["end"]] == line
                spans.add(span["start"])
    assert not missing and spans == {2, 3 + len(line)}


def test_row_blockers_share_a_residual_without_importing_other_scopes(site, release, tmp_path):
    pins = PINS | {
        "Device": "Pond",
        "Component ID": "WATER-1",
        "Function ID": "F-WATER",
        "Logic description": "/",
        "Current connection": None,
    }
    docs = scoped_trial(tmp_path, role="pins", extra=pins)
    _, _, info = run_sources(site, release, docs)
    deny_signature(site, info)
    [demand] = info["residual_demands"]
    [row] = info["residual_evidence"]
    [entry] = row["clauses"]
    assert entry["clause"]["clause_id"] == demand["clause_id"]
    assert set(entry["issue_ids"]) == {
        i["issue_id"] for i in info["issues"] if i["resolution_target"] == demand["clause_id"]
    }
    cells = {b["locator"]["cells"][0]: b for b in row["blocks"]}
    assert set(cells) == {col + "4" for col in "ABCDEFGHI"}
    assert len(cells) == len(row["blocks"])
    assert cells["F4"]["raw_text"] == "" and cells["I4"]["raw_text"] == "/"
    issues = {i["issue_id"]: i for i in info["issues"]}
    assert {
        issues[item["issue_id"]]["code"]: item["block_ids"] for item in row["source_issues"]
    } == {
        "MISSING_ORDER_FIELD": [cells["F4"]["block_id"]],
        "CURRENT_DESCRIPTION_MISSING": [cells["I4"]["block_id"]],
    }
