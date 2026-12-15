"""Exercise discovery evidence on real native development captures, before sealing."""

from copy import deepcopy
from functools import cache

import pytest

from evals.runners.acquire import capture
from evals.runners.comparison import signed
from evals.runners.freeze import materialize
from evals.runners.observations import verify_observations
from evals.runners.references import encode, read_json
from synthetic.renderers.review import append_order
from tests.acceptance.test_observed_integrity import _seal_trace


@pytest.fixture(scope="module")
def receipt(tmp_path_factory):
    bundle = tmp_path_factory.mktemp("row-proofs") / "native"
    materialize("development", bundle)
    path = bundle / "manifest.json"
    manifest = read_json(path.read_bytes())
    for name, clue in (("named", "SEND.1"), ("empty", "ZZQ999"), ("compound", "ZZQ-LAMP")):
        row = {"A": "F-X", "B": "FUNCTION F-X REQUIRED\n" + clue}
        append_order(bundle, name, {"logic": [row]}, manifest["files"])
    append_order(
        bundle,
        "broad",
        {"logic": [{"A": "Shelf", "B": "SEND.1 STORE.1 GLINT.1 ZZQ-LAMP"}]},
        manifest["files"],
    )
    append_order(
        bundle,
        "joint",
        {
            "logic": [
                {"A": "F-X", "B": "FUNCTION F-X REQUIRED\nSEND.1"},
                {"A": "F-Y", "B": "FUNCTION F-Y REQUIRED\nZZQ-LAMP"},
                {"A": "Shelf light", "B": "FUNCTION F-LEVEL REQUIRED\nLEVEL-D.1"},
            ],
            "pins": [{"A": "F-X", "B": "ZZQ9", "C": "GLINT.1", "D": "STORE.1", "E": "WAX.1"}],
        },
        manifest["files"],
    )
    path.write_bytes(encode(manifest))

    @cache
    def original(name, policy, limit):
        return capture(bundle, name, policy, limit=limit, audit=False)

    def fresh(name, policy="row", limit=1):
        return deepcopy(original(name, policy, limit))

    return fresh


def test_lower_ranked_real_hits_cannot_replace_the_cutoff_even_in_the_same_pool(receipt):
    record = receipt("M32-r1")
    full = receipt("M32-r1", limit=20)
    verify_observations(record)
    verify_observations(full)
    trace = record["trace"]
    assert signed(encode(trace))["abstentions"] == {"F-LEVEL": "TIE"}
    all_hits = {q["row_id"]: q["hits"] for q in full["trace"]["queries"]}
    for query in trace["queries"]:
        role = query["document"]["role"]
        if role == "switches":
            continue
        other = {"logic": "LEVEL-B.1", "pins": "LEVEL-C.1"}[role]
        hits = all_hits[query["row_id"]]
        assert hits[0] == query["hits"][0]
        lower = next(h for h in hits if h["config_revision_id"] == other)
        assert lower["rank"] > 1
        query["hits"] = [dict(lower, rank=1)]
        query["search"]["passes"][0]["revision_ids"] = [other]
        query["search"]["searched_revision_ids"] = [other]
    trace["scores"] = {"LEVEL-B.1": 0, "LEVEL-C.1": -1, "LEVEL-D.1": 1}
    _seal_trace(record)
    replay = signed(encode(trace))
    assert replay["pool"] == record["observed"]["raw"]
    assert replay["selections"] == {"F-LEVEL": "LEVEL-D.1"}
    with pytest.raises(ValueError):
        verify_observations(record)


@pytest.mark.parametrize(
    "field",
    [
        "confirmed",
        "excluded",
        "tentative",
        "alias",
        "policy",
        "unresolved",
        "extra",
        "sign",
        "sum",
        "cutoff",
        "count",
    ],
)
def test_raw_hits_do_not_establish_ownership_or_independent_evidence(receipt, field):
    record = receipt("complete", limit=20)
    verify_observations(record)
    trace = record["trace"]
    trim = next(q for q in trace["queries"] if q["document"]["role"] == "trim")
    logic = next(q for q in trace["queries"] if q["document"]["role"] == "logic")
    assert trace["confirmed_function_ids"] == ["F-LEVEL"]
    assert trace["raw_revision_ids"] == trace["expanded_revision_ids"]
    if field == "confirmed":
        trace["confirmed_function_ids"].clear()
    elif field == "excluded":
        trace["confirmed_function_ids"].append(trim["resolved_owner"])
        trace["confirmed_function_ids"].sort()
        trace["tentative_function_ids"].remove(trim["resolved_owner"])
    elif field == "tentative":
        trace["tentative_function_ids"].clear()
    elif field == "alias":
        logic["identity_sources"].clear()
    elif field == "policy":
        trim["identity_sources"] = [s for s in trim["identity_sources"] if "FIT" not in s]
        assert len(trim["identity_sources"]) == 1
    elif field == "unresolved":
        trim["search"]["unresolved_function_ids"] = ["F-X"]
    elif field == "extra":
        trace["explorations"] = {"F-X": trim["search"]}
    elif field == "cutoff":
        trace["row_limit"] = 19
        for query in trace["queries"]:
            query["search"]["passes"][0]["limit"] = 19
    elif field == "count":
        trim["matched_revision_count"] = float(trim["matched_revision_count"])
    elif field == "sign":
        logic["hits"][0]["contributions"][0]["sign"] = -1
    else:
        trace["scores"]["LEVEL-A.1"] += 1
    _seal_trace(record)
    with pytest.raises(ValueError):
        verify_observations(record)


