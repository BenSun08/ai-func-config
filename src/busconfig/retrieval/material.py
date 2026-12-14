"""Project effective parent paragraphs and native bodies without changing released bytes."""

from collections import defaultdict

from busconfig.domain.contracts import CandidateSource, ConfigRevision, KnowledgeSnapshot
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot


class LibrarySources:
    def __init__(self, knowledge: KnowledgeSnapshot):
        compiled = isinstance(knowledge, CompiledKnowledgeSnapshot)
        library = knowledge.contents.library if compiled else None
        self.document = library.document if library else None
        self.blocks = {b.block_id: b for b in library.source_blocks} if library else {}
        self.units = {u.config_revision_id: u for u in library.configurations} if library else {}
        headings = {u.function_heading_id for u in self.units.values()}
        boundaries = {u.configuration_heading_id for u in self.units.values()}
        self.preambles = defaultdict(list)
        parent = None
        for block in self.blocks.values():
            if block.block_id in headings:
                parent = block.block_id
            elif block.block_id in boundaries:
                parent = None
            elif parent and block.effective_status == "CURRENT":
                self.preambles[parent].append(block)

    def source(self, revision: ConfigRevision) -> CandidateSource | None:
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
