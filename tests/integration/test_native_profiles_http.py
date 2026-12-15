"""Real source uploads must keep the selected interpretation and prior receipts."""

from tests.http_cases import create


def test_partial_replacement_preserves_pinned_layout_and_idempotency(site, release, tmp_path):
    import json
    from pathlib import Path

    from tests.integration.test_native_profiles import LOGIC, PINS, REVISION, workbook

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    url = "/orders/TRIAL/documents"

    def request(key, generation, parts, layouts, status=201):
        meta = dict(
            expected_generation=generation,
            expected_decision_revision_id=None,
            order_revision=REVISION,
            revisions={d.role: REVISION for d in parts},
            layout_profiles=layouts,
        )
        files = [(d.role, (d.role + ".xlsx", Path(d.original_path).read_bytes())) for d in parts]
        return site.request(
            "POST", url, status, key=key, files=files, data={"metadata": json.dumps(meta)}
        )

    docs = [workbook(tmp_path, "pins", PINS), workbook(tmp_path, "logic", LOGIC)]
    both = {d.role: d.layout_profile for d in docs}
    wrong = {"pins": "mica-logic-v2"}
    assert request("mix", 0, docs, wrong, 422)["code"] == "INVALID_DOCUMENT"
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    first = request("mix", 0, docs, both)
    assert request("mix", 0, docs, {}, 409)["code"] == "IDEMPOTENCY_CONFLICT"
    assert request("mix", 0, docs, both) == first
    old = site.get("/orders/TRIAL/imports/IN-1")
    assert old["complete"]
    original = {d["role"]: d for d in old["documents"]}
    changed = workbook(tmp_path, "logic", LOGIC | {"Change indicator": "Changed"})
    assert request("update", 1, [changed], both, 422)["code"] == "INVALID_DOCUMENT"
    update = request("update", 1, [changed], {"logic": changed.layout_profile})
    assert update["input_generation"] == 2
    current = site.get("/orders/TRIAL/imports/IN-2")
    assert current["complete"]
    actual = {d["role"]: d for d in current["documents"]}
    assert actual["pins"] == original["pins"]
    assert actual["logic"]["document_id"] == changed.document_id != original["logic"]["document_id"]
    assert {k: v["layout_profile"] for k, v in actual.items()} == both
    assert site.get("/orders/TRIAL/imports/IN-1") == old
