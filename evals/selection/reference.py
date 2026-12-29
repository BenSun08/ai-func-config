"""Read the independent native sheet without seeing any decisions. Retain the union of keys."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Annotated, Self

from lxml import etree
from openpyxl.worksheet.cell_range import CellRange
from pydantic import Field, model_validator

from busconfig.domain.contracts import ArchiveLimits, SourceDocument
from busconfig.ingest.file_guard import read_guarded_archive
from busconfig.ingest.passive_ooxml import check_passive
from busconfig.ingest.xlsx_parser import check_worksheet_work
from busconfig.knowledge.authoring import authoring_book
from evals.desktop.inventory import SYSTEMS
from evals.desktop.protocol import Digest, Model, System, Token, digest, identity

PROFILE = "原生对照-v2"
SHEET = "原生对照"
HEADERS = ("系统", "功能", "配置版本", "人工标记", "正文摘要", "备注")
EMPTY_BODIES = frozenset(identity([a, b]) for a in (None, "") for b in (None, ""))
# Whitespace is a required boundary. Never concatenate a numeric prefix with the name.
NUMBER = r"[0-9]+(?:\.[0-9]+)*"
TITLE = re.compile(rf"({NUMBER})[ \t　]+(\S.*)")
Local = Annotated[str, Field(pattern=rf"^{NUMBER}$", max_length=128)]
Title = Annotated[str, Field(min_length=1, max_length=2048, pattern=r"\S")]
HEAD = (
    "different_order",
    "different_version",
    "different_scope",
    "different_release",
    "unverified_release",
)
STRUCTURAL = (
    "missing_system",
    "unknown_system",
    "invalid_function",
    "invalid_choice",
    "parent_conflict",
    "catalog_only",
    "reference_only",
    "duplicate_choice",
    "missing_choice",
    "extra_choice",
    "function_title",
    "choice_title",
)
ORDER = (
    *HEAD,
    *STRUCTURAL,
    "body_mismatch",
    "missing_body",
    "multiple",
    "unknown_mark",
    "blank",
)


class Revision(Model):
    system: System
    function: Token
    choice: Token
    local_function: Local
    local_choice: Local
    name: Title
    choice_name: Title
    body_digest: Digest
    row: Annotated[int, Field(ge=1)]
    critical: bool = False

    @property
    def key(self):
        return self.system, self.local_function


class Catalog(Model):
    """An independently pinned inventory. Local numbers are only unique inside a system."""

    release: Digest
    version: Token
    scope: Token
    rows: Annotated[tuple[Revision, ...], Field(min_length=1, max_length=10000)]

    @model_validator(mode="after")
    def owners(self) -> Self:
        owners, names = {}, {}
        for r in self.rows:
            if r.body_digest in EMPTY_BODIES:
                raise ValueError("Empty body in registered inventory")
            if (
                owners.setdefault(r.function, r.key) != r.key
                or names.setdefault(r.key, (r.function, r.name, r.critical))
                != (r.function, r.name, r.critical)
                or r.local_choice.rpartition(".")[0] != r.local_function
            ):
                raise ValueError("Conflicting catalog ownership")
        versions = {(r.system, r.local_choice) for r in self.rows}
        if versions.intersection(names):
            raise ValueError("Conflicting catalog ownership")
        for keys in ({r.row for r in self.rows}, {r.choice for r in self.rows}, versions):
            if len(keys) != len(self.rows):
                raise ValueError("Duplicate catalog revision")
        return self

    @classmethod
    def from_release(cls, details, pin, *, critical=()):
        """Project published Word metadata only after checking the complete release bytes."""
        if identity(details) != pin or details.get("profile") != "chapters-v1":
            raise ValueError("Unpinned chapter inventory")
        critical = frozenset(critical)
        rows = []
        for row in details["rows"]:
            body = [row["description"], row["condition"]]
            if (
                any(text is not None and type(text) is not str for text in body)
                or not any(text and text.strip() for text in body)
                or row["body_digest"] != identity(body)
            ):
                raise ValueError("Inconsistent published text")
            rows.append(
                {k: row[k] for k in Revision.model_fields if k != "critical"}
                | {"critical": row["function"] in critical}
            )
        if set(critical) - {r["function"] for r in rows}:
            raise ValueError("Unknown critical group")
        return cls.parse(
            dict(release=pin, version=details["version"], scope=details["scope"], rows=rows)
        )


@dataclass(frozen=True)
class Row:
    line: int
    raw: tuple
    origins: tuple[str, str]
    system: str | None
    local: str | None
    name: str | None
    choice: str | None
    title: str | None

    @property
    def key(self):
        # Unknown identities stay separate. They cannot match or complete another group.
        if self.system not in SYSTEMS or not self.local:
            return self.system, f"?{self.line}"
        return self.system, self.local

    @property
    def mark(self):
        return self.raw[3]

    @property
    def body(self):
        return self.raw[4]

    @property
    def note(self):
        return self.raw[5]


@dataclass(frozen=True)
class Reference:
    pin: str
    order: str
    version: str
    scope: str
    release: str | None
    rows: tuple[Row, ...]


@dataclass(frozen=True)
class Alignment:
    system: str | None
    local: str
    catalog: tuple[Revision, ...]
    reference: tuple[Row, ...]
    reasons: tuple[str, ...]
    label: str | None
    conflicts: tuple[int, ...]
    missing: tuple[str, ...]
    extra: tuple[str, ...]

    @property
    def primary(self):
        return self.reasons[0] if self.reasons else None

    @property
    def structural(self):
        return not set(STRUCTURAL).intersection(self.reasons)


def _title(value):
    match = TITLE.fullmatch(value or "")
    return match.groups() if match and len(match[1]) <= 128 else (None, None)


def _merges(sheet, values):
    """Only actual A/B vertical ranges can propagate an identity. Never copy marks."""
    origins = {}
    with sheet._get_source() as stream:
        for _, el in etree.iterparse(stream, resolve_entities=False, no_network=True):
            tag = etree.QName(el).localname
            if tag in ("conditionalFormatting", "tableParts", "hyperlinks", "drawing"):
                raise ValueError("Unsupported presentation in reference")
            if tag == "mergeCell":
                area = CellRange(el.attrib["ref"])
                if (
                    area.min_col != area.max_col
                    or area.min_col > 2
                    or area.min_row < 3
                    or area.max_row > len(values)
                    or area.min_row == area.max_row
                ):
                    raise ValueError("Invalid reference merge")
                column = area.min_col
                for line in range(area.min_row, area.max_row + 1):
                    origin = area.min_row
                    if column == 2 and (values[line][2] == "/") != (values[origin][2] == "/"):
                        raise ValueError("Merged title changes role")
                    if (
                        (line, column) in origins
                        or not values[origin][column - 1]
                        or (line != origin and values[line][column - 1] is not None)
                    ):
                        raise ValueError("Ambiguous reference merge")
                    origins[line, column] = origin
            el.clear()
    return origins


def _literal(line, column, value):
    if value is None or type(value) is str:
        return value is None or len(value) <= 2048
    # Preserve a mistaken numeric or boolean mark for diagnosis. It never means 是 or 否.
    return (
        line >= 3
        and column == 4
        and (type(value) in (int, bool) or (type(value) is float and isfinite(value)))
    )


def _rows(book):
    if book.workbook.sheetnames != [SHEET] or len(book.workbook.worksheets) != 1:
        raise ValueError("Unexpected reference sheets")
    sheet = book.workbook.worksheets[0]
    rows, problems = book.read_sheet(sheet, len(HEADERS))
    if not 3 <= len(rows) <= 10002 or any(v[1] != "merged cells" for v in problems.values()):
        raise ValueError("Unsafe or empty reference sheet")
    values = {}
    for n, (line, cells, unsafe) in enumerate(rows, 1):
        if (
            line != n
            or unsafe
            or max(cells, default=0) > len(HEADERS)
            or not all(_literal(line, column, x) for column, x in cells.items())
        ):
            raise ValueError(f"Expected contiguous literal reference at row {n}")
        values[line] = tuple(cells.get(i + 1) for i in range(len(HEADERS)))
    profile, order, version, scope, release, spare = values[1]
    if (
        profile != PROFILE
        or not all(v and v.strip() for v in (order, version, scope))
        or spare is not None
        or values[2] != HEADERS
    ):
        raise ValueError("Invalid native reference profile")
    origins = _merges(sheet, values)
    parsed = []
    for n in range(3, len(values) + 1):
        a, b = (origins.get((n, c), n) for c in (1, 2))
        system, function = values[a][0], values[b][1]
        if system != values[origins.get((b, 1), b)][0]:
            raise ValueError("Function merge crosses a system boundary")
        key, name = _title(function)
        raw = values[n]
        if raw[2] == "/":
            choice, title = key, name
            key, name = (choice or "").rpartition(".")[0] or None, None
        else:
            choice, title = _title(raw[2])
        parsed.append(Row(n, raw, (f"A{a}", f"B{b}"), system, key, name, choice, title))
    return order, version, scope, release, tuple(parsed)


def read_reference(path: Path, *, expected_pin: Digest | None = None) -> Reference:
    """Require any previously retained byte pin before decoding the workbook."""
    limits = ArchiveLimits()
    if (
        path.is_symlink()
        or any(p.is_symlink() or p.is_junction() for p in path.parents)
        or not path.is_file()
        or path.stat().st_size > limits.max_file_bytes
    ):
        raise ValueError("Invalid reference file")
    if expected_pin is None:
        with path.open("rb") as stream:
            expected_pin = digest(stream.read(limits.max_file_bytes + 1))
    source = SourceDocument(
        document_id="H-" + expected_pin[7:],
        role="reference",
        original_path=str(path),
        byte_hash=expected_pin,
        layout_profile="reference-native-v2",
        parser_version="alignment-v2",
        business_revision="pending",
    )
    payload = read_guarded_archive(source, limits)
    check_passive(payload, limits, literal_only=True)
    check_worksheet_work(payload, limits, dense_rows=True, order=True)
    with authoring_book(source) as book:
        return Reference(expected_pin, *_rows(book))


def reconcile(catalog: Catalog, human: Reference, *, order: str) -> tuple[Alignment, ...]:
    """Compare complete groups in the union, independently of any observed choice."""
    header = set()
    if order != human.order:
        header.add("different_order")
    if catalog.version != human.version:
        header.add("different_version")
    if catalog.scope != human.scope:
        header.add("different_scope")
    if human.release is None:
        header.add("unverified_release")
    elif catalog.release != human.release:
        header.add("different_release")
    released, given, conflicts = defaultdict(list), defaultdict(list), defaultdict(set)
    versions = {(r.system, r.local_choice): r for r in catalog.rows}
    occurrences = Counter()
    for r in sorted(catalog.rows, key=lambda r: r.row):
        released[r.key].append(r)
    for row in human.rows:
        given[row.key].append(row)
        if row.choice:
            if row.system in SYSTEMS:
                occurrences[row.system, row.choice] += 1
            parent = row.choice.rpartition(".")[0]
            if parent != row.local:
                conflicts[row.key].add(row.line)
                conflicts[row.system, parent].add(row.line)
    # A reference cannot use one local number as both a function and a revision.
    # Mark both roles, even if one side appears only in the human inventory.
    dual_roles = occurrences.keys() & given.keys()
    for row in human.rows:
        if row.key in dual_roles or (row.system, row.choice) in dual_roles:
            conflicts[row.key].add(row.line)
    result = []
    for key in dict.fromkeys([*released, *given]):
        expected = {r.local_choice: r for r in released[key]}
        rows = given[key]
        reasons = set(header)
        if not expected:
            reasons.add("reference_only")
        if not rows:
            reasons.add("catalog_only")
        if conflicts[key]:
            reasons.add("parent_conflict")
        keys = {row.choice for row in rows if row.choice}
        missing, extra = expected.keys() - keys, keys - expected.keys()
        if any(occurrences[key[0], choice] > 1 for choice in keys):
            reasons.add("duplicate_choice")
        if rows and missing:
            reasons.add("missing_choice")
        if expected and extra:
            reasons.add("extra_choice")
        for row in rows:
            if not row.system:
                reasons.add("missing_system")
            elif row.system not in SYSTEMS:
                reasons.add("unknown_system")
            if not row.local:
                reasons.add("invalid_function")
            if not row.choice:
                reasons.add("invalid_choice")
            if row.mark is None:
                reasons.add("blank")
            elif row.mark not in ("是", "否"):
                reasons.add("unknown_mark")
            if not row.body:
                reasons.add("missing_body")
            if expected and row.name and row.name != released[key][0].name:
                reasons.add("function_title")
            if candidate := versions.get((row.system, row.choice)):
                if row.title != candidate.choice_name:
                    reasons.add("choice_title")
                if row.body and row.body != candidate.body_digest:
                    reasons.add("body_mismatch")
        selected = [r.choice for r in rows if r.mark == "是"]
        if len(selected) > 1:
            reasons.add("multiple")
        reasons = tuple(reason for reason in ORDER if reason in reasons)
        label = expected[selected[0]].choice if selected and not reasons else None
        result.append(
            Alignment(
                *key,
                tuple(released[key]),
                tuple(rows),
                reasons,
                label,
                tuple(sorted(conflicts[key])),
                tuple(sorted(missing)),
                tuple(sorted(extra)),
            )
        )
    return tuple(result)
