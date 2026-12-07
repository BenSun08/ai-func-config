"""Reviewed cross-function contracts. Authoring text remains inert."""

import yaml

from busconfig.domain.contracts import (
    CompositionDependency as CompositionDependency,
)
from busconfig.domain.contracts import (
    CompositionTemplate as CompositionTemplate,
)
from busconfig.domain.contracts import (
    Connection as Connection,
)
from busconfig.domain.contracts import (
    Obligation as Obligation,
)
from busconfig.domain.contracts import (
    VersionedModel,
    unique_sorted,
)
from busconfig.domain.serialization import canonical_json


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
