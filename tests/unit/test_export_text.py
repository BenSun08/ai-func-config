"""Many catalog rows can cite the same long decision note."""

from collections import defaultdict
from types import SimpleNamespace

from busconfig.export.columns import EVIDENCE, RESULTS
from busconfig.export.text import chunks, decode, encode, physical


def test_duplicate_continuations_keep_one_lossless_copy_per_origin():
    note = "照\n" * 2100 + "x\n" * 60 + "END"
    rows = [{"decision_summary": note} for _ in range(12)]
    rows.append({"decision_summary": note + "2", "review_reason": note})
    report = SimpleNamespace(tables=(rows, [], [], [], []))
    data, tails, *_ = physical(report)
    notes = [r[RESULTS.keys.index("decision_summary")] for r in data]
    assert len(set(notes)) == 2
    fields = [dict(zip(EVIDENCE.keys, r, strict=True)) for r in tails]
    parts = defaultdict(list)
    assert {r["target"] for r in fields} == {"decision_summary", "review_reason"}
    for r in fields:
        assert r["scope"] == RESULTS.title and r["entry_kind"] == "TEXT"
        parts[r["record_id"]].append((r["part"], r["excerpt"]))
    assert len(parts) == 3 and len(tails) == 2 * len(list(chunks(encode(note)))) + len(
        list(chunks(encode(note + "2")))
    )
    joined = {k: "".join(s for _, s in sorted(parts[k])) for k in parts}
    assert [decode(t, joined) for t in notes] == [note] * 12 + [note + "2"]
    assert decode(data[-1][RESULTS.keys.index("review_reason")], joined) == note


def test_newline_heavy_review_notes_have_bounded_lossless_continuations():
    import json

    # One legal review body. Repeat in the results, evidence and event
    # metadata just as the real projection does.
    note = "核实\n" + "\n" * 29990 + "=记录末尾"
    assert len(json.dumps({"reason": note}, ensure_ascii=False).encode()) < 65536
    report = SimpleNamespace(
        tables=(
            [{"review_reason": note}] * 3,
            [dict(entry_kind="HUMAN", reason=note)],
            [],
            [],
            [{"value": note}],
        )
    )
    rows, evidence, _, _, manifest = physical(report)
    parts = defaultdict(list)
    for row in evidence[1:]:
        entry = dict(zip(EVIDENCE.keys, row, strict=True))
        parts[entry["record_id"]].append((entry["part"], entry["excerpt"]))
    combined = {k: "".join(s for _, s in sorted(v)) for k, v in parts.items()}
    assert len(combined) == 3 and len(evidence) - 1 < 420
    assert all(decode(r[RESULTS.keys.index("review_reason")], combined) == note for r in rows)
    assert decode(evidence[0][EVIDENCE.keys.index("reason")], combined) == note
    assert decode(manifest[0][2], combined) == note
    assert encode("first\nsecond") == "first\nsecond"
    assert encode("行\n" * 14) == "行\n" * 14
