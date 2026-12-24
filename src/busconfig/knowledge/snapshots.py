"""Validate and pin a complete local knowledge compilation."""

import hashlib
from pathlib import Path
from typing import Literal, Self
from zipfile import BadZipFile

import yaml
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import Field, model_validator

from busconfig.domain.contracts import (
    ArchiveLimits,
    AttributeValue,
    CatalogConfiguration,
    ConfigRevision,
    Digest,
    DocxLayoutProfile,
    DomainModel,
    Identifier,
    Issue,
    KnowledgeCompilation,
    KnowledgeSnapshot,
    Nonblank,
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
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.docx_headings import catalog_function_ids
from busconfig.ingest.docx_parser import (
    parse_docx,
    validate_effective_docx_blocks,
    verify_recorded_v2_blocks,
)
from busconfig.knowledge.compiler import (
    AttributeImportReport,
    AuthoringReviewRequired,
    effective_paragraphs,
    import_attributes,
    validate_attribute_sources,
    validate_authoring_locator,
)
from busconfig.knowledge.compositions import (
    CompositionTemplate,
    compile_compositions,
    validated_compositions,
)
from busconfig.knowledge.engineering import EngineeringReview, enrich_catalog
from busconfig.knowledge.rule_contracts import PathType, RuleSet
from busconfig.knowledge.rules import COLUMNS as RULE_COLUMNS
from busconfig.knowledge.rules import compile_rules, known_rule_conflicts

COMPILER_VERSION = "knowledge-v3"
MAX_SNAPSHOT_BYTES = 64 * 1024 * 1024
LAYOUT_FILE = "library-layout.json"
MANIFEST_FILE = "knowledge-inputs.json"
_INPUT_ROLES = {
    "library": ("function-library", "docx-effective-v2", ".docx"),
    "attributes": ("attributes", "attributes-v1", ".xlsx"),
    "experience": ("experience", "rules-v1", ".xlsx"),
    "compositions": ("compositions", "compositions-v1", ".yaml"),
}


class ReleaseMembership(DomainModel):
    # Bind each deliberate inclusion to the lifecycle seen by the reviewer.
    eligible_revisions: FrozenMap[Identifier, Nonblank | None]
    reviewer: Nonblank
    source_ref: Nonblank


class KnowledgeInputs(VersionedModel):
    engineering: EngineeringReview | None = Field(default=None, exclude_if=lambda v: v is None)
    library: SourceDocument
    attributes: SourceDocument
    experience: SourceDocument
    compositions: SourceDocument
    release_membership: ReleaseMembership | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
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
    compiler_version: Literal["knowledge-v1", "knowledge-v2", "knowledge-v3"]


class CompiledKnowledgeSnapshot(KnowledgeSnapshot):
    contents: SnapshotContents

    @model_validator(mode="after")
    def verify_content_hash(self) -> Self:
        if self.composition_templates:
            raise ValueError("Compiled templates must come from released contents")
        # Hand the typed contents to canonical_json just as the compiler does.
        # Otherwise it recursively walks a second copy of every exported block.
        payload = self.model_dump(mode="json", exclude={"snapshot_id", "contents"})
        payload["contents"] = self.contents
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
        self._verify(prior_v2=False)
        if self.draft_snapshot.contents.compiler_version != COMPILER_VERSION:
            raise ValueError("KNOWLEDGE_PUBLICATION_BLOCKED")
        return self.draft_snapshot

    def recorded_problem(self) -> str | None:
        """Verify history without allowing a failed current record to fall back.

        Neither v2 compiler retained enough information to rule out competing
        native paragraph styles. Require one complete v2 interpretation for
        historical use, and a new compilation from the originals for current use.
        """
        if self.draft_snapshot.contents.compiler_version == COMPILER_VERSION:
            self.validated_snapshot()
            return None
        if self.draft_snapshot.contents.compiler_version != "knowledge-v2":
            raise ValueError("KNOWLEDGE_PUBLICATION_BLOCKED")
        try:
            self._verify(prior_v2=False)
        except ValueError:
            self._verify(prior_v2=True)
        return "KNOWLEDGE_REVIEW_REQUIRED"

    def _verify(self, *, prior_v2: bool) -> None:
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
            or contents.inputs.release_membership is None
        ):
            raise ValueError("KNOWLEDGE_PUBLICATION_BLOCKED")
        inputs = contents.inputs
        if (
            inputs.attributes.layout_profile != "config-attributes-v1"
            or inputs.experience.layout_profile != "experience-rules-v1"
            or inputs.compositions.layout_profile != "composition-templates-v1"
            or library.document != inputs.library
            or attributes.library != inputs.library
            or attributes.workbook != inputs.attributes
            or rules.source != inputs.experience
            or rules.fact_paths != inputs.fact_paths
            or rules.function_ids != snapshot.function_ids
            or rules.config_owners
            != {c.config_revision_id: c.function_id for c in snapshot.config_revisions}
        ):
            raise ValueError("KNOWLEDGE_SOURCE_MISMATCH")
        functions = catalog_function_ids(contents.profile)
        eligible = _eligible_units(inputs, contents.profile, library, prior_v2=prior_v2)
        configs = enrich_catalog(
            inputs.engineering,
            library,
            _catalog(library, attributes, eligible),
            attributes_report=None if prior_v2 else attributes,
        )
        _validate_sources(inputs, library, attributes, rules)
        if any(
            b.block_id != source_block_id(inputs.library, b.locator) for b in library.source_blocks
        ):
            raise ValueError("KNOWLEDGE_SOURCE_MISMATCH")
        validate_attribute_sources(attributes, library, prior_v2=prior_v2)
        for rule in rules.rules:
            validate_authoring_locator(rule.locator, "Rules", len(RULE_COLUMNS))
        if known_rule_conflicts(rules):
            raise ValueError("KNOWLEDGE_PUBLICATION_BLOCKED")
        compositions = validated_compositions(contents.compositions, set(functions))
        expected = _membership(functions, configs, attributes, rules, compositions)
        if any(
            canonical_json(getattr(snapshot, key)) != canonical_json(value)
            for key, value in expected.items()
        ):
            raise ValueError("KNOWLEDGE_MEMBERSHIP_MISMATCH")


