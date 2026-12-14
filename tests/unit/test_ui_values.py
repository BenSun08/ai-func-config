"""Display typed evidence without inferring a missing value."""

from busconfig.ui import presentation as p


def test_explicit_displays_have_distinct_text():
    states = [p.display(v) for v in (0, False, "", "false", "0", None)]
    states.extend(p.display(None, key) for key in ("MISSING", "UNKNOWN", "NOT_APPLICABLE"))
    assert len(set(states)) == len(states)


def test_display_comparison_keeps_literals_and_identifies_differences():
    from types import SimpleNamespace

    candidates = [
        dict(config_revision_id=k, definition=SimpleNamespace(behavior=seq))
        for k, seq in (
            ("A", "\nconfig_id\nA\ndriver\nlinear"),
            ("B", "\nconfig_id\nB\ndriver\nswitched"),
            ("C", "No table here"),
        )
    ]
    assert p._differences(candidates) == [("driver", {"A": "linear", "B": "switched"}, True)]
