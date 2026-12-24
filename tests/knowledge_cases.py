"""Synthetic knowledge from an earlier v2 publication policy."""

from contextlib import contextmanager
from shutil import copytree

from busconfig.domain.contracts import CatalogConfiguration
from busconfig.domain.serialization import canonical_json
from busconfig.knowledge import snapshots
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from tests.integration.test_knowledge_release import _ink_lifecycles, digest, read


@contextmanager
def former_catalog(monkeypatch, review_bundle, tmp_path):
    # Reproduce the former exact lifecycle comparison through the ordinary
    # parser, publisher and consumers. Only the old process sees this policy.
    folder = copytree(review_bundle / "knowledge", tmp_path / "knowledge")
    layout = folder / "library-layout.json"
    origin = folder / "knowledge-inputs.json"
    profile, inputs = read(layout), read(origin)
    _ink_lifecycles(profile, inputs, "active", " AcTiVe\t")
    layout.write_bytes(canonical_json(profile))
    inputs["layout_profile_hash"] = digest(layout)
    origin.write_bytes(canonical_json(inputs))
    with monkeypatch.context() as patch:
        patch.setattr(snapshots, "COMPILER_VERSION", "knowledge-v2")
        patch.setattr(
            CatalogConfiguration,
            "declares_active",
            property(lambda entry: (entry.lifecycle or "").casefold() == "active"),
        )
        declaration = KnowledgeInputs.model_validate_json(origin.read_bytes())
        old = compile_knowledge(declaration, directory=folder).validated_snapshot()
        # Matched byte-for-byte against an installation from 4e22bd6.
        assert old.snapshot_id == (
            "sha256:d5475eb84f71f47de85d0569a8a52bd3cd08aefaf9b2d57efd91e3845334668b"
        )
        yield old


def replacement_catalog(bundle):
    # Preserve every existing identity. Give the corrected attribute index
    # a new source ID and leave the disputed INK revisions out of this release.
    folder = bundle / "knowledge"
    inputs = read(folder / "knowledge-inputs.json")
    inputs["attributes"]["document_id"] = "MICA-REVIEWED-ATTRIBUTES-2"
    omitted = {"INK.1", "INK.2"}
    for rid in omitted:
        del inputs["release_membership"]["eligible_revisions"][rid]
    inputs["engineering"]["revisions"] = [
        row
        for row in inputs["engineering"]["revisions"]
        if row["config_revision_id"] not in omitted
    ]
    manifest = KnowledgeInputs.model_validate_json(canonical_json(inputs))
    return compile_knowledge(manifest, directory=folder).validated_snapshot()
