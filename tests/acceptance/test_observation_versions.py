"""Check the observation boundary using development inputs and explicit version vectors."""

from copy import deepcopy

import pytest

from evals.runners import observations
from evals.runners.acquire import capture
from evals.runners.freeze import materialize
from evals.runners.study import COMPONENTS, protocol, registration


def test_acquisition_hashes_the_native_input_and_anchor_modules():
    from hashlib import sha256
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    harness = protocol()["source"]["harness"]
    for name in (
        "evals/__init__.py",
        "evals/types.py",
        "synthetic/__init__.py",
        "synthetic/inputs.py",
    ):
        assert harness.get(name) == sha256((root / name).read_bytes()).hexdigest()


def test_current_verification_refuses_an_archived_component_vector():
    from evals.runners import study
    from evals.runners.references import read_json

    output = study.REPORTS / "development"
    ledger = read_json((output / "manifest.json").read_bytes())
    # Even supplying the exact historical software description cannot
    # make the archived measurements current. Replay needs the archive pin.
    with pytest.raises(ValueError, match="Release manifest disagreement"):
        study.verify(output, "development", revision=ledger["software"])
    with pytest.raises(ValueError, match="Changed archived receipt"):
        study.verify(output, "development", expected_digest="0" * 64)


def test_versions_in_a_real_observation_are_registered(tmp_path):
    source = tmp_path / "inputs"
    materialize("development", source)
    result = capture(source, "complete", "function", limit=20)
    sealed = registration()["components"]
    assert result["components"] == COMPONENTS == protocol()["components"]
    assert COMPONENTS["package"] == "xlsx-package-v27"
    assert sealed["package"] == "xlsx-package-v25"
    assert sealed == {**COMPONENTS, "package": "xlsx-package-v25"}
    for key, value in {
        "link_policy": "order-link-v9",
        "source_actions": "source-actions-v2",
        "domain_evidence": "domain-evidence-v2",
    }.items():
        assert result["components"][key] == value
    observations.verify_observations(result)


LEGACY = "whole-order-v1"
ACTIONS = "133cd93278792a84589f63928ba0e420746af4151645e26ab03c927668645ed9"
LINKS = "f189d91eda772b1765871c22558a56855ffdb2aa92f1194b9d953e208bfa8de1"
DOMAIN = "657338993268dc024bc7b429382d6d6f160ccbcd5e55ce5931e3a945ca4968db"
RESETS = "29428e6a557042a83e767f16971a5d5a34566b39b006fe954a33f0577b3fd396"
ALL = "e32a47d70153dd6c2024928bc3756600544c3c5ac295b9af0dba4065733201b0"


@pytest.mark.parametrize(
    "count,reset,cited,upgrade,expected",
    [
        (0, False, True, None, None),
        (1, False, False, None, None),
        (2, False, False, None, ACTIONS),
        (1, False, True, None, DOMAIN),
        (0, False, False, "mode", LINKS),
        (0, False, False, "id", LINKS),
        (1, False, False, "role", LINKS),
        (2, True, False, None, RESETS),
        (2, False, False, "repeat", RESETS),
        (2, False, True, "repeat", ALL),
        (2, True, True, None, ALL),
        (2, False, True, "role", ALL),
    ],
)
def test_report_versions_are_scoped_and_ordered(count, reset, cited, upgrade, expected):
    context = {
        "language_profile": "mica-v1",
        "behavior_domain": {"evidence_ids": ["a"] if cited else []},
    }
    if upgrade or (reset and count > 1):
        context["link_policy"] = "order-link-v9"
    order = {
        "context": context,
        "assertions": [
            {
                "property": {"mode": "connection_mode", "id": "communication_id"}.get(
                    upgrade, "switch"
                )
            }
        ],
        "source_documents": [
            {
                "role": "pins",
                "document_id": "D1",
                "layout_profile": "mica-pins-v2" if upgrade == "role" else "mica-pins-v1",
            }
        ],
        "clauses": [],
        "source_blocks": [],
        "requirements": [
            {
                "behavior": {
                    "output": "LIGHT" if upgrade == "repeat" else f"L{i}",
                    "reset": {"op": "TRUE"} if reset else None,
                }
            }
            for i in range(count)
        ]
        + [{"behavior": None}, {}],
    }
    before = deepcopy(order)
    assert observations.validator_version(order, COMPONENTS) == (
        LEGACY + "/sha256:" + expected if expected else LEGACY
    )
    assert order == before
    order["context"]["link_policy"] = "retired"
    with pytest.raises(ValueError, match="link policy"):
        observations.validator_version(order, COMPONENTS)