def installed_knowledge_checks():
    """Identify the active knowledge interpretation for short-lived display results.

    Two readers can share the same stored schema and disagree on lifecycle,
    Word evidence or engineering claims. Keep the checks alongside _verify.
    These process-local identities are never written to a snapshot or a job.
    """
    return (
        COMPILER_VERSION,
        SnapshotCompilation.recorded_problem,
        SnapshotCompilation.validated_snapshot,
        SnapshotCompilation._verify,
        CatalogConfiguration.declares_active,
        validate_effective_docx_blocks,
        verify_recorded_v2_blocks,
        validate_attribute_sources,
        enrich_catalog,
    )


def snapshot_bytes(snapshot: CompiledKnowledgeSnapshot) -> bytes:
    data = canonical_json(snapshot) + b"\n"
    if len(data) > MAX_SNAPSHOT_BYTES:
        raise ValueError("KNOWLEDGE_SNAPSHOT_FILE_LIMIT")
    return data


def read_input(
    path: Path, expected_hash: str | None = None, *, limit: int = ArchiveLimits().max_file_bytes
) -> bytes:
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


def _eligible_units(inputs, profile, library, *, prior_v2=False):
    if prior_v2:
        verify_recorded_v2_blocks(library, profile)
    else:
        validate_effective_docx_blocks(library, profile)
    membership = inputs.release_membership
    if membership is None:
        raise ValueError(
            "Supply reviewed release_membership with the eligible revisions and lifecycles"
        )
    units = {unit.config_revision_id: unit for unit in library.configurations}
    selected = []
    for revision, lifecycle in membership.eligible_revisions.items():
        unit = units.get(revision)
        if (
            unit is None
            or lifecycle != unit.lifecycle
            or (lifecycle or "").strip().casefold() == "withdrawn"
        ):
            raise ValueError(f"Unknown, withdrawn or changed reviewed revision: {revision}")
        selected.append(unit)
    return selected


def _catalog(library, attributes, eligible):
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
    for unit in eligible:
        body = library.effective_configuration_body(unit.configuration_heading_id)
        configs.append(
            ConfigRevision(
                config_revision_id=unit.config_revision_id,
                configuration_id=unit.configuration_id,
                function_id=unit.function_id,
                revision=unit.revision,
                lifecycle=unit.lifecycle,
                behavior="\n".join(effective_paragraphs(body)),
                attributes=indexed.get(unit.config_revision_id, {}),
                applicability="Review against the current order",
                source_block_ids=(unit.configuration_heading_id, *(b.block_id for b in body)),
            )
        )
    return tuple(sorted(configs, key=lambda config: config.config_revision_id))


def _validate_sources(inputs, library, attributes, rules):
    documents = [getattr(inputs, key) for key in _INPUT_ROLES]
    blocks = list(library.source_blocks) if library else []
    assertions = list(library.assertions) if library else []
    validate_source_ids(documents, blocks, assertions)
    seen = {d.document_id for d in documents}
    seen.update(b.block_id for b in blocks)
    seen.update(a.assertion_id for a in assertions)
    authoring_row_ids = [r.source_block_id for r in rules.rules] if rules else []
    if attributes:
        authoring_row_ids.extend(
            source_block_id(inputs.attributes, fact.sheet_locator) for fact in attributes.assertions
        )
    for row_id in authoring_row_ids:
        if row_id in seen:
            raise SourceIdentityError("SOURCE_ID_COLLISION", row_id)
        seen.add(row_id)


