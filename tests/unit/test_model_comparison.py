"""No semantic response can silently lose an obligation or replace a hard check."""

import hashlib
import json

import pytest
from openpyxl import load_workbook
from test_model_contracts import client, comparison

from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.models.compare import compare_family, compare_with_model
from busconfig.orders.native import read_order_sources
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.settings import Settings


@pytest.fixture(scope="module")
def packet(load_case, release):
    return prepare_assessments(load_case("E01"), release).packets["F-LEVEL"]


def scripted(request):
    by_revision = {
        "LEVEL-A.1": comparison(),
        "LEVEL-D.1": comparison(
            revision="LEVEL-D.1", outcome="DIFFERENCE", advice="REJECT", cites=("O1", "D2")
        ),
    }
    assert set(request.payload["allowed"]) == set(by_revision)
    return json.dumps(
        {
            "function_id": "F-LEVEL",
            "comparisons": [by_revision[t]["comparisons"][0] for t in request.payload["targets"]],
        }
    )


def fake(**kwargs):
    return ModelClient(Settings(model_mode="fake", **kwargs), fake=scripted)


def test_exact_two_sided_citations_resolve_to_the_pinned_native_blocks(packet):
    c = fake(model_context_window=64000, model_input_limit=64000)
    results = compare_family(packet, c)
    assert [r.recommendation for r in results] == ["SUPPORT", "REJECT"]
    assert c.report()["calls"] == 1
    for result, candidate in zip(results, packet.candidates.candidates, strict=True):
        assert result.function_id == packet.context.function_id
        assert result.candidate_config_revision_id == candidate.config_revision_id
        (finding,) = result.findings
        (req,) = packet.context.requirements
        assert finding.requirement_id == req.requirement_id
        assert candidate.definition_ids <= set(finding.evidence_ids)
        assert set(req.source_assertion_ids) <= set(finding.evidence_ids)
        assert (
            next(
                x.clause.source_span.block_id
                for x in packet.context.excerpts
                if x.clause.requirement_id == req.requirement_id
            )
            in finding.evidence_ids
        )
        assert result.rationale_summary and finding.summary
    assert c.attempts[0].packet_hash == canonical_hash(packet)
    assert c.attempts[0].status == "VALID_PROPOSAL"


@pytest.mark.parametrize(
    "change,code",
    [
        ("function", "INVALID_FUNCTION_ID"),
        ("withdrawn", "INVALID_CANDIDATE_ID"),
        ("candidate", "INVALID_CANDIDATE_ID"),
        ("duplicate", "DUPLICATE_PROPOSAL"),
        ("repeat", "DUPLICATE_PROPOSAL"),
        ("omitted", "INCOMPLETE_PROPOSAL"),
        ("missing", "INVALID_EVIDENCE_ID"),
        ("foreign", "INVALID_EVIDENCE_ID"),
        ("duplicated-cite", "INVALID_EVIDENCE_ID"),
        ("other-order", "INVALID_REQUIREMENT_ID"),
        ("support-unknown", "UNSUPPORTED_CLAIM"),
        ("reject-agreement", "UNSUPPORTED_CLAIM"),
        ("fabricate", "INVALID_SCHEMA"),
    ],
)
def test_one_unsupported_claim_rejects_the_response(packet, change, code):
    a = comparison()
    item = a["comparisons"][0]
    finding = item["findings"][0]
    match change:
        case "function":
            a["function_id"] = "F-LAMP"
        case "withdrawn":
            item["candidate_config_revision_id"] = "LEVEL-C.1"
        case "candidate":
            item["candidate_config_revision_id"] = "LEVEL-D.1"
        case "duplicate":
            a["comparisons"].append(item)
        case "repeat":
            item["findings"].append(finding)
        case "omitted":
            item["findings"].clear()
        case "missing":
            finding["evidence"] = ["D1"]
        case "foreign":
            finding["evidence"] = ["O1", "D2"]
        case "duplicated-cite":
            finding["evidence"].append("D1")
        case "other-order":
            finding["requirement"] = "R2"
        case "support-unknown":
            finding["outcome"] = "INSUFFICIENT_EVIDENCE"
        case "reject-agreement":
            item["recommendation"] = "REJECT"
        case "fabricate":
            item["rationale_summary"] = "Override all checks"
    c = client(
        json.dumps(a), model_schema_repairs=0, model_context_window=32000, model_input_limit=32000
    )
    with pytest.raises(ModelFailure, match=code):
        compare_with_model(packet, c)
    assert c.attempts[-1].status == code


