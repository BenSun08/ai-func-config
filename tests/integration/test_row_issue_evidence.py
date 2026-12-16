"""Locate blocked source rows without changing the linked demand inventory."""

from busconfig.api.views import _residual_evidence
from busconfig.domain.order_sources import issue
from tests.integration.test_link_policy_intake import _post
from tests.integration.test_native_profiles import LOGIC, PINS, REVISION, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_negative_activation import ABSENT, _relay
from tests.integration.test_source_behavior_http import BASE, SIGNALS, source_pair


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


def competing_rows(folder):
    left = "WHEN POWER = TRUE THEN SET LAMP = FALSE"
    right = "当 非(非(POWER = 真)) 则 设置 LAMP = 真"
    row = LOGIC | {"Item": "普通顶灯", "Control description": BASE + "\n" + left}
    other = row | {"Control description": "功能 F-LEVEL 必需\n" + right}
    return [scoped_trial(folder)[0], workbook(folder, "logic", row, other)]


def test_validator_citations_remain_separate_on_identical_subject_labels(site, release, tmp_path):
    _, _, info = run_sources(site, release, competing_rows(tmp_path), SIGNALS)
    deny_signature(site, info)
    [problem] = [item for item in info["issues"] if item["code"] == "SOURCE_CONFLICT"]
    order = site.runner.repo.evidence(info["decision_revision_id"]).order
    assert not order.issues and not info["residual_demands"]
    citations = {ref for ref in problem["evidence_ids"] if ref.startswith("CLAUSE-")}
    assert len(citations) == 2
    locations = set()
    for row in info["residual_evidence"]:
        [finding] = [f for f in row["source_issues"] if f["issue_id"] == problem["issue_id"]]
        [clause] = finding["clauses"]
        citations.remove(clause["clause_id"])
        [ref] = finding["block_ids"]
        assert ref == clause["source_span"]["block_id"] and ref in problem["evidence_ids"]
        [block] = [b for b in row["blocks"] if b["block_id"] == ref]
        start = clause["source_span"]["text_span"]["start"]
        end = clause["source_span"]["text_span"]["end"]
        assert block["raw_text"][start:end] == clause["raw_text"]
        [cell] = block["locator"]["cells"]
        assert {b["locator"]["cells"][0][1:] for b in row["blocks"]} == {cell[1:]}
        assert clause["subject_id"] == row["subject_id"]
        assert not row["clauses"]
        locations.add(cell)
    assert locations == {"E4", "E5"} and not citations

    rid = info["decision_revision_id"]
    _post(site, scoped_trial(tmp_path), "replace", parent=rid, replace_all=True)
    prior = site.get("/decisions/" + rid)
    assert prior["state"] == "SUPERSEDED"
    assert prior["residual_evidence"] == info["residual_evidence"]


def test_dependency_conflict_links_negative_source_without_creating_a_demand(
    site, release, tmp_path
):
    _, _, info = run_sources(site, release, _relay(tmp_path, ABSENT, "v2"))
    deny_signature(site, info)
    ledger = site.runner.repo.evidence(info["decision_revision_id"]).order
    assert not ledger.issues and not ledger.residual_demands
    [clause] = [c for c in ledger.clauses if c.raw_text == ABSENT]
    source = clause.source_span.block_id
    issues = {
        i["issue_id"]
        for i in info["issues"]
        if i["code"] == "DEPENDENCY_CONFLICT" and clause.clause_id in i["evidence_ids"]
    }
    assert issues
    for row in info["residual_evidence"]:
        for finding in row["source_issues"]:
            if finding["issue_id"] in issues and source in finding["block_ids"]:
                assert any(c["clause_id"] == clause.clause_id for c in finding["clauses"])
                issues.remove(finding["issue_id"])
    assert not issues


def test_validator_spans_follow_text_even_if_evidence_is_reversed(tmp_path, release):
    order = read(release, *source_pair(tmp_path))
    actions = sorted(
        (c for c in order.clauses if c.raw_text.startswith("WHEN ")),
        key=lambda clause: clause.source_span.text_span.start,
    )
    left, right = actions
    evidence = (right.clause_id, left.clause_id)
    problem = issue("SOURCE_CONFLICT", order.order_snapshot_id, "F-LEVEL", evidence, "Check both")
    reversed_issue = problem.model_copy(update={"evidence_ids": evidence})
    [row] = _residual_evidence(order, [reversed_issue])
    [finding] = row["source_issues"]
    assert finding["clauses"] == actions


