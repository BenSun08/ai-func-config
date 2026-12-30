from datetime import date

import pytest
from openpyxl.styles import Font

from busconfig.desktop.boundary import Fault
from busconfig.desktop.intake import extract, replay
from busconfig.desktop.library import catalog, read_library
from busconfig.desktop.storage import digest
from busconfig.desktop.workbooks import ROLES, source, stable
from busconfig.domain.contracts import CandidateAction, ValueState, XlsxLocator
from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.rule_contracts import Comparison, CompiledRule, RuleSet
from busconfig.retrieval.candidates import CatalogIndex
from busconfig.validation.constraints import RuleContext
from synthetic.renderers.desktop import library, order


def save(book, path):
    book.save(path)
    book.close()
    return path


def test_pins_historical_scope_and_reopen(library_client, prism, tmp_path):
    client = library_client
    receipt = client.bind(prism)
    assert receipt["requirements"] == 10 and not receipt["issues"]
    pins = client.rows("inputs")
    assert {d["role"] for d in pins} == set(ROLES)
    assert all(d["parser_version"] and d["business_revision"] == "R1" for d in pins)
    assert len({d["document_id"] for d in pins}) == 4
    assert str(tmp_path) not in str(pins)
    assert len(client.rows("inputs", target="root_demands")) == 9
    assert not client.rows("inputs", target="residual_demands")
    assert len(client.rows("requirements")) == 10
    assert len(client.rows("library", limit=3)) == 18
    clauses = client.rows("requirements", target="clauses")
    historical = [c for c in clauses if c["statement_scope"] == "HISTORICAL_REFERENCE"]
    assert len(historical) == 10 and all(c["requirement_id"] is None for c in historical)
    for row in (clauses[0], clauses[-1]):
        span = row["source_span"]
        [block] = client.rows("evidence", target=span["block_id"])
        assert block["locator"]["sheet"] in ROLES.values()
        a = span["text_span"]
        assert block["raw_text"][a["start"] : a["end"]] == row["raw_text"]
    prior = replay(client.app.store)
    assert len(prior[-1].root_demands) == 9 and len(prior[-1].instances) == 10
    assert not any(f.value == "previous" for f in prior[-1].facts)
    assert client.reopen() == client.state
    assert canonical_json(prior) == canonical_json(replay(client.app.store))


def test_new_release_never_rewrites_prior_extraction(library_client, prism, tmp_path):
    client = library_client
    first = client.bind(prism)
    book = library()
    sheet = book.active
    before = list(sheet.values)
    for number, row in enumerate(reversed(before[2:]), 3):
        for col, value in enumerate(row, 1):
            sheet.cell(number, col).value = value
    client.publish_library(save(book, tmp_path / "shuffled.xlsx"))
    assert "binding" not in client.state
    with pytest.raises(Fault, match="BIND_ORDER_FIRST"):
        replay(client.app.store)
    again = client.bind(prism)
    assert again["generation"] > first["generation"]
    assert again["ledger"] == first["ledger"] and again["binding"] != first["binding"]
    assert client.rows("library")[0]["choice"] == before[-1][3]
    book = library()
    book.active["B3"], book.active["B4"] = "F-OTHER", "F-OTHER"
    client.publish_library(save(book, tmp_path / "other.xlsx"))
    last = client.bind(prism)
    assert last["ledger"] == first["ledger"]
    assert last["unresolved"] or last["issues"]
    assert client.app.store.load(first["binding"])["ledger"] == first["ledger"]


@pytest.mark.parametrize("damage", ["hidden", "strike", "formula", "blank"])
def test_order_uncertainty_remains_visible(library_client, prism, tmp_path, damage):
    book = order("vehicle", "complete")
    cell = book.active["C4"]
    if damage == "hidden":
        book.active.row_dimensions[4].hidden = True
    elif damage == "strike":
        cell.font = Font(strike=True)
    elif damage == "formula":
        cell.value = "=1"
    else:
        cell.value = None
    path = save(book, tmp_path / "damaged.xlsx")
    result = library_client.bind(prism, vehicle=path)
    assert result["issues"] > 0
    assert library_client.rows("inputs", target="issues")
    _, ledger, _, linked = replay(library_client.app.store)
    assert linked.unresolved_items
    assert len(ledger.requirements) < 10


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("D4", "SKY-A.1", "DUPLICATE_CONFIG"),
        ("A4", "电器", "FUNCTION_OWNER"),
        ("F4", "=1", "NON_LITERAL"),
        ("G4", "selected", "INVALID_LIBRARY"),
        ("F4", "设置 sky = 0", "CONDITION_TYPE"),
        ("F4", "unsupported", "INVALID_CONDITION"),
    ],
)
def test_invalid_library_does_not_replace_release(library_client, tmp_path, field, value, reason):
    book = library()
    book.active[field].value = value
    state = library_client.state
    with pytest.raises(Fault, match=reason):
        library_client.publish_library(save(book, tmp_path / "bad.xlsx"))
    assert library_client.state == state