def _membership(functions, configs, attributes, rules, compositions):
    eligible_ids = {c.config_revision_id for c in configs}
    return {
        "function_ids": functions,
        "config_revisions": configs,
        "attribute_revision_ids": tuple(
            sorted(
                canonical_hash(fact)
                for fact in attributes.assertions
                if fact.config_revision_id in eligible_ids
            )
        )
        if attributes
        else (),
        "rule_revision_ids": tuple(r.rule_revision_id for r in rules.rules) if rules else (),
        "composition_template_revision_ids": tuple(t.template_revision_id for t in compositions),
    }


def compile_knowledge(
    inputs: KnowledgeInputs, *, directory: Path = Path(".")
) -> SnapshotCompilation:
    """Compile and diagnose a pinned bundle without evaluating any order facts."""
    inputs = KnowledgeInputs.model_validate(inputs)
    issues = []
    profile = library = attributes = rules = None
    compositions = ()
    configs = ()
    functions = ()
    eligible = None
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
        functions = catalog_function_ids(profile)
        eligible = _eligible_units(inputs, profile, library)
    except errors as exc:
        failed("LIBRARY_INVALID", inputs.library.original_path, exc)

    if eligible is not None:
        try:
            attributes = import_attributes(local(inputs.attributes), library, profile=profile)
            attributes = attributes.model_copy(update={"workbook": inputs.attributes})
            issues.extend(
                _issue(i.code, i.location, i.message, i.evidence_ids) for i in attributes.issues
            )
        except errors as exc:
            failed("ATTRIBUTE_IMPORT_INVALID", inputs.attributes.original_path, exc)
        configs = _catalog(library, attributes, eligible)
        try:
            configs = enrich_catalog(
                inputs.engineering, library, configs, attributes_report=attributes
            )
        except errors as exc:
            failed("ENGINEERING_REVIEW_INVALID", inputs.library.original_path, exc)
        owners = {c.config_revision_id: c.function_id for c in configs}
        try:
            rules = compile_rules(
                local(inputs.experience),
                fact_paths=inputs.fact_paths,
                config_owners=owners,
                function_ids=functions,
            )
            rules = rules.model_copy(update={"source": inputs.experience})
            issues.extend(known_rule_conflicts(rules))
        except AuthoringReviewRequired as exc:
            issues.extend(_issue(i.code, i.location, i.message, i.evidence_ids) for i in exc.issues)
        except errors as exc:
            failed("RULE_INVALID", inputs.experience.original_path, exc)
        try:
            source = inputs.compositions
            if source.layout_profile != "composition-templates-v1":
                raise ValueError("Expected the v1 composition authoring profile")
            compositions = compile_compositions(
                read_input(directory / source.original_path, source.byte_hash), set(functions)
            )
        except errors as exc:
            failed("COMPOSITION_INVALID", inputs.compositions.original_path, exc)

    try:
        _validate_sources(inputs, library, attributes, rules)
    except SourceIdentityError as exc:
        failed("SOURCE_ID_COLLISION", exc.source_id, exc)

    contents = SnapshotContents(
        compiler_version=COMPILER_VERSION,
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
        **_membership(functions, configs, attributes, rules, compositions),
        "contents": contents,
    }
    return SnapshotCompilation(
        draft_snapshot=CompiledKnowledgeSnapshot(snapshot_id=canonical_hash(payload), **payload),
        issues=contents.issues,
    )


def load_published_snapshot(path: Path, *, expected_snapshot_id: str) -> CompiledKnowledgeSnapshot:
    """Load a local release using an independently pinned snapshot ID."""
    data = read_input(path, limit=MAX_SNAPSHOT_BYTES)
    digest = hashlib.sha256(data).hexdigest()
    if read_input(path.with_suffix(".sha256")) != f"{digest}  {path.name}\n".encode():
        raise ValueError("KNOWLEDGE_SNAPSHOT_CHECKSUM_MISMATCH")
    snapshot = CompiledKnowledgeSnapshot.model_validate_json(data)
    if snapshot.snapshot_id != expected_snapshot_id:
        raise ValueError("KNOWLEDGE_SNAPSHOT_PIN_MISMATCH")
    return SnapshotCompilation(
        draft_snapshot=snapshot, issues=snapshot.contents.issues
    ).validated_snapshot()
