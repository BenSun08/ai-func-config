"""A released catalog with native candidate evidence and optional typed experience.

The service compiler remains the sole authority for its own compiled snapshots.
"""

from typing import Self

from pydantic import model_validator

from busconfig.domain.contracts import CandidateSource, Digest, KnowledgeSnapshot
from busconfig.domain.invariants import validate_source_ids
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.rule_contracts import RuleSet
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot


class TabularSnapshot(KnowledgeSnapshot):
    library: Digest
    experience: Digest | None
    sources: tuple[CandidateSource, ...]
    rules: RuleSet | None

    @model_validator(mode="after")
    def pinned(self) -> Self:
        owners = {r.config_revision_id: r.function_id for r in self.config_revisions}
        if set(owners.values()) != set(self.function_ids) or self.composition_template_revision_ids:
            raise ValueError("Unexpected tabular catalog membership")
        sources = {s.config_revision_id: s for s in self.sources}
        if len(sources) != len(self.sources) or sources.keys() != owners.keys():
            raise ValueError("Release needs exactly one source per complete revision")
        for revision in self.config_revisions:
            row = sources[revision.config_revision_id]
            if row.document.role != "library":
                raise ValueError("Expected a released library source")
            body = (row.configuration_heading, *row.body)
            validate_source_ids(
                [row.document], [row.function_heading, *row.function_preamble, *body]
            )
            if tuple(b.block_id for b in row.function_preamble) != revision.parent_block_ids:
                raise ValueError("Catalog disagrees with its parent evidence")
            if any(
                b.effective_status != "CURRENT"
                for b in (row.function_heading, *row.function_preamble, *body)
            ):
                raise ValueError("Ineffective catalog evidence")
            if tuple(b.block_id for b in body) != revision.source_block_ids:
                raise ValueError("Catalog disagrees with its native source")
        rules = self.rules
        if bool(self.experience) != bool(rules):
            raise ValueError("Experience needs a complete rule set")
        if rules and (
            rules.source.role != "experience"
            or dict(rules.config_owners) != owners
            or rules.function_ids != self.function_ids
        ):
            raise ValueError("Experience is not bound to the released catalog")
        registered = tuple(r.rule_revision_id for r in rules.rules) if rules else ()
        if self.rule_revision_ids != registered:
            raise ValueError("Experience membership mismatch")
        expected = identity(
            self.library, self.experience, self.config_revisions, self.sources, rules
        )
        if expected != self.snapshot_id:
            raise ValueError("Release content changed")
        return self


def identity(library, experience, revisions, sources, rules):
    return canonical_hash(["table-v1", library, experience, revisions, sources, rules])


def snapshot_rules(knowledge: KnowledgeSnapshot) -> RuleSet | None:
    if isinstance(knowledge, CompiledKnowledgeSnapshot):
        return knowledge.contents.rules
    if isinstance(knowledge, TabularSnapshot):
        return knowledge.rules
    return None