def test_library_unknown_false_zero_blank_and_not_applicable(tmp_path):
    book = library()
    book.active["F3"] = "设置 sky = FALSE\n设置 count = 0\n设置 optional = NOT_APPLICABLE"
    book.active["F4"] = None
    records = read_library(save(book, tmp_path / "values.xlsx"))
    snap = catalog(canonical_hash(records), records)
    first, second = [r for r in snap.config_revisions if r.function_id == "F-SKY"]
    assert first.attributes["configuration/sky"].value is False
    zero = first.attributes["configuration/count"]
    assert type(zero.value) is int and zero.value == 0
    assert first.attributes["configuration/optional"].value_state == ValueState.NOT_APPLICABLE
    assert all(
        a.value_state == ValueState.MISSING and a.value is None for a in second.attributes.values()
    )
    assert records["rows"][1]["condition"] is None
    assert records["rows"][1]["unknown"] == ["count", "optional", "sky"]


def test_missing_wrong_mixed_duplicate_and_corrupt_sources(library_client, prism, tmp_path):
    client = library_client
    client.bind(prism)
    old = client.state
    root = prism / "orders/complete"
    with pytest.raises(Fault, match="FOUR_INPUTS_REQUIRED"):
        extract({})
    with pytest.raises(Fault, match="DUPLICATE_INPUT"):
        client.bind(prism, vehicle=root / "pins.xlsx")
    with pytest.raises(Fault, match="WRONG_WORKSHEET"):
        client.bind(prism, vehicle=root / "pins.xlsx", pins=root / "vehicle.xlsx")
    with pytest.raises(Fault, match="MIXED_ORDERS"):
        client.bind(prism, logic=prism / "orders/alternative/logic.xlsx")
    with pytest.raises(Fault, match="MISSING_FILE"):
        client.bind(prism, logic=tmp_path / "missing.xlsx")
    file = tmp_path / "logic.xlsx"
    file.write_bytes(b"no spreadsheet")
    with pytest.raises(Fault, match="ARCHIVE_INVALID"):
        client.bind(prism, logic=file)
    assert client.state == old
    store = client.app.store
    key = digest((root / "logic.xlsx").read_bytes())
    (store.objects / key[7:]).write_bytes(b"modified")
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        replay(store)


def test_table_sources_and_rules_reach_shared_engine(library_client, prism):
    client = library_client
    client.bind(prism)
    binding, ledger, details, linked = replay(client.app.store)
    snap = catalog(binding["library"], details)
    doc = stable(source(prism / "experience.xlsx", "experience", "experience-v2"), "1")
    locator = XlsxLocator(sheet="经验", cells=("A3",))
    rule = CompiledRule(
        rule_id="TEST",
        revision="1",
        rule_revision_id="TEST.1",
        scope="PRISM",
        effective_from=date(2026, 1, 1),
        effective_through=None,
        condition=Comparison(op="eq", path="F-CALL.call", value="blink"),
        counterexample=Comparison(op="eq", path="F-CALL.call", value="text"),
        action=CandidateAction(
            type="FORBID_CONFIG", function_id="F-GLOW", config_revision_id="GLOW-B.1"
        ),
        priority_category="HARD",
        exceptions=(),
        source_ref="A3",
        basis="Example",
        owner="Engineer",
        review_state="CONFIRMED",
        reviewer="Engineer",
        locator=locator,
        source_block_id=source_block_id(doc, locator),
    )
    rules = RuleSet(
        source=doc,
        fact_paths={"F-CALL.call": "STRING"},
        function_ids=snap.function_ids,
        config_owners={r.config_revision_id: r.function_id for r in snap.config_revisions},
        rules=(rule,),
    )
    released = catalog(binding["library"], details, experience=canonical_hash(rules), rules=rules)
    index = CatalogIndex(released)
    assert index.related_rules({"F-GLOW"})[0].rule_revision_id == rule.rule_revision_id
    revision = index.revisions["GLOW-A.1"]
    material = index.sources.source(revision)
    assert material.document.byte_hash == details["document"]["byte_hash"]
    assert material.body[-1].locator.cells == ("F7",)
    assert material.body[-1].block_id in revision.source_block_ids
    context = RuleContext(linked, released)
    result = context.evaluate({"F-GLOW": "GLOW-B.1"})
    assert result.outcomes[0].outcome == "TRUE"
    assert result.outcomes[0].evidence_ids and result.effects
    with pytest.raises(ValueError, match="membership"):
        released.model_copy(update={"rule_revision_ids": ()})
    with pytest.raises(ValueError, match="exactly one"):
        released.model_copy(update={"sources": released.sources[:-1]})
