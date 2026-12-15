"""Many catalog rows can cite the same long decision note."""

from collections import defaultdict
from types import SimpleNamespace

from busconfig.export.columns import EVIDENCE, RESULTS
from busconfig.export.text import chunks, decode, physical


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
    assert len(parts) == 3 and len(tails) == 2 * len(list(chunks(note))) + len(
        list(chunks(note + "2"))
    )
    joined = {k: "".join(s for _, s in sorted(parts[k])) for k in parts}
    assert [decode(t, joined) for t in notes] == [note] * 12 + [note + "2"]
    assert decode(data[-1][RESULTS.keys.index("review_reason")], joined) == note
