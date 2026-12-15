"""An accepted answer survives loss of the page, API process and original key."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from tests.http_cases import Session, start, upload, with_server

URL = "/orders/TRIAL/clarifications"
RESUME = URL + "/resume"


def offline(*args, **kwargs):
    raise OSError("temporary interruption after the accepted answer")


def interrupt(site, release, review_bundle, monkeypatch):
    base = start(site, release, review_bundle, "review-missing")
    rid = base["decision_revision_id"]
    details = site.get(f"/decisions/{rid}/functions/F-TAG")
    field = next(item for item in details["facts"] if item["property"] == "Socket")
    assert field["value_state"] == "MISSING"
    command = dict(
        kind="fact",
        fact_id=field["fact_id"],
        value="slate",
        basis="Documented label",
        reason="Verified fitting",
        expected_generation=1,
        expected_decision_revision_id=rid,
    )
    with monkeypatch.context() as mp:
        mp.setattr("busconfig.review.service.run_pipeline", offline)
        assert site.post(URL, "lost-tab-key", command, 503)["code"] == "STORAGE_UNAVAILABLE"
    state = site.get("/orders/TRIAL")
    assert state["input_generation"] == 2 and state["current_revision_id"] is None
    assert state["working_revision_id"] == rid
    base = dict(expected_generation=2, expected_decision_revision_id=rid)
    replay = {**base, "knowledge_snapshot_id": release.snapshot_id}
    assert (
        site.post("/orders/TRIAL/runs", "ordinary", replay, 409)["code"] == "CLARIFICATION_PENDING"
    )
    return base, command


def test_resume_uses_only_the_recorded_answer_after_restart(
    db, tmp_path, release, review_bundle, monkeypatch
):
    store = tmp_path / "files"
    with with_server(Session(db, store)) as original:
        base, command = interrupt(original, release, review_bundle, monkeypatch)
    with with_server(Session(db, store)) as other:
        state = other.get("/orders/TRIAL")
        pending = state["pending_clarification"]
        key = pending["resume_key"]
        assert key.startswith("sha256:") and "lost-tab-key" not in str(state)
        assert pending["reason"] == command["reason"] and pending["inputs"]["value"] == "slate"
        for role in ("viewer", "editor"):
            assert other.post(RESUME, key, base, 403, role=role)["code"] == "FORBIDDEN"
        assert other.post(RESUME, "wrong", base, 409)["code"] == "IDEMPOTENCY_CONFLICT"
        assert (
            other.post(RESUME, key, {**base, "expected_generation": 1}, 409)["code"]
            == "STALE_INPUT_GENERATION"
        )
        assert (
            other.post(RESUME, key, {**base, "expected_decision_revision_id": "wrong"}, 409)["code"]
            == "STALE_REVISION"
        )
        for extra in (dict(value="chalk"), dict(actor="reviewer"), dict(reason="Changed")):
            assert other.post(RESUME, key, {**base, **extra}, 422)["code"] == "INVALID_REQUEST"
        events = other.runner.repo.events("TRIAL")
        assert events[-1].request.action == "CLARIFY"
        race = Barrier(2)

        def resume(_):
            race.wait(timeout=20)
            return other.post(RESUME, key, base)

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = workers.map(resume, range(2))
        assert first == second == other.post(URL, "lost-tab-key", command)
        assert first["selections"] == {"F-TAG": "INK.1"}
        rid = first["decision_revision_id"]
        state = other.get("/orders/TRIAL")
        assert state["pending_clarification"] is None and state["current_revision_id"] == rid
        assert state["input_generation"] == 2
        history = other.runner.repo.events("TRIAL")
        assert history[:-1] == events and history[-1].request.action == "REVIEW"
        assert history[-1].request.key == "lost-tab-key"
        assert other.post(RESUME, key, base) == first
        upload(other, review_bundle, "complete", 2, rid)
        assert other.post(RESUME, key, base) == first
        assert other.get("/orders/TRIAL")["current_revision_id"] is None


def test_real_replacement_prevents_resuming_an_obsolete_generation(
    site, release, review_bundle, monkeypatch
):
    base, _ = interrupt(site, release, review_bundle, monkeypatch)
    key = site.get("/orders/TRIAL")["pending_clarification"]["resume_key"]
    upload(site, review_bundle, "complete", 2, base["expected_decision_revision_id"])
    prior = site.runner.repo.events("TRIAL")
    assert site.get("/orders/TRIAL")["pending_clarification"] is None
    assert site.post(RESUME, key, base, 409)["code"] == "STALE_INPUT_GENERATION"
    assert site.runner.repo.events("TRIAL") == prior
