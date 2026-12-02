"""Validate and pin a complete local knowledge compilation."""

import hashlib
from pathlib import Path
from typing import Literal, Self
from zipfile import BadZipFile

import yaml
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import model_validator

from busconfig.domain.contracts import (
    ArchiveLimits,
    AttributeValue,
    ConfigRevision,
    Digest,
    DocxLayoutProfile,
    Identifier,
    Issue,
    KnowledgeCompilation,
    KnowledgeSnapshot,
    ParseResult,
    SourceDocument,
    VersionedModel,
)
from busconfig.domain.immutable import FrozenMap
from busconfig.domain.invariants import (
    SourceIdentityError,
    source_block_id,
    validate_source_ids,
)
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.docx_parser import parse_docx
from busconfig.knowledge.compiler import AttributeImportReport, import_attributes
from busconfig.knowledge.compositions import CompositionTemplate, compile_compositions
from busconfig.knowledge.rule_contracts import PathType, RuleSet
from busconfig.knowledge.rules import compile_rules, known_rule_conflicts

LAYOUT_FILE = "library-layout.json"
MANIFEST_FILE = "knowledge-inputs.json"
_INPUT_ROLES = {
    "library": ("function-library", "docx-effective-v2", ".docx"),
    "attributes": ("attributes", "attributes-v1", ".xlsx"),
    "experience": ("experience", "rules-v1", ".xlsx"),
    "compositions": ("compositions", "compositions-v1", ".yaml"),
}


class KnowledgeInputs(VersionedModel):
    library: SourceDocument
    attributes: SourceDocument
    experience: SourceDocument
    compositions: SourceDocument
    layout_profile_hash: Digest
    fact_paths: FrozenMap[Identifier, PathType]

    @model_validator(mode="after")
    def bundle_paths(self) -> Self:
        paths = set()
        for key, (role, parser, suffix) in _INPUT_ROLES.items():
            source = getattr(self, key)
            name = source.original_path
            if (
                "/" in name
                or "\\" in name
                or ":" in name
                or not name.endswith(suffix)
                or (source.role, source.parser_version) != (role, parser)
                or name.casefold() in paths
            ):
                raise ValueError(f"Invalid {key} source role, parser or bundle filename")
            paths.add(name.casefold())
        return self


class SnapshotContents(VersionedModel):
    inputs: KnowledgeInputs
    profile: DocxLayoutProfile | None
    library: ParseResult | None
    attributes: AttributeImportReport | None
    rules: RuleSet | None
    compositions: tuple[CompositionTemplate, ...]
    issues: tuple[Issue, ...]
    compiler_version: Literal["knowledge-v1"] = "knowledge-v1"


class CompiledKnowledgeSnapshot(KnowledgeSnapshot):
    contents: SnapshotContents

    @model_validator(mode="after")
    def verify_content_hash(self) -> Self:
        payload = self.model_dump(mode="json", exclude={"snapshot_id"})
        if self.snapshot_id != canonical_hash(payload):
            raise ValueError("KNOWLEDGE_SNAPSHOT_HASH_MISMATCH")
        return self


class SnapshotCompilation(KnowledgeCompilation):
    draft_snapshot: CompiledKnowledgeSnapshot

    @model_validator(mode="after")
    def issues_match_draft(self) -> Self:
        if self.issues != self.draft_snapshot.contents.issues:
            raise ValueError("Compilation issues must match the pinned draft issues")
        return self

    def validated_snapshot(self) -> CompiledKnowledgeSnapshot:
        if any(issue.severity == "BLOCKING" for issue in self.issues):
            raise ValueError("KNOWLEDGE_PUBLICATION_BLOCKED")
        snapshot = self.draft_snapshot
        contents = snapshot.contents
        library, attributes, rules = contents.library, contents.attributes, contents.rules
        if (
            contents.profile is None
            or library is None
            or not library.completeness.complete
            or library.effective_content_policy != "WORD_FINAL"
            or any(i.severity == "BLOCKING" for i in library.issues)
            or attributes is None
            or attributes.blocked
            or rules is None
            or not snapshot.config_revisions
        ):
            raise ValueError("KNOWLEDGE_PUBLICATION_BLOCKED")
        inputs = contents.inputs
        if (
            library.document != inputs.library
            or attributes.library != inputs.library
            or attributes.workbook != inputs.attributes
            or rules.source != inputs.experience
            or rules.fact_paths != inputs.fact_paths
            or rules.config_owners
            != {c.config_revision_id: c.function_id for c in snapshot.config_revisions}
        ):
            raise ValueError("KNOWLEDGE_SOURCE_MISMATCH")
        return snapshot


