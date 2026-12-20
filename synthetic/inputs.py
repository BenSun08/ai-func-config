"""Read one order and its catalog from the authored input-only fixture directory."""

import hashlib
import json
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
from busconfig.domain.serialization import parse_representable_decimal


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


def _fixture_decimal(loader, node):
    # Check the scalar before YAML can round it, underflow to zero or emit infinity.
    try:
        return parse_representable_decimal(loader.construct_scalar(node))
    except ValueError as error:
        raise ValueError(f"invalid fixture decimal at {node.start_mark}") from error


_WorldLoader.add_constructor("tag:yaml.org,2002:float", _fixture_decimal)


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
_QUOTED = (
    r"""(?:"(?:[^"\\\r\n]|\\[^\r\n])*"|'(?:[^'\\\r\n]|\\[^\r\n])*'"""
    r"|“[^“”\r\n]*”|‘[^‘’\r\n]*’)"
)
_GAP = r"[^\S\r\n\v\f\x1c-\x1e\x85\u2028\u2029]*"
_QUOTED_MEMBER = re.compile(rf"\[{_GAP}{_QUOTED}{_GAP}\]|\({_GAP}{_QUOTED}{_GAP}\)")
_QUALIFIER = r"\[[^\[\]\r\n]*\]|\([^()\r\n]*\)"
_ASSIGNMENT_PART = re.compile(rf"{_QUALIFIER}|[\[({{.,;，；|—\r\n]")
_MARKER = r"[:：=]"
_QUOTED_KEY = re.compile(rf"(?<!\\)({_QUOTED})\s*(?={_MARKER})")
_AFTER_UNIT = re.compile(rf"{_GAP}{_MARKER}")
_ASSIGNMENT_TOKEN = re.compile(rf"{_QUALIFIER}|{_MARKER}")
# Recognize a unit shape, not an order ID (M31-r1) or a numbered subscript.
_POWER = r"(?:\^[+−-]?\d+|[⁺⁻][⁰¹²³⁴⁵⁶⁷⁸⁹]+)"
_UNIT_ATOM = rf"(?:[^\W\d_]|[°℃℉%‰‱])+(?:{_POWER})?"
_UNIT = rf"\({_GAP}{_UNIT_ATOM}(?:{_GAP}[/·⋅×*]{_GAP}{_UNIT_ATOM})*{_GAP}\)"
_UNIT_SUFFIX = re.compile(_UNIT)
_DECIMAL_READING = re.compile(rf"(?:^|\s)[+−-]?\d*\.\d+(?:[Ee][+−-]?\d+)?(?:{_UNIT_ATOM})?\Z")
# Permit a reading or descriptive text after the unit. A following path
# separator, with or without intervening spaces, still qualifies the field.
_EXPECTATION = re.compile(
    rf"{_GAP}expected{_GAP}{_UNIT}(?=$|\s|{_MARKER})(?!{_GAP}[./\\|—\[(])", re.IGNORECASE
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
            label, words, allow_expected=not qualified and bool(_EXPECTATION.match(name))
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
        unit = _EXPECTATION.match(name, part.start())
        # In a title, the assignment scan also checks the next sentence.
        # A complete quoted key is always a single label.
        next_reading = (
            unit
            and not mapping_key
            and part.start()
            and name[part.start() - 1] == "."
            and part[0][0].isspace()
            and _AFTER_UNIT.match(name, unit.end())
        )
        standalone = not qualified and unit and (line_start or next_reading)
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


def _ends_sentence(parts: list[str], *, measurement: bool) -> bool:
    # A spaced dot can follow a field (input[0]. value) or prose
    # (Print input[0]. Voltage: ...). Look back over adjacent subscripts
    # and numeric suffixes such as the 6 in "See LOAM/J3.6. Expected: ...".
    # A complete decimal reading has one internal dot and no path prefix.
    if (
        measurement
        and len(parts) >= 3
        and parts[-2] == "."
        and (len(parts) == 3 or parts[-4] in ",;，；|—\r\n" or len(parts[-3].split()) > 1)
        and _DECIMAL_READING.search("".join(parts[-3:]))
    ):
        return True
    index = len(parts) - 1
    while index >= 2:
        separator, member = parts[index - 1], parts[index]
        subscript = len(separator) > 1 and not member.strip()
        if not subscript and not (separator == "." and member.isdecimal()):
            break
        index -= 2
    if re.fullmatch(r"[\w-]*", parts[index].strip()) is None:
        return True
    # A complete bracketed reading can precede a new measurement.
    # An actual field before a qualifier still belongs to the path.
    if (
        measurement
        and not parts[index].strip()
        and index + 2 < len(parts)
        and parts[index + 1].startswith(("(", "["))
        and (
            re.search(_MARKER, parts[index + 1])
            or re.match(r"\s*[+−-]?(?:\d|\.\d)", parts[index + 1][1:])
        )
    ):
        return True
    # A short reply can end in "now. Expected (V): ...". An adjacent
    # subscript or a space before the dot still indicates a structured path.
    return (
        measurement
        and index == len(parts) - 1
        and not parts[index][-1:].isspace()
        and (index < 2 or parts[index - 1] != ".")
    )


def _check_assignment(left: str, layout: str) -> None:
    if _reserved_suffix(left):
        raise ValueError("evaluation field in input text")
    # Walk just the trailing path, e.g. input["answer"][0].F-LEVEL or
    # CorrectAnswer (M31-r1). A sentence or intervening prose ends the path.
    parts = []
    start = 0
    for token in _ASSIGNMENT_PART.finditer(layout):
        parts.extend((left[start : token.start()], left[token.start() : token.end()]))
        start = token.end()
    parts.append(left[start:])
    tail = parts.pop()
    qualified = False
    unit_suffix = False
    while parts:
        separator = parts.pop()
        member = tail.strip().strip("'\"‘’“”").strip()
        if separator == "." and re.fullmatch(r"[\w-]+", member):
            measurement = unit_suffix and member.casefold() == "expected"
            if tail[:1].isspace() and _ends_sentence(parts, measurement=measurement):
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


def _member_layout(match: re.Match[str]) -> str:
    # Keep the offsets and the outside delimiters. An interval such as
    # ["[09:00,10:00)"] must not close an enclosing assignment at the ")".
    member = match[0]
    return member[0] + " " * (len(member) - 2) + member[-1]


def _checked_key(match: re.Match[str]) -> str:
    # Decode only the single string that names the field. Other quoting
    # styles and non-JSON strings keep the literal text between quotes.
    quoted = match[1]
    name = quoted[1:-1]
    if quoted.startswith('"'):
        try:
            name = json.loads(quoted)
        except json.JSONDecodeError:
            pass
    if _EVALUATOR_PATH.search(name):
        raise ValueError("evaluation path in fixture content")
    start = match.start()
    while start and match.string[start - 1].isspace():
        start -= 1
    qualified = start > 0 and match.string[start - 1] in "./\\|—"
    _check_label(name, mapping_key=True, qualified=qualified)
    # A checked key occupies one field in the surrounding path. Retain the
    # assignment marker and its context, without rescanning JSON escapes.
    return "field"


def _check_text(text: str, *, mapping_key: bool = False, heading: bool = False) -> None:
    if _EVALUATOR_PATH.search(text):
        raise ValueError("evaluation path in fixture content")
    text = _QUOTED_KEY.sub(_checked_key, text)
    if mapping_key or heading:
        _check_label(text, mapping_key=mapping_key)
    # An inner assignment has the same grammar as the outer one.
    # Scan each disjoint qualifier body with its own assignment boundary.
    # Only a whole quoted member can contain brackets of the same kind.
    pending = [text]
    while pending:
        scope = pending.pop()
        layout = _QUOTED_MEMBER.sub(_member_layout, scope)
        start = 0
        for token in _ASSIGNMENT_TOKEN.finditer(layout):
            if token[0][0] in "[(":
                body = scope[token.start() + 1 : token.end() - 1]
                if re.search(_MARKER, body):
                    pending.append(body)
            else:
                _check_assignment(scope[start : token.start()], layout[start : token.start()])
                start = token.end()


def _check_reference_fields(value):
    if isinstance(value, dict):
        for key, child in value.items():
            _check_text(str(key), mapping_key=True)
            # These values join mapping keys in native table and library headings.
            if key in ("header", "name", "knowledge_id"):
                if not isinstance(child, str):
                    raise ValueError(f"expected text for fixture {key}")
                _check_text(child, heading=True)
            else:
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
