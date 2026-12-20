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
# Match a complete name after normalizing punctuation and word boundaries.
# In particular, "plan" inside "planetary" is not a field.
_COMPOUND_NAMES = "|".join(
    name.replace("_", "_?") for name in sorted(_REFERENCE_FIELDS) if "_" in name
)
_ANNOTATION = (
    rf"(?:^|_)(?:{_COMPOUND_NAMES}"
    r"|(?:gold|answer)_?(?:key|id|file|path|label)"
    r"|(?:correct|expected|gold|reference|ground_?truth)_?"
    r"(?:answer|choice|config(?:uration)?(?:_?revision)?|decision|issue|link|outcome|"
    r"plan|rank|resolution|"
    r"result|revision|score|selection)(?:s|_?id)?)"
)
_FIELD = re.compile(_ANNOTATION + r"(?=_|$)")
_ASSIGNMENT = re.compile(_ANNOTATION + r"$")
# Single words need a distinct label position, unlike "Press to answer:".
# "Expected: 3 V" can describe an ordinary engineering expectation.
_SINGLE = r"(?:^|[^\w\s]|[\n\r])[^\S\r\n]*(?:answers?|gold|outcome|ranks|scores)"
_SINGLE_ASSIGNMENT = re.compile(_SINGLE + r"$", re.IGNORECASE)
# A title line or a qualified key may itself be a single field. Keep
# ordinary words in e.g. "Press to answer" and "Gold-plated contact".
_SINGLE_FIELD = re.compile(_SINGLE + r"(?=[^\S\r\n]*(?:$|[^\w\s-]|[\n\r]))", re.IGNORECASE)
_FIELD_PART = re.compile(r"[^\r\n./\\|—\[\]()]+")
# Quoted members may contain their own brackets and assignment marks.
# Match the same whole qualifier when locating an assignment and when
# walking the adjacent field. A quote escape consumes one more character.
_QUOTED = r"""(?:"(?:[^"\\\r\n]|\\[^\r\n])*"|'(?:[^'\\\r\n]|\\[^\r\n])*')"""
_QUALIFIER = rf"\[[ \t]*{_QUOTED}[ \t]*\]|\[[^\[\]\r\n]*\]|\([^()\r\n]*\)"
# An unmatched opening delimiter here starts a new fragment. A complete
# subscript has priority, including any spaces or brackets within quotes.
_ASSIGNMENT_PART = re.compile(rf"({_QUALIFIER}|[\[(.,;，；|—\r\n])")
_MARKER = r"[:：=]"
_ASSIGNMENT_TOKEN = re.compile(rf"{_QUALIFIER}|{_MARKER}")
# Recognize a unit shape, not an order ID (M31-r1) or a numbered subscript.
_POWER = r"(?:\^[+−-]?\d+|[⁺⁻][⁰¹²³⁴⁵⁶⁷⁸⁹]+)"
_UNIT_ATOM = rf"(?:[^\W\d_]|[°℃℉%‰‱])+(?:{_POWER})?"
_UNIT = rf"\([ \t]*{_UNIT_ATOM}(?:[ \t]*[/·⋅×*][ \t]*{_UNIT_ATOM})*[ \t]*\)"
_UNIT_SUFFIX = re.compile(_UNIT)
_EXPECTATION = re.compile(
    rf"[ \t]*expected[ \t]*{_UNIT}[ \t]*(?=$|{_MARKER}|[\r\n])", re.IGNORECASE
)
_EVALUATOR_PATH = re.compile(
    r"(?<![\w.-])(?:evals|gold)[/\\]|[/\\](?:evals|gold)(?![\w.-])", re.IGNORECASE
)


def _spellings(text: str) -> tuple[str, str]:
    label = re.sub(r"[\W_]+", "_", text).strip("_")
    # Keep mixed-case words intact as well as trying camelCase and acronym boundaries.
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", label)
    return label.casefold(), words.casefold()


def _reference_name(label: str, words: str, *, allow_expected: bool = False) -> bool:
    # GoldStandard is a reserved name. GOLDSTANDARD is an opaque business ID.
    if allow_expected and label == "expected":
        return False
    return label in _REFERENCE_FIELDS or words == "gold_standard"


