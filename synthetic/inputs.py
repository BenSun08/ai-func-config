"""Read one order and its catalog from the authored input-only fixture directory."""

import hashlib
import re
from copy import deepcopy
from pathlib import Path
from typing import Annotated, Literal, get_args

import yaml
from pydantic import Field

from busconfig.domain.contracts import (
    DomainModel,
    KnowledgeSnapshotId,
    OrderSnapshotId,
    StatementScope,
)


class _WorldLoader(yaml.SafeLoader):
    def compose_mapping_node(self, anchor):
        # Inspect each authored mapping before SafeLoader flattens YAML merges.
        node = super().compose_mapping_node(anchor)
        seen = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode):
                raise ValueError(f"expected a scalar fixture key at {key.start_mark}")
            if key.tag == "tag:yaml.org,2002:merge":
                name = ("<<",)  # Distinct from a quoted literal "<<" field.
            elif key.tag == "tag:yaml.org,2002:value":
                name = "="
            else:
                name = self.construct_object(key)
            if name in seen:
                raise ValueError(f"duplicate YAML mapping key {key.value!r} at {key.start_mark}")
            seen.add(name)
        return node


class _InputManifest(DomainModel):
    world_file: Literal["core.yaml"]
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    knowledge_id: KnowledgeSnapshotId
    order_ids: Annotated[tuple[OrderSnapshotId, ...], Field(min_length=1)]


# These are evaluator annotations. Submitted rows, previous selections and
# reviewed catalog traces are legitimate engineering records and stay intact.
_REFERENCE_FIELDS = {
    "acceptable_plans",
    "answer",
    "answers",
    "case_id",
    "evidence_links",
    "expected",
    "failed_conditions",
    "family_id",
    "gold",
    "ground_truth",
    "outcome",
    "ranks",
    "reference_notes",
    "row_probe",
    "scenario_id",
    "score_probe",
    "scores",
    "split_id",
    "tied_revisions",
}
_COMPACT_REFERENCE_FIELDS = {name.replace("_", "") for name in _REFERENCE_FIELDS}
# Reserve combinations of an evaluator qualifier and an answer type. Require a
# word boundary before the qualifier so "IncorrectConfiguration" stays valid.
_ANSWER_LABEL = re.compile(
    r"(?:^|_)(?:(?:gold|answer)_?(?:key|id|file|path|label)"
    r"|(?:correct|expected|gold|reference|ground_?truth)_?"
    r"(?:answer|choice|config(?:uration)?|decision|issue|link|outcome|plan|rank|resolution|"
    r"result|revision|score|selection)(?:s|_?id)?)"
)
# In prose, require an explicit assignment. A word such as "expected" alone
# can describe an engineering value, even before a colon.
_INLINE_FIELDS = {
    name.replace("_", "")
    for name in _REFERENCE_FIELDS
    if "_" in name or name in {"answer", "answers"}
}


def _check_label(name: str, *, field: bool = True) -> None:
    label = re.sub(r"[\W_]+", "_", name).strip("_")
    compact = label.casefold().replace("_", "")
    # Engineering headers may legitimately describe expected use, voltage, etc.
    if compact in _COMPACT_REFERENCE_FIELDS or _ANSWER_LABEL.match(compact):
        raise ValueError(f"evaluation field in input: {name}")
    # Preserve the original case-insensitive checks as well as camelCase boundaries.
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", label)
    for spelling in (label.casefold(), words.casefold()):
        if (field and spelling.startswith(("answer_", "gold_"))) or _ANSWER_LABEL.search(spelling):
            raise ValueError(f"evaluation field in input: {name}")


def _check_text(text: str) -> None:
    path = text.replace("\\", "/").casefold()
    if "/" in path and {"evals", "gold"}.intersection(path.split("/")):
        raise ValueError("evaluation path in fixture content")
    # Check explicit assignments, such as "Dial — Answer: ...", in titles and
    # cell text alike. Ordinary engineering prose is not a field name.
    for match in re.finditer(r"(?:^|[\n;|—])([\w .-]+)[:：=]", text):
        label = re.sub(r"[\W_]+", "", match[1]).casefold()
        if label in _INLINE_FIELDS or _ANSWER_LABEL.fullmatch(label):
            raise ValueError(f"evaluation field in input: {match[1]}")


def _check_reference_fields(value):
    if isinstance(value, dict):
        for key, child in value.items():
            _check_text(str(key))
            _check_label(str(key))
            # These values join mapping keys in native table and library headings.
            if key in ("header", "name", "knowledge_id"):
                if not isinstance(child, str):
                    raise ValueError(f"expected text for fixture {key}")
                _check_label(child, field=key == "header")
            _check_reference_fields(child)
    elif isinstance(value, list):
        for child in value:
            _check_reference_fields(child)
    elif isinstance(value, str):
        _check_text(value)


def _check_table_scopes(tables):
    # Policy scopes are free text. Only the order worksheets have a scope band.
    if not isinstance(tables, dict):
        raise ValueError("expected fixture table definitions")
    scopes = get_args(StatementScope)
    for table, columns in tables.items():
        if not isinstance(columns, dict):
            raise ValueError(f"expected column definitions in {table}")
        for column, field in columns.items():
            if not isinstance(field, dict) or field.get("scope") not in scopes:
                raise ValueError(f"invalid statement scope for {table}.{column}")


def _read_world(bundle_dir: Path):
    manifest_file = bundle_dir / "manifest.json"
    files = list(bundle_dir.iterdir())
    if {file.name for file in files} != {"manifest.json", "core.yaml"} or any(
        file.is_symlink() or not file.is_file() for file in files
    ):
        raise ValueError("fixture bundle must contain only the input manifest and its world file")
    manifest = _InputManifest.model_validate_json(manifest_file.read_bytes())
    source = (bundle_dir / manifest.world_file).read_bytes()
    if hashlib.sha256(source).hexdigest() != manifest.sha256:
        raise ValueError("fixture world digest differs from manifest")
    world = yaml.load(source, Loader=_WorldLoader)
    _check_reference_fields(world)
    if not isinstance(world, dict) or world.get("knowledge_id") != manifest.knowledge_id:
        raise ValueError("fixture knowledge snapshot differs from manifest")
    _check_table_scopes(world.get("tables"))
    orders = world.get("orders")
    if not isinstance(orders, dict) or sorted(orders) != sorted(manifest.order_ids):
        raise ValueError("fixture order inventory differs from manifest")
    return manifest, world


def _scope_order(world, order_id):
    if order_id not in world["orders"]:
        raise ValueError(f"unknown order: {order_id}")
    return {**world, "orders": {order_id: world["orders"][order_id]}}


def load_order_input(bundle_dir: Path, order_id: str) -> dict:
    """Load a verified catalog and exactly one order."""
    _, world = _read_world(bundle_dir)
    return _scope_order(world, order_id)


def iter_order_inputs(bundle_dir: Path):
    """Render every order from the same verified source bytes and inventory."""
    manifest, world = _read_world(bundle_dir)
    for order_id in manifest.order_ids:
        yield manifest.sha256, order_id, deepcopy(_scope_order(world, order_id))
