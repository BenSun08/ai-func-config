"""Import normalized library attribute assertions. All results are drafts."""

import json
from collections import Counter, defaultdict
from itertools import groupby
from typing import Literal
from zipfile import BadZipFile

from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError

from busconfig.domain.contracts import (
    AttributeSpec,
    AttributeValue,
    CatalogConfiguration,
    DocxLayoutProfile,
    DocxLocator,
    DomainModel,
    Identifier,
    Nonblank,
    ParseResult,
    SourceBlock,
    SourceDocument,
    ValueState,
    VersionedModel,
    XlsxLocator,
)
from busconfig.domain.invariants import validate_source_ids
from busconfig.domain.serialization import (
    canonical_json,
    parse_representable_decimal,
    reject_duplicate_json_keys,
)
from busconfig.ingest.docx_parser import validate_effective_docx_blocks
from busconfig.knowledge.authoring import authoring_book

TYPES = {
    "BOOLEAN": {"EQ"},
    "INTEGER": {"EQ", "RANGE_WITHIN"},
    "DECIMAL": {"EQ", "RANGE_WITHIN"},
    "ENUM": {"EQ", "ONE_OF"},
    "STRING_ID": {"EQ"},
    "ORDERED_SEQUENCE": {"SEQUENCE_EQUALS"},
    "SET": {"SET_EQUALS", "SET_CONTAINS"},
    "BINDING_LIST": {"SET_EQUALS", "SET_CONTAINS"},
    "BEHAVIOR_REFERENCE": {"EQ"},
}


class AttributeDefinition(VersionedModel):
    attribute_code: Identifier
    value_type: str
    unit: Nonblank | None
    domain: tuple[str, ...] | None
    applicability_predicate: Literal["always"]
    comparison_operator: str
    decision_role: Literal["REQUIRED_CONDITION", "PREFERENCE", "DISPLAY_ONLY"]
    order_evidence_hints: Nonblank
    definition_evidence: Nonblank
    missing_policy: Literal["UNKNOWN"]

    def comparison_spec(self, scope: str, *, binding_fields=()) -> AttributeSpec:
        """Project the same reviewed contract for publication and order evidence."""
        return AttributeSpec(
            attribute_code=self.attribute_code,
            scope=scope,
            value_type=self.value_type,
            comparison_operator=self.comparison_operator,
            decision_role=self.decision_role,
            unit=self.unit,
            domain=self.domain,
            binding_fields=binding_fields,
        )


class AttributeAssertion(AttributeValue, CatalogConfiguration):
    schema_version: Literal["1.0"]
    function_id: Identifier
    attribute_code: Identifier
    scope: Identifier
    unit: Nonblank | None
    reviewer: Nonblank
    body_block: SourceBlock
    sheet_locator: XlsxLocator


class ImportIssue(DomainModel):
    code: str
    location: str
    message: str
    evidence_ids: tuple[Identifier, ...] = ()


class AttributeImportReport(VersionedModel):
    workbook: SourceDocument
    library: SourceDocument
    definitions: tuple[AttributeDefinition, ...]
    assertions: tuple[AttributeAssertion, ...]
    issues: tuple[ImportIssue, ...]

    @property
    def blocked(self) -> bool:
        return bool(self.issues)


COLUMNS = (
    "function_id",
    "config_revision_id",
    "attribute_code",
    "scope",
    "unit",
    "value_state",
    "value",
    "review_state",
    "reviewer",
    "document_id",
    "document_revision",
    "document_hash",
    "source_path",
    "schema_version",
)


class _Invalid(ValueError):
    def __init__(self, code, message, evidence=()):
        self.code = code
        self.evidence = evidence
        super().__init__(message)


def authoring_locator(sheet, row, width):
    return XlsxLocator(
        sheet=sheet, cells=tuple(f"{get_column_letter(col)}{row}" for col in range(1, width + 1))
    )


def validate_authoring_locator(locator, sheet, width):
    first = locator.cells[0]
    if not first.startswith("A") or not first[1:].isdigit():
        raise ValueError("Expected a complete authoring row beginning in column A")
    row = int(first[1:])
    if row < 2 or row > 1048576 or locator != authoring_locator(sheet, row, width):
        raise ValueError("Invalid native authoring row locator")


