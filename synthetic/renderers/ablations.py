"""Render one offline Mica knowledge control from the frozen native inputs."""

import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from busconfig.knowledge.snapshots import LAYOUT_FILE, MANIFEST_FILE, read_input
from synthetic.renderers.fixtures import save_native

# MICA-ENGINEERING-R1 pins all four documents, the layout and the prose review.
_MICA_R1_MANIFEST = "sha256:7ddcc82cdd8ee02aeeef8c03e1b1da3e324149ae154b8374f5f79c238c267d1b"


def _verified_inputs(source):
    if source.is_symlink() or any(p.is_symlink() or not p.is_file() for p in source.iterdir()):
        raise ValueError("Expected regular Mica knowledge files")
    inputs = json.loads(read_input(source / MANIFEST_FILE, _MICA_R1_MANIFEST))
    hashes = {LAYOUT_FILE: inputs["layout_profile_hash"]}
    for role in ("library", "attributes", "experience", "compositions"):
        document = inputs[role]
        hashes[document["original_path"]] = document["byte_hash"]
    if {p.name for p in source.iterdir()} != hashes.keys() | {MANIFEST_FILE}:
        raise ValueError("Unexpected Mica knowledge inventory")
    return inputs, {name: read_input(source / name, pin) for name, pin in hashes.items()}


def _remove_decision_attributes(book):
    definitions = book["AttributeDefinitions"].values
    fields = next(definitions)
    display = {
        row[fields.index("attribute_code")]
        for row in definitions
        if row[fields.index("decision_role")] == "DISPLAY_ONLY"
    }
    sheet = book["ConfigAttributes"]
    code = next(sheet.values).index("attribute_code")
    for row in sheet.iter_rows(min_row=2):
        if row[code].value not in display:
            # Blank whole rows to preserve each surviving assertion's native address.
            for cell in row:
                cell.value = None


def _remove_dependency(book):
    # The workbook contract requires a row. An unconditional note has no executable effect.
    note = dict(
        rule_id="NOTE",
        rule_revision_id="NOTE.1",
        rule_type="INFORMATIONAL",
        condition=None,
        effect=json.dumps({"text": "No decision rules in this control."}),
        priority_category="INFORMATIONAL",
        source_ref="Mica rules control R1",
        basis="Isolate decision rules while retaining the fact registry.",
    )
    header, rule = book["Rules"].rows
    for field, cell in zip(header, rule, strict=True):
        if field.value in note:
            cell.value = note[field.value]


def render_ablation(source: Path, destination: Path, factor: str) -> None:
    """Copy the pinned bundle, changing only the named workbook and its receipt."""
    if factor not in ("attributes", "rules"):
        raise ValueError("Expected attributes or rules")
    destination = destination.parent.resolve() / destination.name
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new ablation directory")
    if destination.is_relative_to(source.resolve()):
        raise ValueError("Keep ablations outside the original knowledge bundle")
    inputs, files = _verified_inputs(source)
    receipt = inputs["attributes" if factor == "attributes" else "experience"]
    name = receipt["original_path"]
    book = load_workbook(BytesIO(files[name]), keep_links=False)
    try:
        if factor == "attributes":
            _remove_decision_attributes(book)
        else:
            _remove_dependency(book)
        buffer = BytesIO()
        save_native(book, buffer)
        files[name] = buffer.getvalue()
    finally:
        book.close()
    receipt["business_revision"] += "-NO-" + factor.upper()
    receipt["byte_hash"] = "sha256:" + sha256(files[name]).hexdigest()
    files[MANIFEST_FILE] = (json.dumps(inputs, indent=2) + "\n").encode()
    destination.mkdir(parents=True)
    for name, data in files.items():
        with (destination / name).open("xb") as stream:
            stream.write(data)