def test_direct_assertions_do_not_expand_unrelated_planning_evidence(tmp_path, release):
    order = read(release, *scoped_trial(tmp_path))
    assert not order.residual_demands and not order.issues
    [block] = [
        b for b in order.source_blocks if b.locator.sheet == "logic" and b.locator.cells == ("D4",)
    ]
    assertion = next(a for a in order.assertions if a.source_block_ids == (block.block_id,))
    cited = issue(
        "DEPENDENCY_CONFLICT",
        order.order_snapshot_id,
        "F-LEVEL",
        [assertion.assertion_id],
        "Review this assertion",
    )
    unrelated = issue(
        "DEPENDENCY_CONFLICT",
        order.order_snapshot_id,
        "F-LEVEL",
        ["F-LEVEL", "LEVEL-A.1"],
        "Review this plan",
    )
    [row] = _residual_evidence(order, [unrelated, cited])
    [finding] = row["source_issues"]
    assert finding == dict(issue_id=cited.issue_id, block_ids=[block.block_id], clauses=[])
    assert not row["clauses"] and block in row["blocks"]
    assert not _residual_evidence(order, [unrelated])


def test_excluded_composition_links_source_of_exclusion_and_request(site, release, tmp_path):
    from tests.integration.test_negative_activation import _trim

    docs = _relay(tmp_path, ABSENT, "v2")
    docs[0] = _trim(tmp_path, "Route tag", "Call lamp")
    _, _, info = run_sources(site, release, docs)
    deny_signature(site, info)
    order = site.runner.repo.evidence(info["decision_revision_id"]).order
    [excluded] = [e for e in order.demand_evidence if e.function_id == "F-LAMP"]
    [negative] = [c for c in order.clauses if c.raw_text == ABSENT]
    [request] = [r for r in order.requirements if r.composition]
    [issue] = [i for i in info["issues"] if i["code"] == "UNSUPPORTED_COMPOSITION"]
    assert issue["resolution_target"] == request.requirement_id
    assert set(request.source_assertion_ids) <= set(issue["evidence_ids"])
    assert negative.clause_id in issue["evidence_ids"]
    assert set(excluded.evidence_ids) <= set(issue["evidence_ids"])
    refs = {
        ref
        for row in info["residual_evidence"]
        for item in row["source_issues"]
        if item["issue_id"] == issue["issue_id"]
        for ref in item["block_ids"]
    }
    locations = {
        (b.locator.sheet, b.locator.cells[0]) for b in order.source_blocks if b.block_id in refs
    }
    assert {("logic", "E4"), ("logic", "E5"), ("trim", "B7")} <= locations


def test_signed_exclusion_and_rule_trigger_have_original_rows(site, tmp_path, native_bundle):
    from synthetic.renderers.review import render_lamp_demand
    from tests.integration.test_negative_activation import _indicator, _rule, _trim

    release = _rule(tmp_path, native_bundle, render_lamp_demand)
    docs = _indicator(tmp_path, "slate", ABSENT)
    docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    _, _, info = run_sources(site, release, docs)
    deny_signature(site, info)
    order = site.runner.repo.evidence(info["decision_revision_id"]).order
    [conflict] = [
        i
        for i in info["issues"]
        if i["code"] == "DEPENDENCY_CONFLICT"
        and i["resolution_target"] == "F-LAMP"
        and i["scope"] == order.order_snapshot_id
    ]
    assert "LIGHT.1" in conflict["evidence_ids"]
    refs = {
        ref
        for row in info["residual_evidence"]
        for item in row["source_issues"]
        if item["issue_id"] == conflict["issue_id"]
        for ref in item["block_ids"]
    }
    locations = {
        (b.locator.sheet, b.locator.cells[0]) for b in order.source_blocks if b.block_id in refs
    }
    assert {("logic", "B4"), ("logic", "B5"), ("trim", "B7"), ("trim", "D7")} <= locations