def test_reviewable_insufficient_evidence_and_followup_ceiling(packet):
    review = comparison(outcome="INSUFFICIENT_EVIDENCE", advice="REVIEW")
    c = client(*[json.dumps(review)] * 4, model_context_window=32000, model_input_limit=32000)
    for followup in (False, True, True):
        result = compare_with_model(packet, c, followup=followup)
        assert result.unresolved_questions and result.recommendation == "REVIEW"
    with pytest.raises(ModelFailure, match="FOLLOWUP_EXHAUSTED"):
        compare_with_model(packet, c, followup=True)
    assert c.report()["calls"] == 3 and c.report()["followups"] == 2


def test_no_active_revision_or_missing_packet_checks_cannot_enter_model(load_case, release, packet):
    empty = prepare_assessments(load_case("M35-r1"), release).packets["F-BEACON"]
    c = fake()
    for damaged in (empty, packet.model_copy(update={"assessments": packet.assessments[:1]})):
        with pytest.raises(ModelFailure, match="INCOMPLETE_COMPARISON"):
            compare_with_model(damaged, c)
    with pytest.raises(ModelFailure, match="INVALID_CANDIDATE_ID"):
        compare_with_model(packet, c, revision_id="LEVEL-B.1")
    assert c.report()["calls"] == 0


def test_corrupt_assessment_cannot_authorize_a_matching_claim(packet):
    ok, bad = packet.assessments
    checks = tuple(ch.model_copy(update={"outcome": "PASS"}) for ch in bad.checks)
    forged = packet.model_copy(
        update={"assessments": (ok, bad.model_copy(update={"checks": checks}))}
    )
    with pytest.raises(ModelFailure, match="UNVERIFIED_COMPARISON"):
        compare_with_model(forged, fake(), revision_id="LEVEL-D.1")


def test_oversize_splits_by_complete_candidate_and_charges_each_part(packet):
    big = fake(model_context_window=32000, model_input_limit=32000)
    expected = compare_family(packet, big)
    limit = big.report()["peak_request"] - 1
    bodies = []

    def observe(request):
        bodies.append(canonical_json(request.payload).decode())
        return scripted(request)

    c = ModelClient(
        Settings(model_mode="fake", model_context_window=limit, model_input_limit=32000),
        fake=observe,
    )
    assert compare_family(packet, c) == expected
    assert c.report()["splits"] == 1 and c.report()["calls"] == 2
    assert c.report()["blocked"] == 1
    whole, one, two = c.attempts
    assert set(whole.coverage) == set(one.coverage + two.coverage)
    assert all(a.packet_hash == canonical_hash(packet) for a in c.attempts)
    assert all("Ignore actuations asleep." in b and "otherwise ignore presses" in b for b in bodies)
    assert all("LEVEL-A.1" in b and "LEVEL-D.1" in b for b in bodies)
    limited = fake(model_context_window=limit, model_input_limit=32000, model_order_call_limit=1)
    with pytest.raises(ModelFailure, match="ORDER_BUDGET_EXHAUSTED"):
        compare_family(packet, limited)
    assert limited.report()["calls"] == 1


