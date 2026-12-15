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


def test_choice_history_rechecks_active_actions_without_reloading_all_proofs(
    db, release, review_case, monkeypatch
):
    from busconfig.persistence.history import History

    repo, current = start_order(db, release, review_case("review-tag"))
    original = History.evidence
    reads = []
    parents = []

    def measured(self, revision_id):
        reads.append(revision_id)
        return original(self, revision_id)

    monkeypatch.setattr(History, "evidence", measured)
    counts = []
    for n in range(8):
        parents.append(current.decision_revision_id)
        new = ("INK.2", "WAX.1")[n % 2]
        current = replace_selection(choose(current, new, key=f"change-{n}"), repo)
        counts.append(len(reads))
    assert counts == list(range(1, 9))
    assert reads == parents

    current_proof = repo.evidence(current.decision_revision_id)
    expected = canonical_hash(current_proof.order.context.review)
    reads.clear()
    assert verified_review_hash(repo, "DRAFT", current, current_proof) == expected
    assert not reads

    # A second repository starts cold and verifies each complete parent
    # once. Its next replay must still execute and check every action.
    cold = type(repo)(db)
    assert verified_review_hash(cold, "DRAFT", current, current_proof) == expected
    assert sorted(reads) == sorted(parents)
    reads.clear()
    assert verified_review_hash(cold, "DRAFT", current, current_proof) == expected
    assert not reads
    other = repo.evidence(parents[-1])
    with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
        verified_review_hash(cold, "DRAFT", current, other)

    events = History.events

    def missing_choice(history, order_id):
        rows = events(history, order_id)
        return tuple(e for e in rows if e.request.key != "change-3")

    monkeypatch.setattr(History, "events", missing_choice)
    with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
        verified_review_hash(cold, "DRAFT", current, current_proof)


def test_warm_review_digest_does_not_authorize_missing_or_mismatched_evidence(
    db, release, review_case
):
    from dataclasses import replace
    from types import SimpleNamespace

    repo, current = start_order(db, release, review_case("review-tag"))
    identity = current.decision_revision_id
    proof = repo.evidence(identity)
    with repo.history() as history:
        assert history.parent_review_hashes({identity}) == {
            identity: canonical_hash(proof.order.context.review)
        }
        with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
            history.parent_review_hashes({"missing", identity})

        # Change only the returned recomputed digest. The recorded digest,
        # immutable database rows and verified in-memory entry stay intact.
        class BadDigest:
            def execute(self, sql, params):
                rows = history.connection.execute(sql, params).fetchall()
                assert len(rows) == 1 and rows[0]["digest"] == rows[0]["body_hash"]
                return SimpleNamespace(
                    fetchall=lambda: [dict(rows[0], digest="sha256:" + "0" * 64)]
                )

        with pytest.raises(Conflict, match="EVIDENCE_MISMATCH"):
            replace(history, connection=BadDigest()).parent_review_hashes({identity})
