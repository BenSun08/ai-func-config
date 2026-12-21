"""Exercise the release client over loopback with a disposable real database and worker."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Event

import pytest
from openpyxl import load_workbook

from busconfig.domain.serialization import canonical_hash
from busconfig.export.worker import ExportWorker
from synthetic.renderers.review import export_review


@pytest.fixture(scope="module")
def demo_inputs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("delivery") / "demo"
    export_review(folder)
    return folder


def invoke(url, bundle, key_file, report, *options):
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "-O",
            "-m",
            "scripts.smoke",
            "--url",
            url,
            "--input",
            bundle,
            "--token-file",
            key_file,
            "--output",
            report,
            *options,
        ],
        env={},
        text=True,
        capture_output=True,
        timeout=180,
    )


def serve_jobs(runner, stop):
    worker = ExportWorker(runner.repo, runner.store)
    while not stop.is_set():
        if not runner.run_once() and not worker.run_once():
            stop.wait(0.1)


def test_demo_and_reprint_reopen_the_signed_content(site, demo_inputs, tmp_path):
    token = tmp_path / "reviewer"
    token.write_text(site.tokens["reviewer"] + "\n", encoding="ascii")
    report = tmp_path / "report.json"
    second = tmp_path / "second"
    second.mkdir()
    replay = second / "report.json"
    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        worker = pool.submit(serve_jobs, site.runner, stop)
        try:
            run = invoke(site.url, demo_inputs, token, report)
            assert run.returncode == 0, run.stderr
            original = json.loads(report.read_bytes())
            assert original["schema"] == "busconfig-smoke-v1" and original["mode"] == "demo"
            cases = original["scenarios"]
            assert cases["E01"]["selections"] == {"F-LEVEL": "LEVEL-A.1"}
            assert "SOURCE_CONFLICT" in cases["E19"]["issue_codes"]
            assert "SAME_FUNCTION_COMPOSITION_FORBIDDEN" in cases["M35-r1"]["issue_codes"]
            assert cases["review-tag"]["selections"] == {}
            assert all(case["approval_rejection"] == "APPROVAL_BLOCKED" for case in cases.values())
            for name in ("E01", "E19", "M35-r1", "review-tag"):
                case = cases[name]
                result = site.get("/runs/" + case["run_id"])
                assert result["status"] == "WAITING_REVIEW" and result["model_pin"] is None
                assert result["result_revision_id"] == case["revision_id"]
                assert case["evidence"] and case["source_hashes"]
            assert original["selections"] == {"F-TAG": "WAX.1"}
            assert original["history"]["selections"] == {"F-TAG": "INK.2"}
            assert original["history"]["rejections"] == ["STALE_REVISION", "STALE_VALIDATION"]
            order_url = "/orders/" + original["order_id"]
            before = site.get(order_url)
            assert before["current_approval"] == original["approval"]
            assert before["working_revision_id"] == original["revision_id"]
            assert len(before["revisions"]) == 3 and len(before["exports"]) == 2
            assert not site.get("/exports/" + original["history"]["export_id"])["current"]
            assert len(original["source_hashes"]) == 2 and len(original["knowledge_hashes"]) == 6

            # Drift in a previously saved signature must stop before any new admission.
            bad = tmp_path / "drift.json"
            altered = {**original, "approval": {**original["approval"], "reviewer": "other"}}
            bad.write_text(json.dumps(altered))
            failure = invoke(site.url, demo_inputs, token, replay, "--reproduce", bad)
            assert failure.returncode != 0 and not list(second.iterdir())
            assert site.get(order_url) == before

            # A damaged original receipt must not be hidden by regenerating first.
            bad.write_text(json.dumps({**original, "manifest_hash": "sha256:" + "a" * 64}))
            failure = invoke(site.url, demo_inputs, token, replay, "--reproduce", bad)
            assert failure.returncode != 0 and not list(second.iterdir())
            assert site.get(order_url) == before

            again = invoke(site.url, tmp_path / "unmounted", token, replay, "--reproduce", report)
            assert again.returncode == 0, again.stderr
        finally:
            stop.set()
            worker.result(timeout=20)
    restored = json.loads(replay.read_bytes())
    assert restored["mode"] == "reproduce"
    assert restored["export_id"] != original["export_id"]
    assert restored["previous_export_id"] == original["export_id"]
    after = site.get(order_url)
    assert len(after["exports"]) == 3
    assert {k: v for k, v in before.items() if k != "exports"} == {
        k: v for k, v in after.items() if k != "exports"
    }
    for field in (
        "order_id",
        "revision_id",
        "approval",
        "knowledge_snapshot_id",
        "source_hashes",
        "knowledge_hashes",
        "payload_hash",
        "validation_hash",
        "selections",
        "workbook_semantic_hash",
        "sheet_hashes",
    ):
        assert original[field] == restored[field]
    for output, path in ((original, report), (restored, replay)):
        receipt = site.get("/exports/" + output["export_id"])
        assert (
            receipt["manifest_hash"]
            == canonical_hash(output["manifest"])
            == output["manifest_hash"]
        )
        book = path.with_name("approved.xlsx")
        assert "sha256:" + sha256(book.read_bytes()).hexdigest() == receipt["file_hash"]
        workbook = load_workbook(book, read_only=True)
        try:
            assert len(workbook.worksheets) == len(output["sheet_hashes"]) == 5
            for sheet in workbook:
                assert sheet["A1"].value == "APPROVED"
                assert sheet["C2"].value.endswith(original["revision_id"])
            rows = list(workbook["Configuration Results"].values)
            assert [(r[0], r[1]) for r in rows[5:] if r[5] is True] == [("F-TAG", "WAX.1")]
        finally:
            workbook.close()
    text = "".join(p.stdout + p.stderr for p in (run, failure, again))
    assert site.tokens["reviewer"] not in text + report.read_text() + replay.read_text()


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1",
        "http://127.0.0.1:0",
        "http://127.0.0.1:70000",
        "http://localhost:8000",
        "http://127.0.0.1:8000@example.invalid",
        "http://127.0.0.1:8000/other",
        "http://127.0.0.1:8000?private",
        "http://127.0.0.1:8000\n",
        "http://127.0.0.1.example.invalid:8000",
    ],
)
def test_delivery_refuses_other_origins_before_reading_credentials(url, tmp_path):
    from scripts.demo_api import SmokeFailure, reviewer

    with pytest.raises(SmokeFailure, match="loopback"), reviewer(url, tmp_path / "missing"):
        pytest.fail("unexpected authentication")


@pytest.mark.parametrize("client", ["demo", "host"])
def test_current_export_checks_the_attachment_status_on_the_same_read(client):
    from types import SimpleNamespace
    from urllib.parse import urlsplit

    import httpx
    from fastapi import FastAPI, Response

    from scripts.demo_api import Api, SmokeFailure
    from scripts.release_files import ReleaseError
    from scripts.release_host import request
    from tests.http_cases import local_server

    # A status read before the transfer may already be obsolete.
    data = b"same signed workbook"
    headers = {"ETag": f'"sha256:{sha256(data).hexdigest()}"'}
    app = FastAPI()

    @app.get("/exports/signed")
    def signed():
        return Response(data, headers=headers)

    path = "/exports/signed?download=true"
    with local_server(app) as url, httpx.Client(base_url=url, trust_env=False) as session:
        target = SimpleNamespace(port=urlsplit(url).port)

        def download():
            if client == "demo":
                return Api(session).request("GET", path, download=True)
            return request(target, path, binary=True)

        headers["X-Export-Current"] = "true"
        assert download() == data
        for marker in ("false", "yes", None):
            if marker is None:
                del headers["X-Export-Current"]
            else:
                headers["X-Export-Current"] = marker
            with pytest.raises(SmokeFailure if client == "demo" else ReleaseError, match="current"):
                download()


def test_client_does_not_follow_redirects_or_echo_server_data(monkeypatch, tmp_path):
    import httpx

    from scripts.demo_api import SmokeFailure, reviewer

    token = tmp_path / "key"
    token.write_text("X" * 48, encoding="ascii")
    seen = []

    def handle(request):
        seen.append(request.url.path)
        return httpx.Response(307, content=b"private", headers={"Location": "/other"})

    base = httpx.Client

    def client(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return base(transport=httpx.MockTransport(handle), **kwargs)

    monkeypatch.setattr(httpx, "Client", client)
    with pytest.raises(SmokeFailure, match="307") as exc:
        with reviewer("http://127.0.0.1:8000", token):
            pytest.fail("unexpected authentication")
    assert len(seen) == 1 and "private" not in str(exc.value) and "X" * 48 not in str(exc.value)


@pytest.mark.parametrize("target", ["report.json", "approved.xlsx"])
def test_existing_outputs_preserved_before_connecting(tmp_path, target, monkeypatch):
    from scripts.smoke import main

    monkeypatch.setattr("scripts.smoke.reviewer", lambda *_: pytest.fail("unexpected connection"))
    file = tmp_path / target
    file.write_bytes(b"original")
    code = main(
        [
            "--url",
            "http://127.0.0.1:8000",
            "--input",
            str(tmp_path),
            "--token-file",
            str(tmp_path / "missing"),
            "--output",
            str(tmp_path / "report.json"),
        ]
    )
    assert code != 0 and file.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [file]


def test_missing_or_incorrect_terminal_state_does_not_pass(monkeypatch):
    from scripts.demo_api import Api, SmokeFailure

    api = Api(None)
    monkeypatch.setattr(api, "get", lambda path: {"status": "QUEUED"})
    with pytest.raises(SmokeFailure, match="timeout"):
        api.wait("/runs/R", "WAITING_REVIEW", seconds=0)
    monkeypatch.setattr(api, "get", lambda path: {"status": "FAILED", "error_code": "private"})
    with pytest.raises(SmokeFailure, match="terminal") as error:
        api.wait("/runs/R", "WAITING_REVIEW")
    assert "private" not in str(error.value)


def test_receipt_must_retain_boolean_types_and_reject_duplicate_keys():
    from scripts.demo_api import SmokeFailure, json_object, require_fields

    with pytest.raises(ValueError):
        json_object(b'{"selections":{"F":"x","F":"y"}}')
    with pytest.raises(SmokeFailure):
        require_fields({"sequence": [0, 2, 5, False]}, sequence=[0, 2, 5, 0])


def test_reprint_checks_every_business_sheet_and_ignores_zip_timestamps():
    from io import BytesIO
    from pathlib import Path
    from zipfile import ZIP_STORED, ZipFile

    from scripts.demo_api import SmokeFailure
    from scripts.demo_workbook import read_tables

    folder = Path("tests/fixtures/exports")
    sample = json.loads((folder / "reload.json").read_bytes())["examples"]["approved"]
    revision = sample["approval"]["decision_revision_id"]
    data = (folder / "approved.xlsx").read_bytes()
    _, expected = read_tables(data, "TRIAL", revision)
    other = BytesIO()
    with ZipFile(BytesIO(data)) as before, ZipFile(other, "w", compression=ZIP_STORED) as after:
        for part in reversed(before.namelist()):
            after.writestr(part, before.read(part))
    assert (
        other.getvalue() != data and read_tables(other.getvalue(), "TRIAL", revision)[1] == expected
    )
    with pytest.raises(SmokeFailure, match="banner"):
        read_tables(data, "TRIAL", revision[:-2])
    workbook = load_workbook(BytesIO(data))
    try:
        for sheet in workbook:
            sheet["A6"] = "changed"
        changed = BytesIO()
        workbook.save(changed)
        _, actual = read_tables(changed.getvalue(), "TRIAL", revision)
        assert len(expected) == 5 and all(expected[name] != actual[name] for name in expected)
        workbook["Coverage"]["A6"] = "=1+1"
        formula = BytesIO()
        workbook.save(formula)
        with pytest.raises(SmokeFailure, match="formula"):
            read_tables(formula.getvalue(), "TRIAL", revision)
    finally:
        workbook.close()


def test_declared_demo_files_cannot_be_replaced_or_redirected(tmp_path, demo_inputs):
    import shutil

    from scripts.demo_api import SmokeFailure, read_demo

    folder = tmp_path / "copy"
    shutil.copytree(demo_inputs, folder)
    path = folder / "orders" / "E01" / "logic.xlsx"
    path.write_bytes(b"modified")
    with pytest.raises(SmokeFailure, match="sha256"):
        read_demo(folder)
    path.unlink()
    path.symlink_to(demo_inputs / "orders" / "E01" / "logic.xlsx")
    with pytest.raises(SmokeFailure, match="input file"):
        read_demo(folder)


def test_duplicate_selected_rows_are_checked_even_if_catalog_repeats_an_id():
    from scripts.demo_api import SmokeFailure
    from scripts.demo_workbook import check_results

    row = dict(
        function_id="F-TAG",
        config_revision_id="WAX.1",
        selected=True,
        selection_state="SELECTED",
        candidate_status="SELECTED",
        demand_state="REQUIRED",
    )
    duplicate = [row, row.copy()]
    with pytest.raises(SmokeFailure, match="duplicate"):
        check_results(
            {"Configuration Results": duplicate},
            {"selections": {"F-TAG": "WAX.1"}},
            {"configurations": duplicate},
        )


def test_malformed_credential_never_appears_in_output(tmp_path, capsys):
    from scripts.smoke import main

    token = tmp_path / "reviewer"
    token.write_text("X" * 48 + "\nprivate\n", encoding="ascii")
    result = main(
        [
            "--input",
            str(tmp_path),
            "--url",
            "http://127.0.0.1:8000",
            "--token-file",
            str(token),
            "--output",
            str(tmp_path / "report.json"),
        ]
    )
    assert result != 0 and list(tmp_path.iterdir()) == [token]
    out, err = capsys.readouterr()
    assert (
        "invalid reviewer token" in err and "private" not in out + err and "X" * 48 not in out + err
    )