class AuthoringReviewRequired(ValueError):
    """Keep native review locations when an all-or-nothing rule compilation fails."""

    def __init__(self, issues):
        self.issues = tuple(issues)
        super().__init__(issues[0].message)


def read_authoring_rows(authoring, name, columns, issues):
    """Read a normalized authoring sheet by exact headers and flag formula/error rows."""

    def reject(code, location, message):
        raise AuthoringReviewRequired(
            [
                ImportIssue(
                    code=code,
                    location=location,
                    message=message,
                    evidence_ids=(authoring.document_id,),
                )
            ]
        )

    book = authoring.workbook
    if name not in {sheet.title for sheet in book.worksheets}:
        reject("INVALID_SHEET", name, f"Missing {name}")
    rows, problems = authoring.read_sheet(book[name], len(columns))
    for location, reason in dict.fromkeys(problems.values()):
        issues.append(
            ImportIssue(
                code="PARSE_INCOMPLETE",
                location=location,
                message=(
                    f"{location}: {reason}. Review the original and resubmit confirmed values "
                    "without hidden or struck formatting."
                ),
                evidence_ids=(authoring.document_id,),
            )
        )
    if 1 in problems:
        return [], set(problems)
    first = rows[0][1] if rows and rows[0][0] == 1 else {}
    header = [first.get(index) for index in range(1, len(columns) + 1)]
    if len(first) != len(columns) or set(header) != set(columns):
        reject("INVALID_HEADERS", f"{name}!1", f"{name} requires each named column exactly once")
    records = []
    for number, cells, unsafe in rows[1:]:
        if max(cells) > len(header):
            reject(
                "INVALID_HEADERS",
                f"{name}!{number}",
                f"Extra data outside {name} header at row {number}",
            )
        row = {field: cells.get(i) for i, field in enumerate(header, 1)}
        records.append((number, row, unsafe))
    if not records:
        issues.append(
            ImportIssue(
                code="EMPTY_SHEET",
                location=name,
                message="No authoring rows",
                evidence_ids=(authoring.document_id,),
            )
        )
    return records, set(problems)


def _definition(row):
    raw = row["domain"]
    if raw is not None:
        domain = json.loads(raw)
        if not isinstance(domain, list) or not all(
            isinstance(v, str) and v.strip() for v in domain
        ):
            raise ValueError("domain requires a JSON array of enum names")
        row = dict(row, domain=tuple(domain))
    d = AttributeDefinition(**row)
    _validate_definition(d)
    return d


def _validate_definition(d):
    if d.comparison_operator not in TYPES.get(d.value_type, ()):
        raise ValueError("Unsupported comparison for this value type")
    if d.unit is not None and d.value_type not in {"INTEGER", "DECIMAL"}:
        raise ValueError("Only numeric definitions may declare a unit")
    if d.value_type == "ENUM":
        if not d.domain or len(d.domain) != len(set(d.domain)):
            raise ValueError("An enum needs distinct domain members")
    elif d.domain is not None:
        raise ValueError("Explicit domain lists are supported for enums only")


def _typed(value, definition, *, native_text=False):
    kind = definition.value_type
    if native_text and kind == "BOOLEAN" and value in ("True", "False", "true", "false"):
        value = value.lower() == "true"
    elif native_text and kind in ("INTEGER", "DECIMAL"):
        value = json.loads(value, parse_float=parse_representable_decimal)
    if kind in {"ORDERED_SEQUENCE", "SET", "BINDING_LIST"}:
        reject_duplicate_json_keys(value)
        value = json.loads(value, parse_float=parse_representable_decimal)
        if not isinstance(value, list) or any(item is None for item in value):
            raise ValueError("A JSON array of non-null members is required")
        if kind == "BINDING_LIST" and not all(isinstance(v, dict) and v for v in value):
            raise ValueError("Each binding must preserve its named associations")
        if kind != "ORDERED_SEQUENCE":
            if len({canonical_json(item) for item in value}) != len(value):
                raise ValueError("Set members must be unique")
            value.sort(key=canonical_json)
        return value
    if kind == "BOOLEAN":
        valid = type(value) is bool
    elif kind == "INTEGER":
        valid = type(value) is int
    elif kind == "DECIMAL":
        valid = type(value) in (int, float)
    else:
        valid = isinstance(value, str) and bool(value.strip())
        if definition.domain:
            valid = valid and value in definition.domain
    if not valid:
        raise ValueError(f"Value does not match {kind}")
    return value