def read_input(path: Path, expected_hash: str | None = None) -> bytes:
    limit = ArchiveLimits().max_file_bytes
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("KNOWLEDGE_INPUT_FILE_LIMIT")
    if expected_hash is not None and "sha256:" + hashlib.sha256(data).hexdigest() != expected_hash:
        raise SourceIdentityError("SOURCE_HASH_MISMATCH", path.name)
    return data


def _issue(code, target, message, evidence=()):
    return Issue(
        issue_id=canonical_hash((code, target, message, evidence)),
        code=code,
        scope="knowledge",
        resolution_target=target,
        message=message,
        evidence_ids=evidence,
    )


def _catalog(library, attributes):
    indexed = {}
    for fact in attributes.assertions if attributes else ():
        indexed.setdefault(fact.config_revision_id, {})[f"{fact.scope}/{fact.attribute_code}"] = (
            AttributeValue(
                value_state=fact.value_state,
                value=fact.value,
                evidence_ids=fact.evidence_ids,
                review_state=fact.review_state,
            )
        )
    configs = []
    for unit in library.configurations if library else ():
        body = library.effective_configuration_body(unit.configuration_heading_id)
        configs.append(
            ConfigRevision(
                config_revision_id=unit.config_revision_id,
                configuration_id=unit.configuration_id,
                function_id=unit.function_id,
                revision=unit.revision,
                behavior="\n".join(block.raw_text for block in body),
                attributes=indexed.get(unit.config_revision_id, {}),
                applicability="Review against the current order",
                source_block_ids=(unit.configuration_heading_id, *(b.block_id for b in body)),
            )
        )
    return tuple(sorted(configs, key=lambda config: config.config_revision_id))