@pytest.mark.parametrize(
    "text,linked",
    [
        ("SET mechanism = momentary\nSET binding = DIAL-A", False),
        ("SET mechanism = momentary\n    SET binding = DIAL-A", True),
        ("When the room is dark\nSET binding = DIAL-A", True),
        ("SET binding = UnKnown", True),
        ("SET binding = 未知", True),
        ("SET binding = UNKNOWN-A", False),
        ("SET network = SUN", True),
        ('SET bindings = JSON [{"connector":"J1"}]', True),
        ("SET controller = BOX-A", True),
        ("SET connector = JX", True),
        ("SET hardware_revision = R1", True),
        ("SET direction = INPUT", True),
        ("SET port_role = SOURCE", True),
        ("SET pin = C7", True),
        ("SET call_interface = PULSE", True),
        ("设置 call_interface = PULSE", True),
        ("SET signal = SILL", True),
        ("SET decoding = STRIPE", True),
        ("SET frame_format = STANDARD", True),
        ("FUNCTION F-TAG REQUIRED", True),
        ("功能 F-LEVEL 缺席", True),
        ("WHEN POWER = UNKNOWN THEN SET LAMP = TRUE", True),
        ("当 POWER=真 则 设置 LAMP = unknown 延迟 2 毫秒", True),
        ('SET data = JSON [{"f": "未知"}]', True),
        ('SET data = JSON [{"unknown": false}]', False),
        ("Unrecognized one-line note", False),
        ("SET mechanism = momentary\nUnrecognized final note\n ", False),
    ],
)
def test_observer_derives_interpreter_version_from_the_native_input(
    tmp_path, release, text, linked
):
    from busconfig.validation.order import report_version
    from tests.integration.test_native_profiles import read, workbook

    doc = workbook(
        tmp_path,
        "logic",
        {"Item": "Shelf light", "Control description": text, "Reset on CLEAR": None},
        version="v1",
    )
    order = read(release, doc)
    original = order.model_dump(mode="json")
    expected = LEGACY + "/sha256:" + LINKS if linked else LEGACY
    assert report_version(order) == expected
    assert observations.validator_version(original, COMPONENTS) == expected
    original["context"]["link_policy"] = "order-link-v8" if linked else "order-link-v9"
    with pytest.raises(ValueError, match="link policy"):
        observations.validator_version(original, COMPONENTS)


@pytest.mark.parametrize("historical", [True, False])
def test_placeholders_respect_retained_scope_and_reviewed_edits(historical):
    order = {
        "context": {"language_profile": "mica-v1"},
        "requirements": [],
        "source_documents": [],
        "source_blocks": [],
        "assertions": [],
        "clauses": [
            {
                "statement_scope": "HISTORICAL_REFERENCE" if historical else "PLANNED_USE",
                "raw_text": "UNKNOWN",
            }
        ],
    }
    assert observations.validator_version(order, COMPONENTS) == LEGACY
    order["context"].update(review={"facts": [{"value": " 未知 "}]}, link_policy="order-link-v9")
    assert observations.validator_version(order, COMPONENTS) == LEGACY + "/sha256:" + LINKS


