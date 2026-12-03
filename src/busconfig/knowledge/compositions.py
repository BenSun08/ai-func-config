"""Reviewed cross-function contracts. Authoring text remains inert."""

from typing import Annotated, Literal, Self

import yaml
from pydantic import Field, model_validator

from busconfig.domain.contracts import (
    DomainModel,
    FunctionId,
    Identifier,
    Nonblank,
    VersionedModel,
    unique_sorted,
)
from busconfig.domain.immutable import FrozenMap
from busconfig.domain.serialization import canonical_json


class Obligation(DomainModel):
    clause_id: Identifier
    function_id: FunctionId
    role: Nonblank
    inputs: tuple[Identifier, ...]
    outputs: tuple[Identifier, ...]
    behavior: Nonblank
    source_ref: Nonblank


class Connection(DomainModel):
    producer: FunctionId
    output: Identifier
    consumer: FunctionId
    input: Identifier
    signal_identity: Nonblank
    polarity_or_encoding: Nonblank
    timing: Nonblank
    reset: Nonblank
    source_ref: Nonblank


class CompositionDependency(DomainModel):
    when_participating: FunctionId
    requires: FunctionId
    source_ref: Nonblank


class CompositionTemplate(DomainModel):
    template_id: Identifier
    revision: Identifier
    template_revision_id: Identifier
    requirement_pattern: Nonblank
    required_clauses: Annotated[FrozenMap[Identifier, Nonblank], Field(min_length=1)]
    participants: Annotated[tuple[FunctionId, ...], Field(min_length=2)]
    obligations: tuple[Obligation, ...]
    connections: Annotated[tuple[Connection, ...], Field(min_length=1)]
    interface_assumptions: Nonblank
    operating_domain: Nonblank
    dependencies: tuple[CompositionDependency, ...]
    verification_method: Literal["EVENT_TRACE", "REGISTERED_VERIFIER"]
    verification_basis: Nonblank
    source_ref: Nonblank
    owner: Nonblank
    reviewer: Nonblank
    review_state: Literal["CONFIRMED"]

    @model_validator(mode="after")
    def allocation_and_interfaces(self) -> Self:
        participants = set(self.participants)
        if len(participants) != len(self.participants):
            raise ValueError("Composition needs distinct participating functions")
        if {o.clause_id for o in self.obligations} != set(self.required_clauses):
            raise ValueError("Every required clause needs an explicit obligation owner")
        if {o.function_id for o in self.obligations} != participants:
            raise ValueError("Obligations must cover exactly the participating functions")
        allocations = {(o.clause_id, o.function_id, o.role) for o in self.obligations}
        if len(allocations) != len(self.obligations):
            raise ValueError("Duplicate composition obligation")
        outputs = {(o.function_id, port) for o in self.obligations for port in o.outputs}
        inputs = {(o.function_id, port) for o in self.obligations for port in o.inputs}
        sinks = set()
        for link in self.connections:
            sink = (link.consumer, link.input)
            if (
                link.producer == link.consumer
                or (link.producer, link.output) not in outputs
                or sink not in inputs
                or sink in sinks
            ):
                raise ValueError("Connection needs two declared endpoints and one driver per input")
            sinks.add(sink)
        for dependency in self.dependencies:
            pair = {dependency.when_participating, dependency.requires}
            if len(pair) != 2 or not pair <= participants:
                raise ValueError("Composition dependencies must connect different participants")
        return self


class _AuthoringFile(VersionedModel):
    templates: tuple[CompositionTemplate, ...]


class _UniqueYaml(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [key.value for key, _ in node.value if isinstance(key, yaml.ScalarNode)]
        if len(keys) != len(node.value) or len(set(keys)) != len(keys):
            raise ValueError("Composition mappings need distinct scalar keys")
        return super().construct_mapping(node, deep=deep)


def compile_compositions(data: bytes, function_ids: set[str]) -> tuple[CompositionTemplate, ...]:
    for token in yaml.scan(data):
        if isinstance(token, (yaml.AliasToken, yaml.AnchorToken, yaml.TagToken)):
            raise ValueError("Composition YAML uses plain data without aliases, anchors or tags")
    authored = yaml.load(data, Loader=_UniqueYaml)
    return validated_compositions(
        _AuthoringFile.model_validate_json(canonical_json(authored)).templates, function_ids
    )


def validated_compositions(templates, function_ids):
    templates = unique_sorted(templates, "template_revision_id")
    if len({(t.template_id, t.revision) for t in templates}) != len(templates):
        raise ValueError("Duplicate composition identity and revision")
    if any(not set(t.participants) <= function_ids for t in templates):
        raise ValueError("Composition references an unknown catalog function")
    return templates
