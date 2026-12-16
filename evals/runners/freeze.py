"""Rebuild and audit the paper orders without evaluating them."""

from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from evals.runners.references import (
    FAMILIES,
    GOLD,
    ROOT,
    SCENARIOS,
    digest,
    encode,
    locator,
    read_json,
    references,
)
from synthetic.renderers.demo import render_demo
from synthetic.renderers.review import append_order

SNAPSHOT = "b72de19e2b39078f3f45ff955c84628c649ba34fd580885cb3072d602a545132"
KNOWLEDGE = (
    "function-library.docx",
    "library-layout.json",
    "knowledge-inputs.json",
    "reviewed-attributes.xlsx",
    "reviewed-experience.xlsx",
    "composition_templates.yaml",
)


def frozen(split):
    if split not in FAMILIES:
        raise ValueError("Unknown split")
    raw = (GOLD / "freeze.json").read_bytes()
    if digest(raw) != SNAPSHOT:
        raise ValueError("Release reference pins changed")
    return read_json(raw)[split]


def _paper(split):
    if split == "development":
        return {}
    orders = read_json((SCENARIOS / f"{split}.json").read_bytes())
    by_id = {}
    for item in orders:
        if set(item) != {"case_id", "tables"} or item["case_id"] in by_id:
            raise ValueError("Only distinct native inputs may be rendered")
        if set(item["tables"]) - {"logic", "switches", "pins", "trim"}:
            raise ValueError("Unknown native role")
        by_id[item["case_id"]] = item["tables"]
    if set(by_id) != set(references(split)):
        raise ValueError("Order inventory drift")
    return by_id


def _render(split, folder):
    if split not in FAMILIES:
        raise ValueError("Unknown split")
    folder.mkdir(parents=True)
    (folder / "knowledge").mkdir()
    with TemporaryDirectory(dir=folder.parent) as tmp:
        base = Path(tmp) / "mica"
        manifest = read_json(render_demo(base).read_bytes())
        for name in KNOWLEDGE:
            copyfile(base / "knowledge" / name, folder / "knowledge" / name)
        inventory = []
        if split == "development":
            for item in manifest["files"]:
                if not item["path"].startswith("orders/"):
                    continue
                name = item["path"]
                (folder / name).parent.mkdir(exist_ok=True, parents=True)
                copyfile(base / name, folder / name)
                inventory.append(item)
        else:
            for name, tables in _paper(split).items():
                append_order(folder, name, tables, inventory)
    # No split, family, answer, metric, title annotation or review notes.
    items = sorted(inventory, key=lambda v: v["path"])
    (folder / "manifest.json").write_bytes(encode({"files": items}) + b"\n")


def _cells(path, item):
    return read_sheet(path, item)[0]


def read_sheet(path, item):
    """Read the release worksheet independently, including columns with blank values."""
    book = load_workbook(path, read_only=False, data_only=False, keep_links=False)
    try:
        role = item["role"]
        if book.sheetnames != [role]:
            raise ValueError("Unexpected worksheets")
        sheet = book[role]
        header = item["header_row"]
        scopes = {}
        headers = {}
        for field in sheet[header]:
            scope = sheet.cell(header - 1, field.column)
            region = next((r for r in sheet.merged_cells.ranges if scope.coordinate in r), None)
            if region:
                if region.min_row != region.max_row:
                    raise ValueError("Unexpected vertical scope")
                scope = sheet.cell(region.min_row, region.min_col)
            scopes[field.column] = scope.value
            headers[f"{role}/{field.column_letter}"] = dict(
                header=field.value,
                header_cell=field.coordinate,
                scope_text=scope.value,
                scope_cell=scope.coordinate,
                scope_range=str(region) if region else None,
            )
        found = {}
        for row in sheet.iter_rows(min_row=header + 1):
            for cell in row:
                if cell.value is not None:
                    if cell.data_type == "f":
                        raise ValueError("Unexpected formula")
                    found[f"{role}/{role}/{cell.coordinate}"] = (scopes[cell.column], cell.value)
        return found, headers
    finally:
        book.close()


def inspect_bundle(split, folder):
    """Independent readback of scalars, scope headings, locators and trailing lines."""
    gold = references(split)
    paper = _paper(split)
    allowed = {"orders", "knowledge", "manifest.json"}
    if {f.name for f in folder.iterdir()} != allowed or any(
        p.is_symlink() for p in folder.rglob("*")
    ):
        raise ValueError("Unexpected bundle member")
    if {p.name for p in (folder / "orders").iterdir()} != set(gold):
        raise ValueError("Unexpected order inventory")
    manifest = read_json((folder / "manifest.json").read_bytes())
    records = {r["path"]: r for r in manifest["files"]}
    if len(records) != len(manifest["files"]) or set(manifest) != {"files"}:
        raise ValueError("Ambiguous inventory")
    files = {
        p.relative_to(folder).as_posix(): digest(p.read_bytes())
        for p in folder.rglob("*")
        if p.is_file()
    }
    if set(files) != set(records) | {"manifest.json"} | {"knowledge/" + s for s in KNOWLEDGE}:
        raise ValueError("Unlisted native content")
    cases = {}
    for name, case in gold.items():
        found = {}
        documents = {}
        for path, item in records.items():
            if not path.startswith(f"orders/{name}/"):
                continue
            if files[path] != item["sha256"] or path != f"orders/{name}/{item['role']}.xlsx":
                raise ValueError(f"Native file changed for {name}")
            documents[path] = files[path]
            if item["role"] not in ("submission", "parent-decision"):
                found.update(_cells(folder / path, item))
        scope = {locator(e): e["scope"] for e in case["evidence"]}
        if not documents or any(k not in found or found[k][0] != v for k, v in scope.items()):
            raise ValueError(f"Evidence location or scope changed for {name}")
        if paper:
            expected = {
                f"{role}/{role}/{col}{i}": v
                for role, rows in paper[name].items()
                for i, row in enumerate(rows, 4)
                for col, v in row.items()
            }
            if set(scope) != set(expected) or encode(
                {k: v for k, (_, v) in found.items()}
            ) != encode(expected):
                raise ValueError(f"Native value, type or extent changed for {name}")
        cases[name] = dict(
            family=case["family"],
            documents=documents,
            reference=digest(encode(case)),
            native_cells=len(found),
            locators=len(scope),
            links=len(case["links"]),
        )
    source = ROOT / "synthetic/worlds/core.yaml" if not paper else SCENARIOS / f"{split}.json"
    return dict(
        schema="mica-pins-1",
        split=split,
        orders=cases,
        manifest=files["manifest.json"],
        inputs=digest(source.read_bytes()),
        gold=digest((GOLD / f"{split}.json").read_bytes()),
        knowledge={n: files["knowledge/" + n] for n in KNOWLEDGE},
    )


def materialize(split, folder):
    _render(split, folder)
    receipt = inspect_bundle(split, folder)
    if encode(receipt) != encode(frozen(split)):
        raise ValueError("Frozen input or reference mismatch")
    return receipt
