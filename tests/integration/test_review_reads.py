"""Connection growth must not depend on the number of reviewed actions."""

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.records import Conflict
from busconfig.review.lineage import verified_review_hash
from busconfig.review.service import clarify_fact, replace_selection
from tests.integration.test_review_evidence import correction, fact
from tests.integration.test_review_service import choose
from tests.review_cases import start_order


def test_one_read_connection_for_entire_recorded_history(db, release, review_case, monkeypatch):
    repo, current = start_order(db, release, review_case("review-tag"))
    for i, revision in enumerate(("INK.2", "WAX.1", "INK.2", "WAX.1")):
        current = replace_selection(choose(current, revision, key=f"choose-{i}"), repo)
    chosen = repo.evidence(current.decision_revision_id)
    latest = clarify_fact(correction(current, fact(current, "socket"), "slate"), repo)
    proof = repo.evidence(latest.decision_revision_id)
    connections = []
    original = type(db).connect

    def counted(database):
        connection = original(database)
        connections.append(connection)
        return connection

    monkeypatch.setattr(type(db), "connect", counted)
    verified = verified_review_hash(repo, "DRAFT", latest, proof)
    assert verified == canonical_hash(proof.order.context.review)
    assert len(connections) == 1 and connections[0].closed
    connections.clear()
    with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
        verified_review_hash(repo, "DRAFT", latest, chosen)
    assert len(connections) == 1 and connections[0].closed


def test_history_view_is_read_only_and_stable(db, release, review_case):
    repo, base = start_order(db, release, review_case("review-tag"))
    with repo.history() as reader:
        assert reader.connection.read_only
        original = reader.events("DRAFT")
        assert reader.revision(base.decision_revision_id) == base
        assert reader.snapshot("DRAFT", 0) == repo.snapshot("DRAFT", 0)
        assert reader.knowledge(release.snapshot_id) == release
        child = replace_selection(choose(base, "WAX.1"), repo)
        assert reader.events("DRAFT") == original
    assert reader.connection.closed
    assert repo.events("DRAFT")[-1].revision_id == child.decision_revision_id
