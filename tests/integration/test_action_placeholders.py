"""Reserved values do not become controlled actions or bench-testable assumptions."""

import pytest

from busconfig.domain.order_sources import LINK_POLICY
from tests.integration.test_native_profiles import read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE, SIGNALS

INVALID = (
    "WHEN POWER = TRUE THEN SET LAMP = UNKNOWN",
    "WHEN POWER = unknown THEN SET LAMP = TRUE",
    "WHEN NOT(ANY(POWER = UnKnown, BUTTON = TRUE)) THEN SET LAMP = FALSE",
    "WHEN POWER = 0 THEN SET LAMP = UNKNOWN POLARITY ACTIVE_LOW AFTER 5 ms",
    "WHEN POWER = TRUE THEN SET LAMP = TRUE RESET WHEN BUTTON = UNKNOWN",
    "WHEN POWER = TRUE THEN SET LAMP = TRUE RESET WHEN ALL(BUTTON=UNKNOWN, POWER=0)",
    "当 POWER = TRUE 则 设置 LAMP = 未知",
    "当 非(POWER = UnKnown) 则 设置 LAMP = 假",
    "当 POWER = 真 则 设置 LAMP = 0 复位 当 BUTTON = UNKNOWN",
)
VALID = (
    "WHEN POWER = TRUE THEN SET LAMP = DARK",
    "WHEN POWER = UNKNOWN-A THEN SET LAMP = FALSE",
    "WHEN POWER = FALSE THEN SET LAMP = 0 RESET WHEN BUTTON = 0",
    "当 POWER = 假 则 设置 LAMP = 真",
)


def _sources(folder, text, extended):
    docs = scoped_trial(folder, description=BASE + "\n" + text)
    if not extended:
        row = {
            "Item": "Shelf light",
            "Control description": BASE + "\n" + text,
            "Reset on CLEAR": None,
        }
        docs[1] = workbook(folder, "logic", row, version="v1")
    return docs


@pytest.mark.parametrize("text", INVALID + VALID)
@pytest.mark.parametrize("extended", [False, True])
def test_placeholders_in_source_actions_keep_the_exact_line(tmp_path, release, text, extended):
    order = read(release, *_sources(tmp_path, text, extended), signal_ids=SIGNALS)
    [action] = [c for c in order.clauses if c.raw_text == text]
    assert action.source_span.text_span.start == len(BASE) + 1
    assert action.source_span.text_span.end == len(BASE) + 1 + len(text)
    if text in INVALID:
        assert action.disposition == "UNRESOLVED"
        assert action.requirement_id is None and not any(r.behavior for r in order.requirements)
        assert action.clause_id in {d.clause_id for d in order.residual_demands}
        assert any(
            i.code == "UNPARSED_REQUIREMENT" and action.clause_id in i.evidence_ids
            for i in order.issues
        )
        assert order.context.link_policy == LINK_POLICY
    else:
        assert action.disposition == "PARSED" and action.template_id == "behavior-v1"
        assert action.requirement_id and not order.residual_demands
        assert order.context.link_policy == (LINK_POLICY if extended else None)


@pytest.mark.parametrize(
    "extended,text", [(False, INVALID[1]), (True, INVALID[0]), (True, INVALID[5])]
)
def test_placeholder_has_no_manual_verdict_at_signature(site, tmp_path, release, extended, text):
    docs = _sources(tmp_path, text, extended)
    preview, run, decision = run_sources(site, release, docs, SIGNALS)
    assert "UNPARSED_REQUIREMENT" in {i["code"] for i in preview["issues"]}
    assert run["status"] == "WAITING_REVIEW"
    packet = site.get("/decisions/" + decision["decision_revision_id"] + "/functions/F-LEVEL")
    assert not any(c.get("manual_available") for c in packet["differences"])
    deny_signature(site, decision)


@pytest.mark.parametrize(
    "literal, valid",
    [
        ('{"channels":[0, false, "unknown"]}', False),
        ('{"channels":[0, false, " 未知 "]}', False),
        ('{"channels":[0, false, "\\u672a\\u77e5"]}', False),
        ('{"channels":[0, false, "UNKNOWN-A"]}', True),
        ('{"UNKNOWN":false,"channels":[0, false]}', True),
    ],
)
def test_placeholder_as_a_structured_scalar(tmp_path, release, literal, valid):
    text = "SET channels = JSON " + literal
    order = read(release, *_sources(tmp_path, text, False))
    [claim] = [c for c in order.clauses if c.raw_text == text]
    assert claim.disposition == ("PARSED" if valid else "UNRESOLVED")
    assert any(f.property == "channels" for f in order.facts) is valid
    assert order.context.link_policy == (None if valid else LINK_POLICY)