def _check_label(name: str, *, mapping_key: bool = False, qualified: bool = False) -> None:
    label, words = _spellings(name)
    if (
        _reference_name(
            label, words, allow_expected=not qualified and bool(_EXPECTATION.fullmatch(name))
        )
        or _SINGLE_FIELD.search(name)
        or _FIELD.search(label)
        or _FIELD.search(words)
        or (mapping_key and name.casefold().startswith(("answer_", "gold_", "answer.", "gold.")))
    ):
        raise ValueError(f"evaluation field in input: {name}")
    # Apply the same exact-name checks to individual lines and path members.
    for part in _FIELD_PART.finditer(name):
        if part[0] == name:
            continue
        # The exception belongs to a complete, standalone measurement.
        # An indexed member keeps its context even after removing the brackets.
        line_start = not part.start() or name[part.start() - 1] in "\r\n"
        standalone = not qualified and line_start and _EXPECTATION.match(name, part.start())
        if _reference_name(*_spellings(part[0]), allow_expected=bool(standalone)):
            raise ValueError(f"evaluation field in input: {name}")


def _reserved_suffix(name: str, *, qualified: bool = False) -> bool:
    name = name.rstrip().rstrip("'\"’”").rstrip()
    label, words = _spellings(name)
    return bool(
        _SINGLE_ASSIGNMENT.search(name)
        or _ASSIGNMENT.search(label)
        or _ASSIGNMENT.search(words)
        or _reference_name(label, words, allow_expected=not qualified)
    )


def _ends_sentence(parts: list[str]) -> bool:
    # A spaced dot can follow a field (input[0]. value) or prose
    # (Print input[0]. Voltage: ...). Look back over adjacent subscripts
    # and numeric suffixes such as the 6 in "See LOAM/J3.6. Expected: ...".
    index = len(parts) - 1
    while index >= 2:
        separator, member = parts[index - 1], parts[index]
        subscript = len(separator) > 1 and not member.strip()
        if not subscript and not (separator == "." and member.isdecimal()):
            break
        index -= 2
    return re.fullmatch(r"[\w-]*", parts[index].strip()) is None


def _check_assignment(left: str) -> None:
    if _reserved_suffix(left):
        raise ValueError("evaluation field in input text")
    # Walk just the trailing path, e.g. input["answer"][0].F-LEVEL or
    # CorrectAnswer (M31-r1). A sentence or intervening prose ends the path.
    parts = _ASSIGNMENT_PART.split(left)
    tail = parts.pop()
    qualified = False
    unit_suffix = False
    while parts:
        separator = parts.pop()
        member = tail.strip().strip("'\"‘’“”").strip()
        if separator == "." and re.fullmatch(r"[\w-]+", member):
            if tail[:1].isspace():
                # "Expected (V)" can also begin a new sentence after a short reply.
                if _ends_sentence(parts) or (unit_suffix and member.casefold() == "expected"):
                    break
            _check_label(member)
        elif len(separator) > 1 and not member:
            _check_label(separator[1:-1], qualified=True)
        else:
            break
        tail = parts.pop()
        unit_suffix = bool(_UNIT_SUFFIX.fullmatch(separator))
        qualified |= not unit_suffix
    if tail != left and _reserved_suffix(tail, qualified=qualified):
        raise ValueError("evaluation field in input text")


def _check_text(text: str) -> None:
    if _EVALUATOR_PATH.search(text):
        raise ValueError("evaluation path in fixture content")
    # An inner assignment has the same grammar as the outer one.
    # Scan each disjoint qualifier body with its own assignment boundary.
    # Only a whole quoted member can contain brackets of the same kind.
    pending = [text]
    while pending:
        scope = pending.pop()
        start = 0
        for token in _ASSIGNMENT_TOKEN.finditer(scope):
            if token[0][0] in "[(":
                if re.search(_MARKER, token[0]):
                    pending.append(token[0][1:-1])
            else:
                _check_assignment(scope[start : token.start()])
                start = token.end()


def _check_reference_fields(value):
    if isinstance(value, dict):
        for key, child in value.items():
            _check_text(str(key))
            _check_label(str(key), mapping_key=True)
            # These values join mapping keys in native table and library headings.
            if key in ("header", "name", "knowledge_id"):
                if not isinstance(child, str):
                    raise ValueError(f"expected text for fixture {key}")
                _check_label(child)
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