@pytest.mark.parametrize("arm", ["function", "hybrid"])
@pytest.mark.parametrize("name", ["named", "empty", "compound"])
def test_named_residual_exploration_visits_the_catalog_but_adds_only_matches(receipt, arm, name):
    record = receipt(name, arm)
    trace = record["trace"]
    search = trace["explorations"]["F-X"]
    first, broad = search["passes"]
    assert (first["limit"], broad["limit"]) == (20, 100)
    assert search["nodes_visited"] == broad["eligible_count"] == 13
    assert (
        trace["expanded_revision_ids"]
        == {
            "named": ["SEND.1"],
            "empty": [],
            "compound": ["DC.1", "PULSE.1"],
        }[name]
    )
    assert (
        trace["tentative_function_ids"]
        == {
            "named": ["F-CALL"],
            "empty": [],
            "compound": ["F-LAMP"],
        }[name]
    )
    if name == "compound":
        assert not first["revision_ids"]
    assert not trace["confirmed_function_ids"]
    assert trace["raw_revision_ids"] == (trace["expanded_revision_ids"] if arm == "hybrid" else [])
    verify_observations(record)
    for change in ("drop", "scope", "owner", "invent", "tentative"):
        altered = deepcopy(record)
        changed = altered["trace"]
        proof = changed["explorations"]["F-X"]
        if change == "drop":
            del changed["explorations"]
        elif change == "scope":
            proof["passes"][1]["revision_ids"].reverse()
        elif change == "owner":
            proof["unresolved_function_ids"] = ["F-Y"]
        elif change == "invent":
            changed["expanded_revision_ids"] = proof["searched_revision_ids"]
            altered["observed"]["expanded"] = changed["expanded_revision_ids"]
        else:
            changed["tentative_function_ids"].append("F-TAG")
        _seal_trace(altered)
        with pytest.raises(ValueError):
            verify_observations(altered)


@pytest.mark.parametrize("change", ["ties", "cutoff", "scope"])
def test_broader_pass_preserves_all_lexical_priorities_and_the_unmatched_suffix(receipt, change):
    record = receipt("broad", "hybrid")
    verify_observations(record)
    (query,) = record["trace"]["queries"]
    hits = query["hits"]
    first, broad = query["search"]["passes"]
    assert 1 < first["eligible_count"] < len(hits) < broad["eligible_count"]
    ids = broad["revision_ids"]
    if change == "scope":
        ids[-2:] = ids[:-3:-1]
    else:
        left, right = (0, 1) if change == "ties" else (1, first["eligible_count"])
        ids[left], ids[right] = ids[right], ids[left]
        hits[left], hits[right] = hits[right], hits[left]
        hits[left]["rank"], hits[right]["rank"] = left + 1, right + 1
        first["revision_ids"] = ids[:1]
    _seal_trace(record)
    signed(encode(record["trace"]))
    with pytest.raises(ValueError):
        verify_observations(record)


def test_named_explorations_group_current_sources_per_owner_even_with_the_same_union(receipt):
    record = receipt("joint", "function")
    verify_observations(record)
    trace = record["trace"]
    assert trace["confirmed_function_ids"] == ["F-LEVEL"]
    assert trace["tentative_function_ids"] == ["F-BEACON", "F-CALL", "F-LAMP"]
    assert not trace["raw_revision_ids"]
    searches = trace["explorations"]
    assert sorted(searches) == ["F-X", "F-Y"]
    assert searches["F-X"]["passes"][0]["revision_ids"] == ["GLINT.1", "SEND.1"]
    assert not searches["F-Y"]["passes"][0]["revision_ids"]
    # STORE.1 is historical, WAX.1 is planned and DC.1/PULSE.1 are broad matches.
    assert set(trace["expanded_revision_ids"]) == {
        "GLINT.1",
        "SEND.1",
        "DC.1",
        "PULSE.1",
        "LEVEL-A.1",
        "LEVEL-B.1",
        "LEVEL-C.1",
        "LEVEL-D.1",
    }
    searches["F-X"], searches["F-Y"] = searches["F-Y"], searches["F-X"]
    for owner, search in searches.items():
        search["unresolved_function_ids"] = [owner]
    _seal_trace(record)
    with pytest.raises(ValueError):
        verify_observations(record)
