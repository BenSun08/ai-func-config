import json
import os
import subprocess
import sys
from collections import Counter
from dataclasses import replace

import pytest
from openpyxl import load_workbook

from evals.desktop.inventory import INVENTORY, validate_inventory
from synthetic.renderers.desktop import CASES, ROLES, inventory, render
from tests.desktop.expected import ALTERNATIVE, COMPLETE, SYSTEMS


def test_prism_repeated_render_and_inventory(tmp_path):
    left, right = (render(tmp_path / name) for name in ("one", "合成 订单"))
    manifest = json.loads((left / "manifest.json").read_bytes())
    assert inventory(left) == manifest == inventory(right)
    assert manifest["systems"] == list(SYSTEMS)
    counts = Counter(item["role"] for item in manifest["files"])
    assert counts == dict.fromkeys(ROLES, len(CASES)) | {
        "library": 1,
        "template": 1,
        "experience": 1,
    }
    with pytest.raises(FileExistsError):
        render(left)
    (right / "orders/complete/human.xlsx").write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="Unexpected"):
        inventory(right)


def test_prism_alternatives_and_source_roles(tmp_path):
    root = render(tmp_path / "demo")

    def rows(name, start=3):
        book = load_workbook(root / f"{name}.xlsx")
        return list(book.active.iter_rows(min_row=start, values_only=True))

    revisions = rows("library")
    assert revisions == rows("template")
    assert len(revisions) == 18
    assert all(row[1] == SYSTEMS[row[0]] and row[-1] is None for row in revisions)
    assert {row[3] for row in revisions} == set(COMPLETE.values()) | set(ALTERNATIVE.values())
    assert rows("experience")[0][5:8] == ("F-GLOW", "GLOW-A.1", "CALL-A.1")
    for case in CASES:
        items = [row for role in ROLES for row in rows(f"orders/{case}/{role}", 4)]
        assert Counter(row[0] for row in items) == dict.fromkeys(COMPLETE, 1) | {"F-SKY": 2}
        assert len({row[1] for row in items}) == 10
        assert all("previous" in row[3] and "previous" not in row[2] for row in items)
        conditions = [row[2].count("设置") for row in items]
        assert (0 in conditions) == (case == "missing")
        assert (2 in conditions) == (case == "conflict")


def test_development_exposure_is_not_blind():
    validate_inventory(INVENTORY)
    [prism] = INVENTORY
    assert set(prism.orders) == set(CASES)
    assert set(prism.counts) == SYSTEMS.keys()
    assert not any(f.split == "reserved" for f in INVENTORY)
    for invalid in [
        (prism, prism),
        (prism, replace(prism, family_id="copy")),
        (replace(prism, split="reserved"),),
        (replace(prism, counts={"车身": (2, 2)}),),
    ]:
        with pytest.raises(ValueError):
            validate_inventory(invalid)


def test_render_with_a_unicode_path_and_a_legacy_console(tmp_path):
    output = tmp_path / "车辆 样例"
    result = subprocess.run(
        [sys.executable, "-m", "synthetic.renderers.desktop", "--output", str(output)],
        capture_output=True,
        check=True,
        env=dict(os.environ, PYTHONIOENCODING="cp1252"),
    )
    assert result.stdout.strip() == b"Prism workbooks created"
    assert inventory(output) == json.loads((output / "manifest.json").read_bytes())


def test_prism_keeps_d00_bytes_with_a_windows_zip_creator(tmp_path, monkeypatch):
    import hashlib
    from zipfile import ZipInfo

    from synthetic.renderers import fixtures

    def windows_entry(name):
        entry = ZipInfo(name)
        entry.create_system = 0
        return entry

    monkeypatch.setattr(fixtures, "ZipInfo", windows_entry)
    file = render(tmp_path / "order") / "manifest.json"
    assert hashlib.sha256(file.read_bytes()).hexdigest() == (
        "1070dbe5c345ce5c0ef1026996b838e20c1fee4818d73a48ae2fbc75b6a01631"
    )
