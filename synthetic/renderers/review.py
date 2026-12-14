"""Supplementary synthetic orders for the review application."""

import json
from pathlib import Path

from synthetic.renderers import fixtures
from synthetic.renderers.demo import _digest, iter_order_inputs, render_demo

TAG = "Illuminate continuously while enabled. Either driver technology is approved."
COUNT = "Count each press once. Local or announced counting is permitted."
LAMP = "SET input = CALL-EDGE\nSET output = CALL-LIGHT\nSET steady_supply = FALSE"
REST = ("Aisle and desk beacons", "Shelf light", "Stop request", "Call lamp")


def tag_inputs(socket="chalk", *, message=TAG):
    return {
        "logic": [{"A": "Route tag", "B": message}],
        "trim": [{"A": "Route tag", "B": True, "C": socket, "D": "trim desk"}]
        + [{"A": label, "B": False, "D": "trim desk"} for label in REST],
    }


def append_order(folder: Path, name: str, tables: dict, inventory: list):
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    directory = folder / "orders" / name
    directory.mkdir(parents=True)
    revision = f"Mica-{name}-R1"
    for role, cells in tables.items():
        rows = {f"{role}-{i}": {"row": i, "cells": values} for i, values in enumerate(cells, 4)}
        book, locations = fixtures.order_table(revision, role, world["tables"][role], rows)
        path = directory / (role + ".xlsx")
        fixtures.save_native(book, path)
        inventory.append(
            dict(
                path=path.relative_to(folder).as_posix(),
                role=role,
                business_revision=revision,
                layout_profile=f"mica-{role}-v1",
                sha256=_digest(path),
                **locations,
            )
        )


def render_review(output: Path):
    manifest = render_demo(output)
    inventory = json.loads(manifest.read_bytes())
    append_order(output, "review-tag", tag_inputs(), inventory["files"])
    append_order(
        output,
        "review-counter",
        {"logic": [{"A": "Stop request", "B": COUNT}, {"A": "Call lamp", "B": LAMP}]},
        inventory["files"],
    )
    append_order(
        output,
        "review-indicator",
        {
            "logic": [
                {"A": "Route tag", "B": TAG + "\nSET socket = chalk"},
                {"A": "Call lamp", "B": "SET input = supply\nSET steady_supply = TRUE"},
            ]
        },
        inventory["files"],
    )
    append_order(output, "review-gap", tag_inputs("basalt"), inventory["files"])
    append_order(output, "review-missing", tag_inputs(None), inventory["files"])
    append_order(
        output,
        "review-manual",
        tag_inputs("slate", message=TAG + "\nWHEN BUTTON = TRUE THEN SET LAMP = TRUE"),
        inventory["files"],
    )
    inventory["files"].sort(key=lambda item: item["path"])
    manifest.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    return manifest


def render_indicator_rules(folder: Path):
    """A separate reviewed release. An ink tag requires a power indicator."""
    from synthetic.renderers.demo import REVIEWER, RULE_COLUMNS

    path = folder / "knowledge-inputs.json"
    inputs = json.loads(path.read_bytes())
    book = fixtures.workbook()
    effect = dict(
        parent=dict(function_id="F-TAG", config_revision_id="INK.2"),
        function_id="F-LAMP",
        allowed_configs=["DC.1"],
    )
    condition = {"op": "eq", "path": "while_enabled", "value": True}
    fixtures.table(
        book,
        "Rules",
        RULE_COLUMNS,
        [
            (
                "INDICATOR",
                "1",
                "INDICATOR.1",
                "mica",
                "2025-01-01",
                None,
                "REQUIRE_DEPENDENCY",
                condition,
                effect,
                "HARD",
                [],
                "Indicator trial R1",
                "The ink tag needs an always-powered indicator.",
                "Mica bench",
                "CONFIRMED",
                REVIEWER,
                "1.0",
            )
        ],
    )
    doc = inputs["experience"]
    out = folder / "indicator-rules.xlsx"
    fixtures.save_native(book, out)
    doc.update(
        document_id="MICA-INDICATOR-RULES-1",
        original_path=out.name,
        byte_hash="sha256:" + _digest(out),
        business_revision="INDICATOR-1",
    )
    inputs["fact_paths"] = {"while_enabled": "BOOLEAN"}
    path.write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    return path


def render_lamp_demand(folder: Path):
    """An order-side fact triggers a requirement without any dependency edge."""
    from synthetic.renderers.demo import REVIEWER, RULE_COLUMNS

    path = folder / "knowledge-inputs.json"
    inputs = json.loads(path.read_bytes())
    book = fixtures.workbook()
    fixtures.table(
        book,
        "Rules",
        RULE_COLUMNS,
        [
            (
                "LIGHT",
                "1",
                "LIGHT.1",
                "mica",
                "2025-01-01",
                None,
                "REQUIRE_FUNCTION",
                {"op": "eq", "path": "socket", "value": "slate"},
                {"function_id": "F-LAMP"},
                "HARD",
                [],
                "Light trial R1",
                "The slate socket requires a light.",
                "Mica bench",
                "CONFIRMED",
                REVIEWER,
                "1.0",
            )
        ],
    )
    out = folder / "light-rules.xlsx"
    fixtures.save_native(book, out)
    inputs["experience"].update(
        document_id="MICA-LIGHT-RULES-1",
        original_path=out.name,
        byte_hash="sha256:" + _digest(out),
        business_revision="LIGHT-1",
    )
    inputs["fact_paths"] = {"socket": "STRING"}
    path.write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")
    return path


def export_review(output: Path):
    """Keep the historical fixtures and stage only the six pinned files for browser intake."""
    from shutil import copyfile
    from tempfile import TemporaryDirectory

    output.parent.mkdir(exist_ok=True, parents=True)
    if output.exists() or output.is_symlink():
        raise FileExistsError("Choose a fresh directory for the review demonstration")
    with TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp) / "review"
        render_review(folder)
        library = folder / "knowledge"
        inputs = json.loads((library / "knowledge-inputs.json").read_bytes())
        names = ["knowledge-inputs.json", "library-layout.json"]
        names.extend(
            inputs[role]["original_path"]
            for role in ("library", "attributes", "experience", "compositions")
        )
        target = folder / "upload-knowledge"
        target.mkdir()
        for name in names:
            copyfile(library / name, target / name)
        folder.rename(output)
    return output / "manifest.json"


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(export_review(args.output))
    except (ValueError, OSError) as error:
        parser.exit(2, str(error) + "\n")


if __name__ == "__main__":
    main()
