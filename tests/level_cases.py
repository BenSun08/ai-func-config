"""Two synthetic F-LEVEL knowledge variants, each compiled from native reviewed inputs."""

import json
from contextlib import closing
from hashlib import sha256

import pytest
from openpyxl import load_workbook

from busconfig.knowledge.command import compile_command
from busconfig.pipeline import load_release
from synthetic.inputs import iter_order_inputs
from synthetic.renderers import demo, fixtures


def _hash(path):
    return "sha256:" + sha256(path.read_bytes()).hexdigest()


def _author(folder, world, fields=()):
    source = folder / "knowledge"
    source.mkdir()
    fixtures.stage_reviewed_knowledge(folder)
    manifest = source / "knowledge-inputs.json"
    data = json.loads(manifest.read_bytes())
    path = source / data["library"]["original_path"]
    fixtures.save_native(fixtures.library(world), path)
    data["library"]["byte_hash"] = _hash(path)
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(demo, "REVIEWED_DOCX", data["library"]["byte_hash"])
        for key in fields:
            kind = "INTEGER" if key == "positions [1]" else "STRING_ID"
            patch.setitem(demo.FIELDS, key, (kind, "EQ", key))
        demo._author(source, world)
    return manifest, json.loads(manifest.read_bytes())


def _release(manifest, data):
    manifest.write_text(json.dumps(data), encoding="utf-8")
    target = manifest.parent.parent / "compiled"
    assert compile_command(manifest.parent, target, publish=True) == 0
    return load_release(target)


def switch_release(folder, *, signal_fields=None):
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    fields = {
        "positions [1]": 2,
        "indicator_color": "amber",
        "backlight_color": "ice",
        "switch_type": "rocker",
        "connection_mode": "HARDWIRED",
        **(signal_fields or {}),
    }
    for revision in world["functions"]["F-LEVEL"]["revisions"].values():
        revision.update(fields)
    manifest, data = _author(folder, world, fields)
    # The library label carries [1]. Both normalized tables declare it separately.
    path = manifest.parent / data["attributes"]["original_path"]
    with closing(load_workbook(path)) as book:
        for table in ("AttributeDefinitions", "ConfigAttributes"):
            header, *rows = book[table].rows
            keys = [c.value for c in header]
            for row in rows:
                code = row[keys.index("attribute_code")]
                if code.value == "positions [1]":
                    code.value = "positions"
                    row[keys.index("unit")].value = "1"
        fixtures.save_native(book, path)
    data["attributes"]["byte_hash"] = _hash(path)
    return _release(manifest, data)


def lamp_release(folder):
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    level = world["functions"]["F-LEVEL"]
    level["behavior"] += " The lamp L is assigned TRUE when B is TRUE. Otherwise it stays off."
    manifest, data = _author(folder, world)
    for revision in data["engineering"]["revisions"]:
        if revision["function_id"] == "F-LEVEL":
            revision["formal_behavior"] = dict(
                evidence_ids=list(revision["citations"]),
                defaults={"L": False},
                rules=[
                    dict(
                        condition=dict(operator="EQ", signal="B", value=True),
                        output="L",
                        value=True,
                    )
                ],
            )
    return _release(manifest, data)
