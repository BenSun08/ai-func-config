"""A synthetic product named UNKNOWN cannot make an unspecified connection valid."""

import pytest

from busconfig.domain.contracts import ValueState
from busconfig.pipeline import run_pipeline
from synthetic.inputs import iter_order_inputs
from synthetic.renderers import fixtures
from tests.integration.test_connection_reviews import _fact_edit
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import LOGIC, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.level_cases import _author, _release

STEPS = (
    "Tide step. While the gallery is awake advance through 0/2/5/0, once per actuation."
    "\nWhile asleep ignore it.\nSET mechanism = momentary"
)


@pytest.fixture(scope="module")
def literal_binding(tmp_path_factory):
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    world["functions"]["F-LEVEL"]["revisions"]["LEVEL-A.1"]["binding"] = "UNKNOWN"
    return _release(*_author(tmp_path_factory.mktemp("named-product"), world))


def _sources(folder, value, *, mixed, prose=False):
    docs = [scoped_trial(folder)[0]]
    text = STEPS + ("\nSET binding = " + value if prose else "")
    row = (
        LOGIC | {"Component ID": "MICA-SHELF"}
        if mixed
        else {"Item": "Shelf light", "Reset on CLEAR": None}
    )
    row["Control description"] = text
    docs.append(workbook(folder, "logic", row, version="v2" if mixed else "v1"))
    if not prose:
        row = {
            "Device": "Shelf dial",
            "Current connection": value,
            "Loom note": "Reed collar",
            "Prior order connection": "DIAL-A",
            "Planned use": "spare",
        }
        docs.append(workbook(folder, "pins", row, version="v1"))
    return docs


@pytest.mark.parametrize("mixed", [False, True])
@pytest.mark.parametrize("prose", [False, True])
@pytest.mark.parametrize("value", ["UNKNOWN", "uNkNoWn", "未知"])
def test_placeholder_preserves_the_line_without_supplying_a_product(
    tmp_path, literal_binding, mixed, prose, value
):
    docs = _sources(tmp_path, value, mixed=mixed, prose=prose)
    order = read(literal_binding, *docs)
    line = "SET binding = " + value if prose else value
    [clause] = [c for c in order.clauses if c.raw_text == line]
    assert clause.disposition == "UNRESOLVED"
    assert any(clause.clause_id in i.evidence_ids for i in order.issues)
    assert any(
        line in a.raw_text and clause.source_span.block_id in a.source_block_ids
        for a in order.assertions
    )
    assert not any(
        f.property == "binding" and f.value_state == ValueState.KNOWN for f in order.facts
    )
    assert order.context.link_policy == "order-link-v4"
    result = run_pipeline(order, literal_binding)
    assert not result.plan.selections and not result.validation.approval_eligible


@pytest.mark.parametrize("mixed", [False, True])
@pytest.mark.parametrize("value", ["DIAL-A", "UNKNOWN", "/"])
def test_literal_matching_product_and_empty_cell_at_signature(
    site, tmp_path, release, literal_binding, mixed, value
):
    knowledge = release if value == "DIAL-A" else literal_binding
    docs = _sources(tmp_path, value, mixed=mixed)
    preview, _, info = run_sources(site, knowledge, docs)
    if value == "DIAL-A":
        assert info["selections"] == {"F-LEVEL": "LEVEL-A.1"}
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
        return
    assert ("UNPARSED_REQUIREMENT" in {i["code"] for i in preview["issues"]}) is (
        value == "UNKNOWN"
    )
    assert not info["selections"]
    deny_signature(site, info)


@pytest.mark.parametrize("mixed", [False, True])
def test_review_cannot_make_a_placeholder_the_corrected_binding(tmp_path, release, mixed):
    from busconfig.orders.mica_v2 import InvalidReviewedFact

    docs = _sources(tmp_path, "DIAL-A", mixed=mixed)
    original = read(release, *docs)
    with pytest.raises(InvalidReviewedFact):
        read(release, *docs, review=_fact_edit(original, "binding", "UNKNOWN"))
