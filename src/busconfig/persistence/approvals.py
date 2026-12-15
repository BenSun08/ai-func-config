"""Bind approval to fresh verification and serialize the pointer with uploads."""

from busconfig.domain.contracts import Approval, ReviewState, ValidationReport
from busconfig.domain.order_sources import outdated_links
from busconfig.domain.reviews import manual_report_mismatch
from busconfig.domain.serialization import canonical_json
from busconfig.persistence import transactions as tx
from busconfig.persistence.records import Conflict, Missing, Mutation
from busconfig.review.lineage import verified_review_hash
from busconfig.validation.order import validate_order


def _approval(row):
    return Approval(
        decision_revision_id=row["decision_revision_id"],
        payload_hash=row["payload_hash"],
        validation_hash=row["validation_hash"],
        reviewer=row["reviewer"],
        timestamp=row["approved_at"].isoformat(),
    )


def get(connection, revision_id):
    return _approval(
        tx.require(
            connection.execute(
                "SELECT * FROM approval WHERE decision_revision_id=%s", (revision_id,)
            )
        )
    )


def current(connection, order_id):
    # A single statement gives the reader one snapshot, including the latest
    # report. Do not combine independent pointer and revision reads.
    row = connection.execute(
        """
        SELECT a.*, r.manual,
               CASE WHEN r.manual IS NOT NULL THEN document(d.payload)->'selections' END AS choices,
               CASE WHEN r.manual IS NOT NULL THEN latest.body END AS signed_report
          FROM order_root o
          JOIN approval a ON a.order_id=o.id
                            AND a.decision_revision_id=o.approved_decision_revision_id
          JOIN decision_revision d ON d.id=o.working_decision_revision_id
                                    AND d.id=a.decision_revision_id
                                    AND d.input_generation=o.input_generation
          JOIN decision_evidence e ON e.decision_revision_id=d.id
          JOIN order_snapshot s ON s.order_id=d.order_id AND s.input_generation=d.input_generation
          CROSS JOIN LATERAL (SELECT document(s.body)#>'{context,review,manual}' AS manual) r
          JOIN LATERAL (SELECT eligible,report_hash,body FROM validation_report
                         WHERE decision_revision_id=d.id ORDER BY sequence DESC LIMIT 1) latest
            ON latest.eligible AND latest.report_hash=a.validation_hash
         WHERE o.id=%s
    """,
        (order_id,),
    ).fetchone()
    if not row:
        return None
    if row["manual"]:
        # A pre-upgrade signature may have ignored a competing manual answer.
        # Preserve the immutable receipt but do not offer it as current.
        review = ReviewState(manual=tuple(row["manual"]))
        report = ValidationReport.model_validate_json(row["signed_report"])
        if manual_report_mismatch(review, row["choices"], report):
            return None
    return _approval(row)


def _preflight(repo, cmd):
    tx.check_expected(cmd, repo.state(cmd.order_id))
    revision = repo.revision(cmd.expected_revision_id)
    if revision.payload.input_generation != cmd.expected_generation:
        raise Conflict("STALE_GENERATION")
    if revision.payload_hash != cmd.inputs["payload_hash"]:
        raise Conflict("STALE_PAYLOAD")
    try:
        report = repo.report(cmd.expected_revision_id)
    except Missing:
        raise Conflict("VALIDATION_REQUIRED") from None
    if report.report_hash != cmd.inputs["validation_hash"]:
        raise Conflict("STALE_VALIDATION")
    if not report.approval_eligible:
        raise Conflict("APPROVAL_BLOCKED")
    try:
        proof = repo.evidence(cmd.expected_revision_id)
    except Missing:
        raise Conflict("EVIDENCE_REQUIRED") from None
    knowledge = repo.knowledge(revision.payload.knowledge_snapshot_id)
    proof.check(repo.snapshot(cmd.order_id, cmd.expected_generation), revision, knowledge)
    if outdated_links(proof.order) or manual_report_mismatch(
        proof.order.context.review, revision.payload.selections, report
    ):
        raise Conflict("REPORT_REPLAY_MISMATCH")
    authorized = verified_review_hash(repo, cmd.order_id, revision, proof)
    actual = validate_order(
        proof.order, proof.plan, knowledge, decision=revision, authorized_review_hash=authorized
    )
    if not actual.approval_eligible or canonical_json(actual) != canonical_json(report):
        raise Conflict("REPORT_REPLAY_MISMATCH")
    return actual


def _commit(db, cmd, verified):
    with tx.locked(db, cmd) as (connection, earlier):
        if earlier:
            return get(connection, earlier.revision_id)
        revision = tx.revision(connection, cmd.expected_revision_id)
        if revision.payload.input_generation != cmd.expected_generation:
            raise Conflict("STALE_GENERATION")
        if revision.payload_hash != verified.payload_hash:
            raise Conflict("STALE_PAYLOAD")
        current_report = tx.report(connection, cmd.expected_revision_id)
        if current_report.report_hash != verified.report_hash:
            raise Conflict("STALE_VALIDATION")
        if not current_report.approval_eligible:
            raise Conflict("APPROVAL_BLOCKED")
        row = connection.execute(
            """
            INSERT INTO approval
                (decision_revision_id,order_id,payload_hash,validation_hash,reviewer)
            VALUES (%s,%s,%s,%s,%s) ON CONFLICT (decision_revision_id) DO NOTHING RETURNING *
        """,
            (
                cmd.expected_revision_id,
                cmd.order_id,
                revision.payload_hash,
                verified.report_hash,
                cmd.actor,
            ),
        ).fetchone()
        if not row:
            raise Conflict("ALREADY_APPROVED")
        connection.execute(
            "UPDATE order_root SET approved_decision_revision_id=%s WHERE id=%s",
            (cmd.expected_revision_id, cmd.order_id),
        )
        tx.record(connection, cmd, cmd.expected_generation, cmd.expected_revision_id)
        return _approval(row)


def approve(repo, command):
    cmd = Mutation.model_validate(command)
    if (
        cmd.action != "APPROVE"
        or not cmd.expected_revision_id
        or set(cmd.inputs) != {"payload_hash", "validation_hash"}
    ):
        raise Conflict("INVALID_APPROVAL")
    if earlier := repo.prior(cmd):
        return repo.approval(earlier.revision_id)
    try:
        verified = _preflight(repo, cmd)
        return _commit(repo.db, cmd, verified)
    except Conflict:
        if earlier := repo.prior(cmd):
            return repo.approval(earlier.revision_id)
        raise
