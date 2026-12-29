"""Project effective parent paragraphs and native bodies without changing released bytes."""

from busconfig.domain.contracts import CandidateSource, ConfigRevision, KnowledgeSnapshot
from busconfig.knowledge.engineering import parent_material
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot
from busconfig.knowledge.tabular import TabularSnapshot


class LibrarySources:
    def __init__(self, knowledge: KnowledgeSnapshot):
        self.rows = (
            {r.config_revision_id: r for r in knowledge.sources}
            if isinstance(knowledge, TabularSnapshot)
            else {}
        )
        compiled = isinstance(knowledge, CompiledKnowledgeSnapshot)
        library = knowledge.contents.library if compiled else None
        self.document = library.document if library else None
        self.blocks = {b.block_id: b for b in library.source_blocks} if library else {}
        self.units = {u.config_revision_id: u for u in library.configurations} if library else {}
        self.preambles = parent_material(library) if library else {}

    def source(self, revision: ConfigRevision) -> CandidateSource | None:
        if self.rows:
            return self.rows[revision.config_revision_id]
        unit = self.units.get(revision.config_revision_id)
        if unit is None or self.document is None:
            return None
        return CandidateSource(
            config_revision_id=revision.config_revision_id,
            document=self.document,
            function_heading=self.blocks[unit.function_heading_id],
            function_preamble=tuple(self.preambles[unit.function_heading_id]),
            configuration_heading=self.blocks[unit.configuration_heading_id],
            body=tuple(self.blocks[ref] for ref in revision.source_block_ids[1:]),
        )
