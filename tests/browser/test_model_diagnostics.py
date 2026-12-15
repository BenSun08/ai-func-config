"""Real workflow, browser and PostgreSQL with a deterministic substitute inference transport."""

import json
from contextlib import nullcontext

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.models.endpoint import SERVED, Endpoint, Reply
from busconfig.settings import Settings
from busconfig.workflow.advice import bounded
from tests.browser.pages import login
from tests.http_cases import start


@pytest.mark.parametrize(
    "order, detail, category, text",
    [
        ("complete", "INVALID_SCHEMA", "MODEL_SCHEMA_INVALID", "返回格式"),
        ("E01", "INVALID_EVIDENCE_ID", "MODEL_EVIDENCE_INVALID", "证据编号"),
    ],
)
def test_model_diagnostics_open_without_request_contents(
    site, tab, native_bundle, release, monkeypatch, order, detail, category, text
):
    private = "synthetic-private-marker"
    content = {
        "function_id": "F-LEVEL",
        "comparisons": [
            {
                "candidate_config_revision_id": "LEVEL-A.1",
                "recommendation": "SUPPORT",
                "findings": [
                    {"requirement": "R1", "outcome": "AGREEMENT", "evidence": ["O1", private]}
                ],
            }
        ],
    }
    response = private if detail == "INVALID_SCHEMA" else json.dumps(content)
    monkeypatch.setattr(Endpoint, "connection", lambda self: nullcontext())
    monkeypatch.setattr(Endpoint, "measure", lambda *_: (30, canonical_hash("input")))

    def infer(*_, dispatched):
        dispatched()
        return Reply(response, 30, 3)

    monkeypatch.setattr(Endpoint, "infer", infer)
    site.runner.model = bounded(
        Settings(model_mode="http", model_name=SERVED, model_base_url="http://127.0.0.1:18193/v1")
    )
    info = start(site, release, native_bundle, order)
    assert info["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert info["can_approve"] is (order == "complete")
    run_id = site.get("/orders/TRIAL")["runs"][0]["run_id"]
    state = site.get("/runs/" + run_id)
    assert state["model_error_code"] == detail and state["model_failures"] == 1
    assert private not in str(state)
    login(tab, site)
    assert tab.goto(site.url + "/app/runs/" + run_id).status == 200
    body = tab.locator("main").inner_text()
    assert detail in body and category in body and text in body
    assert "查看审核结果" in body and private not in tab.content()
