"""An unassigned instance does not add an owner to a declared requirement."""

from io import BytesIO

import pytest

from busconfig.export.worker import ExportWorker
from tests.integration.test_export_api import approve_request
from tests.integration.test_export_worker import job_for
from tests.integration.test_native_profiles_http import run_sources
from tests.integration.test_scoped_claims import _rows
from tests.integration.test_workbook_export import read_tables


@pytest.mark.parametrize("label", ["Pond light", None, "Shelf light"])
def test_native_declaration_exports_without_an_extra_owner(site, release, tmp_path, label):
    declaration = "FUNCTION F-LEVEL REQUIRED"
    _, run, info = run_sources(site, release, _rows(tmp_path, declaration, label))
    assert run["status"] == "SUCCEEDED"
    assert info["can_approve"] and info["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    decision = site.runner.repo.revision(info["decision_revision_id"])
    worker = ExportWorker(site.runner.repo, site.runner.store)
    for kind, title in (("DRAFT", "DRAFT — UNRESOLVED"), ("APPROVED", "APPROVED")):
        if kind == "APPROVED":
            signature = approve_request(site, info)
            assert signature["validation_hash"] == info["validation_hash"]
        endpoint = job_for(site, info, kind=kind, key=f"report-{kind}")
        assert worker.run_once()
        item = site.get(endpoint)
        assert item["status"] == "READY", item["error_code"]
        assert item["manifest"]["payload_hash"] == info["payload_hash"]
        raw = site.client.get(endpoint + "?download=true", headers=site.headers(role="viewer"))
        assert raw.status_code == 200
        _, evidence, _, coverage, _ = read_tables(BytesIO(raw.content), title, decision)
        [claim] = [row for row in coverage if "B5" in str(row["source_locator"])]
        assert claim["function_id"] == "F-LEVEL"
        assert claim["config_revision_ids"] == "LEVEL-A.1"
        keys = set(claim["evidence_keys"].split())
        assert any(
            row["evidence_key"] in keys and row["excerpt"] == declaration for row in evidence
        )
