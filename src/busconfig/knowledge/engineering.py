"""Bind reviewed interpretations of effective prose and interfaces to a catalog."""

from typing import Annotated, Literal

from pydantic import Field

from busconfig.domain.contracts import (
    AttributeSpec,
    AttributeValue,
    BehaviorSpec,
    Digest,
    DomainModel,
    Identifier,
    Nonblank,
    ResourceClaim,
    SignalPort,
    ValueState,
    VersionedModel,
    unique_sorted,
)
from busconfig.domain.immutable import FrozenMap


class ProseCondition(DomainModel):
    attribute_code: Identifier
    value: bool
    evidence_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]


class ReviewedRevision(DomainModel):
    config_revision_id: Identifier
    function_id: Identifier
    citations: FrozenMap[Identifier, Nonblank]
    claims: tuple[ProseCondition, ...]
    formal_behavior: BehaviorSpec | None = None
    ports: tuple[SignalPort, ...] = ()
    resources: tuple[ResourceClaim, ...] = Field(default=(), exclude_if=lambda v: not v)


class EngineeringReview(VersionedModel):
    library_hash: Digest
    source_ref: Identifier
    reviewer: Nonblank
    review_state: Literal["CONFIRMED"]
    revisions: tuple[ReviewedRevision, ...]


def parent_material(library):
    """Collect only the effective text before a function's first configuration."""
    from collections import defaultdict

    headings = {u.function_heading_id for u in library.configurations}
    children = {u.configuration_heading_id for u in library.configurations}
    result = defaultdict(list)
    parent = None
    for b in library.source_blocks:
        if b.block_id in headings:
            parent = b.block_id
        elif b.block_id in children:
            parent = None
        elif parent and b.effective_status == "CURRENT":
            result[parent].append(b)
    return result


def enrich_catalog(review: EngineeringReview | None, library, configs, *, attributes_report):
    if review is None:
        return configs
    if review.library_hash != library.document.byte_hash:
        raise ValueError("Engineering review belongs to a different library")
    entries = {
        x.config_revision_id: x for x in unique_sorted(review.revisions, "config_revision_id")
    }
    if set(entries) != {c.config_revision_id for c in configs}:
        raise ValueError("Engineering review must account for exactly the eligible revisions")
    units = {u.config_revision_id: u for u in library.configurations}
    parent = parent_material(library)
    blocks = {b.block_id: b for b in library.source_blocks}
    workbook = (
        {d.attribute_code: d for d in attributes_report.definitions} if attributes_report else {}
    )
    result = []
    for c in configs:
        record = entries[c.config_revision_id]
        unit = units[c.config_revision_id]
        parents = tuple(b.block_id for b in parent[unit.function_heading_id])
        allowed = set(parents) | set(c.source_block_ids[1:])
        if record.function_id != c.function_id or any(
            key not in allowed
            or blocks[key].effective_status != "CURRENT"
            or blocks[key].raw_text != text
            for key, text in record.citations.items()
        ):
            raise ValueError("Engineering citation differs from the effective revision")
        definitions = []
        attributes = dict(c.attributes)
        for clause in unique_sorted(record.claims, "attribute_code"):
            spec = AttributeSpec(attribute_code=clause.attribute_code, value_type="BOOLEAN")
            if spec.key in attributes or "/" in clause.attribute_code:
                raise ValueError("Engineering claim cannot replace a workbook field")
            # Every attribute key uses the global definition during retrieval, even
            # if there is no workbook value for this field in any revision.
            definition = workbook.get(clause.attribute_code)
            if definition and definition.comparison_spec(spec.scope) != spec:
                raise ValueError(
                    f"{c.config_revision_id} engineering claim {clause.attribute_code} "
                    "conflicts with the reviewed attribute definition"
                )
            definitions.append(spec)
            attributes[spec.key] = AttributeValue(
                value_state=ValueState.KNOWN,
                value=clause.value,
                evidence_ids=clause.evidence_ids,
                review_state="CONFIRMED",
            )
        cited = {
            k
            for item in (*record.claims, *record.ports, *record.resources)
            for k in item.evidence_ids
        }
        if record.formal_behavior:
            cited.update(record.formal_behavior.evidence_ids)
        if set(record.citations) != cited:
            raise ValueError("Engineering review requires exact cited text for each source")
        if len({(p.name, p.direction) for p in record.ports}) != len(record.ports):
            raise ValueError("Repeated port declaration")
        result.append(
            c.model_copy(
                update={
                    "conditions": tuple(definitions),
                    "attributes": attributes,
                    "parent_block_ids": parents,
                    "formal_behavior": record.formal_behavior,
                    "ports": record.ports,
                    "resources": record.resources,
                }
            )
        )
    return tuple(result)