@pytest.mark.parametrize(
    ("text", "value", "blocked"),
    [
        ("SET binding = UNKNOWN", None, True),
        ("SET binding = UNKNOWN\nSET count = 0", None, True),
        ("SET binding = UnKnown", "未知", True),
        ("When the lamp is awake\nSET binding = DIAL-A", None, True),
        ("When the lamp is awake\nFUNCTION F-LEVEL REQUIRED", None, True),
        ("When the lamp is awake\nBASELINE MICA-R0", None, True),
        (
            "When the lamp is awake\n"
            "COMPOSE PAIR CLAUSES emit,activate DOMAIN powered INTERFACE linked",
            None,
            True,
        ),
        ("SET level = UNKNOWN\nSET binding = UNKNOWN", None, True),
        (
            "Tide step. While the gallery is awake advance through 0/1/0, once per actuation."
            "\n    SET binding = DIAL-A",
            None,
            True,
        ),
        (
            "Tide step. While the gallery is awake advance through 0/1/0, once per actuation."
            "\nSET binding = DIAL-A",
            None,
            False,
        ),
        ("SET binding = UNKNOWN-A", None, False),
        ('SET data = JSON ["UNKNOWN", false, 0]', None, True),
        ('SET data = JSON [{"label":" 未知 "}]', None, True),
        ("SET binding = DIAL-A\nSET count = 0", None, False),
    ],
)
def test_both_vocabulary_arms_replay_reserved_and_scoped_clauses(tmp_path, text, value, blocked):
    from evals.runners.references import encode, read_json
    from synthetic.renderers.review import append_order

    folder = tmp_path / "native"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())
    cells = {"logic": [{"A": "Shelf light", "B": text}]}
    if value:
        cells["pins"] = [{"A": "Shelf dial", "B": value}]
    append_order(folder, "scoped", cells, inventory["files"])
    manifest.write_bytes(encode(inventory))
    captured = capture(folder, "scoped", "function", limit=20, audit=True)
    order = captured["source"]["order"]
    assert (order["context"].get("link_policy") == "order-link-v9") is blocked
    assert any(c["disposition"] == "UNRESOLVED" for c in order["clauses"]) is blocked
    observations.verify_observations(captured)
    observations.inspect_audit(captured)
    if text.startswith("When the lamp is awake"):
        from tests.acceptance.test_capture_origin import _seal_controls

        disabled = captured["normalization"]["without"]["contents"]
        line = text.splitlines()[-1]
        [retained] = [c for c in disabled["clauses"] if c["raw_text"] == line]
        [scoped] = [c for c in order["clauses"] if c["raw_text"] == line]
        assert scoped["basis"] == "An earlier clause may supply a condition for this action"
        assert retained["disposition"] == "PARSED" and retained["clause_id"] == scoped["clause_id"]
        if retained["requirement_id"]:
            [request] = [
                r
                for r in disabled["requirements"]
                if r["requirement_id"] == retained["requirement_id"]
            ]
            request["action"] = "Unrelated statement"
        else:
            retained["basis"] = "Unrelated statement"
        _seal_controls(captured)
        with pytest.raises(ValueError, match="native (clause|requirement)"):
            observations.inspect_audit(captured)


@pytest.mark.parametrize(
    "label, requires_review",
    [
        ("F-WATER", True),
        ("Pond light", True),
        (None, True),
        ("F-LEVEL", False),
        ("Shelf light", False),
    ],
)
def test_unassigned_projection_versions_come_from_actual_labels(
    tmp_path, release, label, requires_review
):
    from busconfig.validation.order import report_version
    from tests.integration.test_native_profiles import read, workbook

    row = {
        "Item": label,
        "Control description": "SET Item = F-LEVEL\nSET count = 0",
        "Reset on CLEAR": None,
    }
    doc = workbook(tmp_path, "logic", row, version="v1")
    order = read(release, doc)
    expected = LEGACY + "/sha256:" + LINKS if requires_review else LEGACY
    assert report_version(order) == expected
    raw = order.model_dump(mode="json")
    assert observations.validator_version(raw, COMPONENTS) == expected
    if requires_review:
        del raw["context"]["link_policy"]
        with pytest.raises(ValueError, match="link policy"):
            observations.validator_version(raw, COMPONENTS)


@pytest.mark.parametrize("second", ["DIAL-A", "DIAL-B", "/"])
def test_coalesced_connector_keeps_original_claims(tmp_path, second):
    from evals.runners.references import encode, read_json
    from synthetic.renderers.review import append_order

    folder = tmp_path / "inputs"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())
    pins = [{"A": "Shelf dial", "B": v} for v in ("DIAL-A", second)]
    append_order(folder, "socket", {"pins": pins}, inventory["files"])
    manifest.write_bytes(encode(inventory))
    receipt = capture(folder, "socket", "function", limit=20, audit=True)
    order = receipt["source"]["order"]
    assert (order["context"].get("link_policy") == "order-link-v9") is (second == "DIAL-B")
    observations.verify_observations(receipt)
    observations.inspect_audit(receipt)


@pytest.mark.parametrize("other", ["current", "repeat", "alone", "derived"])
def test_signed_schedule_marker_includes_uncovered_rows(tmp_path, release, other):
    from tests.integration.test_native_profiles import read
    from tests.integration.test_negative_activation import _relay, _trim

    if other == "derived":
        docs = _relay(tmp_path, "SET Component = LAMP", "v1", True)
    elif other == "repeat":
        docs = [_trim(tmp_path, "Route tag", "Call lamp", "F-LAMP")]
    elif other == "current":
        docs = _relay(tmp_path, "SET steady_supply = FALSE", "v1", True)
    else:
        docs = [_trim(tmp_path, "Route tag", "Call lamp")]
    order = read(release, *docs).model_dump(mode="json")
    assert (order["context"].get("link_policy") == "order-link-v9") is (other != "alone")
    observations.validator_version(order, COMPONENTS)
    if other != "alone":
        del order["context"]["link_policy"]
        with pytest.raises(ValueError, match="link policy"):
            observations.validator_version(order, COMPONENTS)