def compile_knowledge(
    inputs: KnowledgeInputs, *, directory: Path = Path(".")
) -> SnapshotCompilation:
    """Compile and diagnose a pinned bundle without evaluating any order facts."""
    inputs = KnowledgeInputs.model_validate(inputs)
    issues = []
    profile = library = attributes = rules = None
    compositions = ()
    configs = ()
    errors = (
        OSError,
        BadZipFile,
        InvalidFileException,
        SyntaxError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
        RecursionError,
        yaml.YAMLError,
    )

    def failed(code, target, exc):
        issues.append(_issue(getattr(exc, "code", code), target, str(exc) or code))

    def local(source):
        return source.model_copy(update={"original_path": str(directory / source.original_path)})

    try:
        profile = DocxLayoutProfile.model_validate_json(
            read_input(directory / LAYOUT_FILE, inputs.layout_profile_hash)
        )
        library = parse_docx(local(inputs.library), profile)
        library = library.model_copy(update={"document": inputs.library})
        issues.extend(library.issues)
        if (
            not library.completeness.complete
            or library.effective_content_policy != "WORD_FINAL"
            or not library.configurations
            or any(i.severity == "BLOCKING" for i in library.issues)
        ):
            raise ValueError("Supply a complete effective library with configuration revisions")
        function_ids = [f.function_id for f in profile.functions.values()]
        if len(function_ids) != len(set(function_ids)):
            raise ValueError("Duplicate function identity in the library layout")
        configs = _catalog(library, None)
    except errors as exc:
        failed("LIBRARY_INVALID", inputs.library.original_path, exc)

    if configs:
        try:
            attributes = import_attributes(local(inputs.attributes), library)
            attributes = attributes.model_copy(update={"workbook": inputs.attributes})
            issues.extend(
                _issue(i.code, i.location, i.message, i.evidence_ids) for i in attributes.issues
            )
        except errors as exc:
            failed("ATTRIBUTE_IMPORT_INVALID", inputs.attributes.original_path, exc)
        configs = _catalog(library, attributes)
        owners = {c.config_revision_id: c.function_id for c in configs}
        try:
            rules = compile_rules(
                local(inputs.experience), fact_paths=inputs.fact_paths, config_owners=owners
            )
            rules = rules.model_copy(update={"source": inputs.experience})
            issues.extend(known_rule_conflicts(rules))
        except errors as exc:
            code = "RULE_INVALID"
            if "RULE_CARDINALITY_CONFLICT" in str(exc):
                code = "RULE_CARDINALITY_CONFLICT"
            failed(code, inputs.experience.original_path, exc)
        try:
            source = inputs.compositions
            if source.layout_profile != "composition-templates-v1":
                raise ValueError("Expected the v1 composition authoring profile")
            compositions = compile_compositions(
                read_input(directory / source.original_path, source.byte_hash), set(owners.values())
            )
        except errors as exc:
            failed("COMPOSITION_INVALID", inputs.compositions.original_path, exc)

    documents = [getattr(inputs, key) for key in _INPUT_ROLES]
    blocks = list(library.source_blocks) if library else []
    assertions = list(library.assertions) if library else []
    try:
        validate_source_ids(documents, blocks, assertions)
        seen = {d.document_id for d in documents}
        seen.update(b.block_id for b in blocks)
        seen.update(a.assertion_id for a in assertions)
        authoring_row_ids = [r.source_block_id for r in rules.rules] if rules else []
        if attributes:
            authoring_row_ids.extend(
                source_block_id(inputs.attributes, fact.sheet_locator)
                for fact in attributes.assertions
            )
        for row_id in authoring_row_ids:
            if row_id in seen:
                raise SourceIdentityError("SOURCE_ID_COLLISION", row_id)
            seen.add(row_id)
    except SourceIdentityError as exc:
        failed("SOURCE_ID_COLLISION", exc.source_id, exc)

    contents = SnapshotContents(
        inputs=inputs,
        profile=profile,
        library=library,
        attributes=attributes,
        rules=rules,
        compositions=compositions,
        issues=tuple(issues),
    )
    payload = {
        "schema_version": "1.0",
        "function_ids": tuple(sorted({c.function_id for c in configs})),
        "config_revisions": configs,
        "attribute_revision_ids": tuple(
            sorted(canonical_hash(fact) for fact in attributes.assertions)
        )
        if attributes
        else (),
        "rule_revision_ids": tuple(r.rule_revision_id for r in rules.rules) if rules else (),
        "composition_template_revision_ids": tuple(t.template_revision_id for t in compositions),
        "contents": contents,
    }
    return SnapshotCompilation(
        draft_snapshot=CompiledKnowledgeSnapshot(snapshot_id=canonical_hash(payload), **payload),
        issues=contents.issues,
    )


def load_published_snapshot(path: Path, *, expected_snapshot_id: str) -> CompiledKnowledgeSnapshot:
    """Load a local release using an independently pinned snapshot ID."""
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if read_input(path.with_suffix(".sha256")) != f"{digest}  {path.name}\n".encode():
        raise ValueError("KNOWLEDGE_SNAPSHOT_CHECKSUM_MISMATCH")
    snapshot = CompiledKnowledgeSnapshot.model_validate_json(data)
    if snapshot.snapshot_id != expected_snapshot_id:
        raise ValueError("KNOWLEDGE_SNAPSHOT_PIN_MISMATCH")
    return SnapshotCompilation(
        draft_snapshot=snapshot, issues=snapshot.contents.issues
    ).validated_snapshot()
