"""The picker may reuse proof of exact bytes but never authorize a mutation."""

from concurrent.futures import ThreadPoolExecutor

from busconfig.knowledge.snapshots import SnapshotCompilation
from tests.http_cases import Session, create, knowledge_files, with_server
from tests.knowledge_cases import former_catalog, replacement_catalog


def choices(site):
    return {
        row["snapshot_id"]: row["knowledge_problem"]
        for row in site.get("/knowledge/releases")["releases"]
    }


def test_picker_shares_only_exact_checks_across_pages(site, release, review_bundle, monkeypatch):
    assert choices(site) == {}
    repo = site.runner.repo
    pin = repo.install(release)
    checked = []
    original = SnapshotCompilation.recorded_problem

    def count(compilation):
        checked.append(compilation.draft_snapshot.snapshot_id)
        return original(compilation)

    monkeypatch.setattr(SnapshotCompilation, "recorded_problem", count)
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(choices, [site] * 4)) == [{pin: None}] * 4
    for page in ("/app", "/app/knowledge"):
        response = site.client.get(page, headers=site.headers())
        assert response.status_code == 200 and pin in response.text
    assert checked == [pin]
    other = repo.install(replacement_catalog(review_bundle))
    assert choices(site) == {pin: None, other: None}
    assert checked == [pin, other]
    create(site, pin)
    assert checked.count(pin) > 1


def test_picker_refreshes_review_receipt_for_existing_installation(site, release, review_bundle):
    pin = site.runner.repo.install(release)
    [before] = site.get("/knowledge/releases")["releases"]
    assert before["snapshot_id"] == pin and before["reviewer"] is None
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(review_bundle)
    )
    confirm = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=pin,
        reason="Reviewed synthetic vocabulary",
    )
    receipt = site.post("/knowledge/releases", "accept", confirm, 201)
    [after] = site.get("/knowledge/releases")["releases"]
    assert after == {**receipt, "knowledge_problem": None}
    assert after["reviewer"] == "reviewer"


def test_picker_rechecks_a_warm_page_under_the_active_policy(
    site, review_bundle, tmp_path, monkeypatch
):
    with former_catalog(monkeypatch, review_bundle, tmp_path) as old:
        pin = site.runner.repo.install(old)
        assert choices(site) == {pin: None}
        assert choices(site) == {pin: None}
    assert choices(site) == {pin: "KNOWLEDGE_REVIEW_REQUIRED"}
    assert choices(site) == {pin: "KNOWLEDGE_REVIEW_REQUIRED"}
    response = site.client.get("/app", headers=site.headers())
    assert response.status_code == 200 and f'value="{pin}"' not in response.text


def test_picker_does_not_return_a_page_checked_under_two_rules(site, release, monkeypatch):
    from busconfig.knowledge import snapshots

    pin = site.runner.repo.install(release)
    verify = snapshots.validate_attribute_sources

    def switch_reader(*args, **kwargs):
        monkeypatch.setattr(snapshots, "validate_attribute_sources", verify)
        return verify(*args, **kwargs)

    monkeypatch.setattr(snapshots, "validate_attribute_sources", switch_reader)
    assert site.get("/knowledge/releases", 409)["code"] == "KNOWLEDGE_CONTENT_CONFLICT"
    assert choices(site) == {pin: None}


def test_picker_rechecks_on_restart(db, review_bundle, tmp_path, monkeypatch):
    root = tmp_path / "objects"
    with (
        former_catalog(monkeypatch, review_bundle, tmp_path) as old,
        with_server(Session(db, root)) as site,
    ):
        pin = site.runner.repo.install(old)
        assert choices(site) == {pin: None}
    with with_server(Session(db, root)) as site:
        assert choices(site) == {pin: "KNOWLEDGE_REVIEW_REQUIRED"}
        assert choices(site) == {pin: "KNOWLEDGE_REVIEW_REQUIRED"}


def test_picker_refuses_changed_bytes_under_same_id(site, db, release, monkeypatch):
    pin = site.runner.repo.install(release)
    assert choices(site) == {pin: None}
    connect = type(db).connect

    def changed(database):
        c = connect(database)
        if database is db:
            # Shadow this connection's table. Never modify the installed release.
            c.execute(
                "CREATE TEMP TABLE knowledge_snapshot AS "
                "SELECT id, body || %s::bytea AS body FROM knowledge_snapshot",
                (b" ",),
            )
            c.commit()
        return c

    with monkeypatch.context() as patch:
        patch.setattr(type(db), "connect", changed)
        for _ in range(2):
            error = site.get("/knowledge/releases", 409)
            assert error["code"] == "KNOWLEDGE_CONTENT_CONFLICT"
    assert choices(site) == {pin: None}