def _paragraph_path(block):
    path = block.locator.xml_path
    declared = block.formatting.get("paragraph_path")
    if block.formatting.get("kind") == "run":
        # Inline insertions have a wrapper between the physical paragraph and run.
        parent, marker, tail = path.rpartition("/w:p[")
        index, end, _ = tail.partition("]/")
        if not marker or not end or declared != f"{parent}/w:p[{index}]":
            raise ValueError("Run paragraph differs from its native locator")
        return declared
    if declared is not None:
        raise ValueError("Only runs may declare a paragraph path")
    return path


def effective_paragraphs(body):
    """Join current Word runs in source order without changing the cited blocks."""
    for _, runs in groupby(body, _paragraph_path):
        yield "".join(b.raw_text for b in runs)


def _body_fact(body, row, definition, *, prior_v2=False):
    # A simple two-cell library row binds a scoped field label to one value.
    # Taking only the cited text could corroborate an unrelated equal value.
    label = row["attribute_code"]
    if "/" in label or not isinstance(row["scope"], str) or "/" in row["scope"]:
        raise ValueError("A scope and an attribute code must be separate identifiers")
    if row["scope"] != "configuration":
        label = f"{row['scope']}/{label}"
    cells = defaultdict(lambda: defaultdict(list))
    for block in body:
        loc = block.locator
        if loc.cell is not None and block.formatting.get("kind") in {"paragraph", "run"}:
            _, c = loc.cell
            table_row, marker, _ = loc.xml_path.rpartition("/w:tc[")
            if marker:
                cells[table_row][c].append(block)
    matches = []
    for pair in cells.values():
        # The previous v2 compiler matched runs separately. This interpretation
        # is used only for checking the evidence of an existing installation.
        cell = pair.get(0, ())
        labels = tuple(b.raw_text for b in cell) if prior_v2 else tuple(effective_paragraphs(cell))
        if any(field.partition(" [")[0] == label for field in labels):
            matches.append((pair, labels))
    if len(matches) == 1:
        pair, labels = matches[0]
        # The source path still has to identify a single current value block.
        if set(pair) == {0, 1} and len(labels) == len(pair[1]) == 1:
            field = labels[0]
            if definition.value_type in {"INTEGER", "DECIMAL"}:
                # A native suffix (emit_delay_ms) or an explicit unit (ratio [1])
                # attests the unit independently of the two workbook columns.
                unit = definition.unit
                if field != f"{label} [{unit or '1'}]" and not (
                    unit and field == label and label.endswith("_" + unit)
                ):
                    raise _Invalid(
                        "BODY_UNIT_MISMATCH",
                        "Unit differs from the native field",
                        tuple(b.block_id for b in pair[0]),
                    )
            elif field != label:
                raise ValueError("Expected the exact native field label")
            block = pair[1][0]
            if block.locator.xml_path == row["source_path"]:
                return block
    raise _Invalid("BODY_SOURCE_UNRESOLVED", "Expected one exact scoped library field and locator")