@pytest.mark.parametrize(
    "label, text, schedule, expected",
    [
        ("Route tag", "FUNCTION F-LEVEL ABSENT", False, {"F-LEVEL", "F-TAG"}),
        ("Call lamp", "SET input = CALL-EDGE", True, {"F-LAMP"}),
        ("Route tag", "FUNCTION F-TAG ABSENT\nSET connector = J7", False, {"F-TAG"}),
        ("Route tag", "SET input = supply", True, set()),
        ("Call lamp", "SET input = supply", False, set()),
    ],
)
def test_wiring_and_explicit_demands_must_replay_on_original_rows(
    tmp_path, label, text, schedule, expected
):
    from evals.runners.references import encode, read_json
    from synthetic.renderers.review import append_order

    folder = tmp_path / "inputs"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())
    tables = {"logic": [{"A": label, "B": text}]}
    if schedule:
        tables["trim"] = [{"A": label, "B": False, "D": "trim desk"}]
    append_order(folder, "demands", tables, inventory["files"])
    manifest.write_bytes(encode(inventory))
    record = capture(folder, "demands", "function", limit=20, audit=True)
    order = record["source"]["order"]
    assert order["context"]["link_policy"] == "order-link-v9"
    conflicts = {i["resolution_target"] for i in order["issues"] if i["code"] == "SOURCE_CONFLICT"}
    assert conflicts == expected
    observations.verify_observations(record)
    observations.inspect_audit(record)


@pytest.mark.parametrize("owner", ["F-WATER", "Pond light", None])
def test_unowned_observation_residual_is_anchored_to_the_native_label(tmp_path, owner):
    from evals.runners.references import encode, read_json
    from synthetic.renderers.review import append_order

    folder = tmp_path / "inputs"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())
    rows = [{"A": owner, "B": "SET Item = F-LEVEL\nSET count = 0"}]
    append_order(folder, "observation", {"logic": rows}, inventory["files"])
    manifest.write_bytes(encode(inventory))
    captured = capture(folder, "observation", "function", limit=20, audit=True)
    order = captured["source"]["order"]
    [residual] = order["residual_demands"]
    assert residual["function_id"] == ("F-WATER" if owner == "F-WATER" else None)
    [label] = [b for b in order["source_blocks"] if b["locator"]["cells"] == ["A4"]]
    assert any(
        c["clause_id"] == residual["clause_id"]
        and c["source_span"]["block_id"] == label["block_id"]
        for c in order["clauses"]
    )
    observations.verify_observations(captured)
    observations.inspect_audit(captured)


@pytest.mark.parametrize("policy", ["row", "hybrid"])
@pytest.mark.parametrize("native, declared", [("F-WATER", "F-LEVEL"), ("F-TAG", "F-WATER")])
def test_mixed_original_owners_cannot_receive_an_exact_match(tmp_path, policy, native, declared):
    from evals.runners.references import encode, read_json
    from synthetic.renderers.review import append_order

    folder = tmp_path / "inputs"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())
    rows = [{"A": native, "B": f"FUNCTION {declared} ABSENT"}]
    append_order(folder, "mixed", {"logic": rows}, inventory["files"])
    manifest.write_bytes(encode(inventory))
    receipt = capture(folder, "mixed", policy, limit=20)
    [query] = receipt["trace"]["queries"]
    assert query.get("resolved_owner") is None
    assert not any(
        m["candidate_field"] == "exact_owner" for hit in query["hits"] for m in hit["matches"]
    )
    observations.verify_observations(receipt)
    if native == "F-TAG":
        context = receipt["source"]["preparation"]["packets"][native]["context"]
        opposing = [b for b in context["source_blocks"] if b["locator"]["cells"] == ["B4"]]
        assert len(opposing) == 1 and not context["requirements"]
        assert opposing[0]["raw_text"] == f"FUNCTION {declared} ABSENT"
    # The independent acquisition keeps normalization controls only for function mode.
    if policy == "row":
        audit = capture(folder, "mixed", "function", limit=20, audit=True)
        observations.verify_observations(audit)
        observations.inspect_audit(audit)