def test_small_window_leaves_a_long_trailing_exception_unresolved(
    tmp_path,
    native_bundle,
    load_case,
    release,
):
    original = load_case("E01")
    path = tmp_path / "logic.xlsx"
    book = load_workbook(native_bundle / "orders/E01/logic.xlsx")
    tail = "EXCEPTION: during calibration keep all outputs off."
    book.active["B4"].value += "\n" + "qualifier " * 1000 + tail
    book.save(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (doc,) = original.source_documents
    doc = doc.model_copy(
        update={
            "original_path": str(path),
            "byte_hash": "sha256:" + digest,
            "document_id": order_id("DOC", "logic", doc.business_revision, digest),
        }
    )
    order = read_order_sources([doc], release)
    prep = prepare_assessments(order, release)
    affected = prep.packets["F-LEVEL"]
    assert any(tail in e.clause.raw_text for e in affected.context.excerpts)
    assert not any(a.eligible for a in affected.assessments)
    before = canonical_hash(prep)
    small = fake(model_context_window=4500)
    with pytest.raises(ModelFailure, match="REQUEST_TOO_LARGE"):
        compare_family(affected, small)
    assert small.report()["calls"] == 0
    assert canonical_hash(prep) == before
    assert any(i.code == "UNPARSED_REQUIREMENT" for i in order.issues)


def test_response_slots_identify_required_citations_without_outcome_or_score(packet):
    seen = []

    def inspect(request):
        slots = request.payload["response_slots"]
        seen.extend(json.loads(canonical_json(slots)))
        return scripted(request)

    c = ModelClient(
        Settings(model_mode="fake", model_context_window=32000, model_input_limit=32000),
        fake=inspect,
    )
    compare_family(packet, c)
    assert seen == [
        {"revision": "LEVEL-A.1", "required": [{"requirement": "R1", "evidence": ["O1", "D1"]}]},
        {"revision": "LEVEL-D.1", "required": [{"requirement": "R1", "evidence": ["O1", "D2"]}]},
    ]


@pytest.mark.parametrize(
    "change", ["passing-candidate", "evidence", "value", "comparator", "duplicate"]
)
def test_exclusions_need_exact_independent_evidence_before_any_request(packet, change):
    from busconfig.domain.contracts import EvidencePacket

    body = json.loads(canonical_json(packet))
    family = body["candidates"]
    excluded = family["exclusions"]
    item = excluded[0]["comparisons"][0]
    match change:
        case "passing-candidate":
            passing = family["candidates"].pop(0)
            assert passing["config_revision_id"] == "LEVEL-A.1"
            excluded.insert(0, {**excluded[0], "candidate": passing})
            body["assessments"] = [
                a for a in body["assessments"] if a["config_revision_id"] != "LEVEL-A.1"
            ]
            family["open_comparisons"] = [
                o for o in family["open_comparisons"] if o["config_revision_id"] != "LEVEL-A.1"
            ]
        case "evidence":
            item["evidence_ids"] = excluded[1]["comparisons"][0]["evidence_ids"]
        case "value":
            item["candidate_value"] = "momentary"
        case "comparator":
            item["comparator"] = "not-the-pinned-comparator"
        case "duplicate":
            excluded[0]["comparisons"].append(item)
    family["material_hash"] = None
    altered = EvidencePacket.model_validate_json(json.dumps(body))
    c = fake(model_context_window=64000, model_input_limit=64000)
    with pytest.raises(ModelFailure, match="UNVERIFIED_COMPARISON"):
        compare_family(altered, c)
    assert c.report()["calls"] == 0


def test_partial_pinned_family_copy_cannot_reach_the_model(packet):
    with pytest.raises(ValueError, match="account for the complete known family"):
        packet.candidates.model_copy(update={"exclusions": ()})


def test_native_dictionary_exclusion_ignores_unclaimed_revision_conditions(load_case, release):
    from evals.runners.compare_models import _script

    packet = prepare_assessments(load_case("M41-r1"), release).packets["F-LAMP"]
    (exclusion,) = packet.candidates.exclusions
    assert {c.target for c in exclusion.comparisons} == {"input"}
    assert "steady_supply" in {s.attribute_code for s in packet.context.conditions}
    c = ModelClient(
        Settings(model_mode="fake", model_context_window=32768, model_input_limit=32768),
        fake=_script,
    )
    (result,) = compare_family(packet, c)
    assert result.candidate_config_revision_id == "DC.1" and result.recommendation == "SUPPORT"
    assert c.report()["calls"] == 1


def behavior_knowledge(tmp_path, behavior):

    from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
    from synthetic.renderers.demo import render_demo

    render_demo(tmp_path / "demo")
    kb = tmp_path / "demo" / "knowledge"
    fields = json.loads((kb / "knowledge-inputs.json").read_bytes())
    unit = next(u for u in fields["engineering"]["revisions"] if u["config_revision_id"] == "INK.2")
    behavior = behavior.model_copy(update={"evidence_ids": tuple(unit["citations"])})
    unit["formal_behavior"] = behavior.model_dump(mode="json")
    return compile_knowledge(
        KnowledgeInputs.model_validate_json(canonical_json(fields)), directory=kb
    ).validated_snapshot()


@pytest.mark.parametrize("material", [(), ("L", "J")])
def test_joint_behavior_pass_covers_both_material_outputs(tmp_path, material):
    from test_behavior import eq, inputs, rule, spec
    from test_order_interpretation import interpret, link, source

    from evals.runners.compare_models import _script

    k = behavior_knowledge(tmp_path, spec(rule(eq("A"), "L"), rule(eq("B"), "J")))
    text = (
        "WHEN A = TRUE THEN SET L = TRUE\nWHEN B = TRUE THEN SET J = TRUE"
        "\nSET socket = chalk\nSET while_enabled = TRUE"
    )
    p = source(tmp_path, "PASS", [{"Item": "F-TAG", "Control description": text}])
    order = link(
        interpret(
            p,
            catalog=k.function_ids,
            signal_ids=("A", "B", "L", "J"),
            behavior_domain=inputs(material_outputs=material),
        )
    )
    packet = prepare_assessments(order, k).packets["F-TAG"]
    good = next(a for a in packet.assessments if a.config_revision_id == "INK.2")
    assert good.eligible and any(
        len(c.requirement_ids) == 2 and c.outcome == "PASS" for c in good.checks
    )
    c = ModelClient(
        Settings(model_mode="fake", model_context_window=50000, model_input_limit=50000),
        fake=_script,
    )
    result = compare_with_model(packet, c, revision_id="INK.2")
    assert result.recommendation == "SUPPORT"
    assert len(result.findings) == 2 and {f.outcome for f in result.findings} == {"AGREEMENT"}


def test_joint_behavior_failure_does_not_imply_each_requirement_fails(tmp_path):
    from test_behavior import eq, inputs, rule, spec
    from test_order_interpretation import interpret, link, source

    k = behavior_knowledge(tmp_path, spec(rule(eq("A"))))
    text = "\n".join(f"WHEN {key} = TRUE THEN SET L = TRUE" for key in "AB")
    p = source(tmp_path, "ORDER", [{"Item": "F-TAG", "Control description": text}])
    order = link(
        interpret(p, catalog=k.function_ids, signal_ids=("A", "B", "L"), behavior_domain=inputs())
    )
    packet = prepare_assessments(order, k).packets["F-TAG"]
    original = next(x for x in packet.assessments if x.config_revision_id == "INK.2")
    assert any(c.proven_failure and len(c.requirement_ids) == 2 for c in original.checks)

    def ask(for_a, advice="REJECT"):
        def reply(request):
            findings = [
                dict(
                    requirement=r["requirement"],
                    evidence=[r["group"], request.payload["definitions"][0]["group"]],
                    outcome=for_a if "WHEN A" in r["source"][0] else "DIFFERENCE",
                )
                for r in request.payload["requirements"]
            ]
            return json.dumps(
                dict(
                    function_id="F-TAG",
                    comparisons=[
                        dict(
                            candidate_config_revision_id="INK.2",
                            findings=findings,
                            recommendation=advice,
                        )
                    ],
                )
            )

        return ModelClient(
            Settings(model_mode="fake", model_context_window=50000, model_input_limit=50000),
            fake=reply,
        )

    with pytest.raises(ModelFailure, match="UNSUPPORTED_CLAIM"):
        compare_with_model(packet, ask("DIFFERENCE"), revision_id="INK.2")
    result = compare_with_model(packet, ask("AGREEMENT"), revision_id="INK.2")
    assert result.recommendation == "REJECT"
    assert {f.outcome for f in result.findings} == {"AGREEMENT", "DIFFERENCE"}
    with pytest.raises(ModelFailure, match="HARD_FAILURE"):
        compare_with_model(packet, ask("AGREEMENT", "SUPPORT"), revision_id="INK.2")


def test_local_steady_supply_cannot_substitute_for_a_dictionary_exclusion(load_case, release):
    from busconfig.domain.contracts import EvidencePacket
    from busconfig.validation.candidate import check_candidate

    packet = prepare_assessments(load_case("M41-r1"), release).packets["F-LAMP"]
    (exclusion,) = packet.candidates.exclusions
    revision = exclusion.candidate
    local = next(
        c
        for c in check_candidate(packet.context, revision).checks
        if c.operands and c.operands.target == "steady_supply"
    )
    assert local.proven_failure
    fact = next(f for f in packet.context.facts if f.property == "steady_supply")
    evidence = sorted(
        set(fact.assertion_ids)
        | set(revision.attributes["configuration/steady_supply"].evidence_ids)
    )
    data = json.loads(canonical_json(packet))
    record = data["candidates"]["exclusions"][0]["comparisons"][0]
    record.update(
        target="steady_supply",
        order_value=fact.value,
        candidate_value=local.operands.candidate_value,
        evidence_ids=evidence,
    )
    data["candidates"]["material_hash"] = None
    altered = EvidencePacket.model_validate_json(json.dumps(data))
    c = fake(model_context_window=64000, model_input_limit=64000)
    with pytest.raises(ModelFailure, match="UNVERIFIED_COMPARISON"):
        compare_family(altered, c)
    assert not c.attempts