def _assertion(row, index, definitions, units, library, bodies):
    unit = units.get(row["config_revision_id"])
    if unit is None or unit.function_id != row["function_id"]:
        raise _Invalid("CONFIG_OWNER_OR_REVISION_INVALID", "Supply the library owner and revision")
    d = definitions.get(row["attribute_code"])
    if d is None or d.unit != row["unit"]:
        raise ValueError("Unknown attribute or unit differs from its definition")
    if row["review_state"] != "CONFIRMED" or row["value_state"] == "CONFLICT":
        raise _Invalid("ATTRIBUTE_REVIEW_REQUIRED", "Review the attribute and resolve conflicts")
    doc = library.document
    if (row["document_id"], row["document_revision"], row["document_hash"]) != (
        doc.document_id,
        doc.business_revision,
        doc.byte_hash,
    ):
        raise _Invalid("LIBRARY_SOURCE_MISMATCH", "Cite the pinned library ID, revision and hash")
    if unit.config_revision_id not in bodies:
        bodies[unit.config_revision_id] = library.effective_configuration_body(
            unit.configuration_heading_id
        )
    block = _body_fact(bodies[unit.config_revision_id], row, d)
    state = ValueState(row["value_state"])
    value = _check_body_value(block, d, state, row["value"], from_workbook=True)
    return AttributeAssertion(
        schema_version=row["schema_version"],
        function_id=unit.function_id,
        config_revision_id=unit.config_revision_id,
        configuration_id=unit.configuration_id,
        revision=unit.revision,
        lifecycle=unit.lifecycle,
        attribute_code=d.attribute_code,
        unit=d.unit,
        scope=row["scope"],
        value_state=state,
        value=value,
        reviewer=row["reviewer"],
        review_state=row["review_state"],
        evidence_ids=(block.block_id,),
        body_block=block,
        sheet_locator=authoring_locator("ConfigAttributes", index, len(COLUMNS)),
    )


def _check_body_value(block, d, state, value, *, from_workbook=False):
    if state == ValueState.KNOWN:
        if block.raw_text in {"MISSING", "NOT_APPLICABLE"}:
            raise _Invalid(
                "ATTRIBUTE_BODY_DISAGREEMENT",
                "Native state marker cannot corroborate a known value",
                (block.block_id,),
            )
        if from_workbook:
            value = _typed(value, d)
        expected = _typed(block.raw_text, d, native_text=True)
        matches = (
            type(value) in (int, float) and value == expected
            if d.value_type == "DECIMAL"
            else canonical_json(value) == canonical_json(expected)
        )
    else:
        if value is not None:
            raise ValueError("Only KNOWN can carry a value")
        matches = (
            block.raw_text in {"", "MISSING"}
            if state == ValueState.MISSING
            else block.raw_text == "NOT_APPLICABLE"
        )
    if not matches:
        raise _Invalid(
            "ATTRIBUTE_BODY_DISAGREEMENT",
            "Indexed value differs from effective body",
            (block.block_id,),
        )
    return value


def validate_attribute_sources(report, library, *, prior_v2=False):
    """Recheck stored assertions against the complete effective library on replay."""
    definitions = {d.attribute_code: d for d in report.definitions}
    if not definitions or len(definitions) != len(report.definitions) or not report.assertions:
        raise ValueError("Missing or duplicate reviewed attribute definitions or assertions")
    for definition in definitions.values():
        _validate_definition(definition)
    units = {u.config_revision_id: u for u in library.configurations}
    seen = set()
    bodies = {}
    for fact in report.assertions:
        validate_authoring_locator(fact.sheet_locator, "ConfigAttributes", len(COLUMNS))
        key = (fact.config_revision_id, fact.scope, fact.attribute_code)
        unit = units.get(fact.config_revision_id)
        definition = definitions.get(fact.attribute_code)
        if (
            key in seen
            or unit is None
            or definition is None
            or fact.unit != definition.unit
            or (fact.configuration_id, fact.function_id, fact.revision, fact.lifecycle)
            != (unit.configuration_id, unit.function_id, unit.revision, unit.lifecycle)
            or fact.review_state != "CONFIRMED"
            or fact.value_state == ValueState.CONFLICT
            or not isinstance(fact.body_block.locator, DocxLocator)
        ):
            raise ValueError("Invalid reviewed attribute or source membership")
        seen.add(key)
        if unit.config_revision_id not in bodies:
            bodies[unit.config_revision_id] = library.effective_configuration_body(
                unit.configuration_heading_id
            )
        block = _body_fact(
            bodies[unit.config_revision_id],
            {
                "attribute_code": fact.attribute_code,
                "scope": fact.scope,
                "source_path": fact.body_block.locator.xml_path,
            },
            definition,
            prior_v2=prior_v2,
        )
        if block != fact.body_block or fact.evidence_ids != (block.block_id,):
            raise ValueError("Attribute evidence differs from the effective library block")
        _check_body_value(block, definition, fact.value_state, fact.value)


