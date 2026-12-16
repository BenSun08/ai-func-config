"""A second interpretation must use the order's actual parse receipts."""

from copy import deepcopy

import pytest

from evals.runners import acquire
from evals.runners.observations import inspect_audit, verify_observations
from tests.acceptance import test_observation_scope as scope
from tests.acceptance.test_capture_origin import _seal_controls
from tests.acceptance.test_native_clauses import _inject

development = scope.development


def test_a_second_parse_cannot_mark_the_approved_input_incomplete(
    tmp_path, development, monkeypatch
):
    folder, pins, _ = development
    _inject(
        tmp_path,
        monkeypatch,
        """
from busconfig.orders import native
from busconfig.domain.contracts import ParseResult
from busconfig.domain.order_sources import issue
inspect = native.inspect_order_sources
def altered(*args, **kwargs):
    order, receipts = inspect(*args, **kwargs)
    primary, *rest = receipts
    failed = primary.model_dump()
    failed["completeness"].update(
        complete=False, mandatory_sections_found=False, unsupported_regions=("logic!A4",))
    failed["issues"] = (issue(
        "PARSE_INCOMPLETE", order.order_snapshot_id, primary.document.document_id,
        [primary.source_blocks[0].block_id], "Unmapped cell on the original worksheet."),)
    return order, (ParseResult.model_validate(failed), *rest)
native.inspect_order_sources = altered
""",
    )
    record = acquire.capture(
        folder, "complete", "function", limit=pins["complete"]["k"], audit=True
    )
    assert record["observed"]["approval_eligible"]
    assert record["normalization"]["with"]["issues"] == ["PARSE_INCOMPLETE"]
    with pytest.raises(ValueError, match="native parse inventory"):
        inspect_audit(record)


@pytest.fixture(scope="module")
def original(development):
    folder, pins, _ = development
    record = acquire.capture(
        folder, "complete", "function", limit=pins["complete"]["k"], audit=True
    )
    verify_observations(record)
    inspect_audit(record)
    return record


@pytest.mark.parametrize(
    "change",
    [
        "cell",
        "header",
        "column",
        "extra",
        "limits",
        "complete",
        "schema",
        "unsupported",
        "unmapped",
    ],
)
def test_common_parse_receipt_cannot_lose_its_mapped_layout_after_rehash(original, change):
    record = deepcopy(original)
    parsed = record["native_receipts"][0]
    completeness = parsed["completeness"]
    if change == "cell":
        completeness["supported_regions"].pop()
    elif change == "header":
        completeness["supported_regions"].pop(0)
    elif change == "column":
        completeness["mapped_columns"].pop()
    elif change == "extra":
        parsed["lost_sources"] = ["logic!B4"]
    elif change == "limits":
        parsed["archive_limits"]["max_members"] = 1
    elif change == "schema":
        parsed["schema_version"] = "2.0"
    elif change == "complete":
        completeness["complete"] = 1
    else:
        completeness[change + ("_columns" if change == "unmapped" else "_regions")] = ["logic!A"]
    _seal_controls(record)
    with pytest.raises(ValueError, match="native parse inventory"):
        inspect_audit(record)


def test_base_vocabulary_question_must_quote_the_actual_clause(original):
    record = deepcopy(original)
    contents = record["normalization"]["without"]["contents"]
    [question, *_] = [i for i in contents["issues"] if i["code"] == "UNPARSED_REQUIREMENT"]
    question["message"] = "Confirm a different clause."
    _seal_controls(record)
    with pytest.raises(ValueError, match="Changed unparsed target"):
        inspect_audit(record)


def test_enabled_interpretation_and_order_need_the_same_questions(development):
    folder, _, _ = development
    record = acquire.capture(folder, "fields", "function", limit=20, audit=True)
    inspect_audit(record)
    order = record["source"]["order"]
    [question, *_] = [i for i in order["issues"] if i["code"] == "UNPARSED_REQUIREMENT"]
    assert question["issue_id"] in order["source_issue_ids"]
    question["message"] = "Confirm a different clause."
    with pytest.raises(ValueError, match="Different native interpretation blockers"):
        inspect_audit(record)
