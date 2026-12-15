"""Reproduce one v2 Mica review example without changing the v1 inventory."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl.utils import get_column_letter

from synthetic.renderers.fixtures import order_table, save_native

REVISION = "Pebble-R2"
IDENTITY = {"Component ID": "PAD-T", "Function ID": "F-LEVEL", "Location": "roof"}
PINS = {
    "Device": "Overhead key",
    **IDENTITY,
    "Controller endpoint": "CTRL-A/K2.7@R1",
    "Current connection": "DIAL-A",
    "Direction": "IN",
    "Port role": "STEP",
    "Logic description": "FUNCTION F-LEVEL REQUIRED",
    "Prior order connection": "CTRL-B/K2.7@R0",
    "Planned use": "spare",
}
LOGIC = {
    "Item": "Cabin lights",
    **IDENTITY,
    "Control description": "FUNCTION F-LEVEL REQUIRED\nSET sequence = JSON [0,2,4,6,0]",
    "Change indicator": "No change",
    "Baseline revision": "/",
}
SWITCH = {
    "Component": "Ceiling pad",
    **IDENTITY,
    "Functional logic": "FUNCTION F-LEVEL REQUIRED",
    "Physical positions": 2,
    "Mechanism": "momentary",
    "Controlled state sequence": "0/2/4/6/0",
    "Indicator color": "amber",
    "Backlight color": "ice",
    "Switch type": "rocker",
    "Rocker switch ID": "硬线",
    "Network ID": "/",
    "Frame format": "/",
    "Signal ID": "/",
    "Decoding": "/",
}
SCOPES = {"Prior order connection": "HISTORICAL_REFERENCE", "Planned use": "PLANNED_USE"}


def render(output: Path) -> None:
    """Author the raw columns independently of parser and knowledge definitions."""
    if output.exists() or output.is_symlink():
        raise FileExistsError("Choose a new output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        bundle = Path(temp) / "bundle"
        order = bundle / "orders" / "pebble"
        order.mkdir(parents=True)
        inventory = []
        for role, row in (("logic", LOGIC), ("pins", PINS), ("switches", SWITCH)):
            columns = {
                get_column_letter(n): {"header": label, "scope": SCOPES.get(label, "CURRENT_ORDER")}
                for n, label in enumerate(row, 1)
            }
            cells = dict(zip(columns, row.values(), strict=True))
            book, locations = order_table(
                REVISION, role, columns, {"roof": {"row": 4, "cells": cells}}
            )
            path = order / f"{role}.xlsx"
            save_native(book, path)
            inventory.append(
                {
                    "path": path.relative_to(bundle).as_posix(),
                    "role": role,
                    "business_revision": REVISION,
                    "layout_profile": f"mica-{role}-v2",
                    "sha256": sha256(path.read_bytes()).hexdigest(),
                    **locations,
                }
            )
        (bundle / "manifest.json").write_text(
            json.dumps({"files": inventory}, indent=2) + "\n", encoding="utf-8"
        )
        bundle.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    render(parser.parse_args().output)