def _validated_rows(rows, key_fields, sheet, validate, issues):
    # Count before validation so even a malformed duplicate cannot select a winner.
    def key(row):
        return tuple(row[field] for field in key_fields)

    records, unresolved = rows
    counts = Counter(key(row) for _, row, _ in records)
    accepted = []
    for index, row, unsafe in records:
        if 1 in unresolved or index in unresolved:
            continue
        try:
            if counts[key(row)] > 1:
                raise _Invalid("DUPLICATE_ATTRIBUTE", "Each attribute key must be unique")
            if unsafe:
                raise ValueError("Formulas and error cells are unsupported in authoring rows")
            accepted.append(validate(row, index))
        except (ValueError, TypeError, RecursionError) as exc:
            code = exc.code if isinstance(exc, _Invalid) else "INVALID_ATTRIBUTE_ROW"
            evidence = exc.evidence if isinstance(exc, _Invalid) else ()
            message = (
                "Invalid fields: " + ", ".join(".".join(map(str, e["loc"])) for e in exc.errors())
                if isinstance(exc, ValidationError)
                else str(exc)
            )
            issues.append(
                ImportIssue(
                    code=code, location=f"{sheet}!{index}", message=message, evidence_ids=evidence
                )
            )
    return accepted


def import_attributes(
    workbook: SourceDocument, library: ParseResult, *, profile: DocxLayoutProfile | None = None
) -> AttributeImportReport:
    """Validate the attribute portion of a draft. Never publishes or changes order facts."""
    issues = []
    definitions = []
    assertions = []
    try:
        if (workbook.role, workbook.layout_profile, workbook.parser_version) != (
            "attributes",
            "config-attributes-v1",
            "attributes-v1",
        ):
            raise _Invalid("ATTRIBUTE_PROFILE_INVALID", "Expected the v1 attribute import profile")
        if (
            library.document.role != "function-library"
            or not library.completeness.complete
            or library.effective_content_policy != "WORD_FINAL"
            or any(issue.severity == "BLOCKING" for issue in library.issues)
        ):
            raise _Invalid("LIBRARY_UNRESOLVED", "Supply a complete effective function library")
        validate_source_ids([workbook, library.document], list(library.source_blocks))
        try:
            validate_effective_docx_blocks(library, profile)
        except ValueError as exc:
            raise _Invalid("LIBRARY_UNRESOLVED", str(exc)) from exc
        units = {u.config_revision_id: u for u in library.configurations}
        with authoring_book(workbook) as book:
            rows = read_authoring_rows(
                book, "AttributeDefinitions", AttributeDefinition.model_fields, issues
            )
            definitions = _validated_rows(
                rows,
                ("attribute_code",),
                "AttributeDefinitions",
                lambda row, index: _definition(row),
                issues,
            )
            by_code = {d.attribute_code: d for d in definitions}
            rows = read_authoring_rows(book, "ConfigAttributes", COLUMNS, issues)
            bodies = {}
            assertions = _validated_rows(
                rows,
                ("config_revision_id", "attribute_code", "scope"),
                "ConfigAttributes",
                lambda row, index: _assertion(row, index, by_code, units, library, bodies),
                issues,
            )
    except AuthoringReviewRequired as exc:
        issues.extend(exc.issues)
    except (
        BadZipFile,
        InvalidFileException,
        KeyError,
        OSError,
        SyntaxError,
        IndexError,
        TypeError,
        ValueError,
    ) as exc:
        issues.append(
            ImportIssue(
                code=getattr(exc, "code", "ATTRIBUTE_IMPORT_INVALID"),
                location=workbook.document_id,
                message=str(exc),
            )
        )
    return AttributeImportReport(
        workbook=workbook,
        library=library.document,
        definitions=tuple(definitions),
        assertions=tuple(assertions),
        issues=tuple(issues),
    )
