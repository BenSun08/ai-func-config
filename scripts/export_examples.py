"""Generate a fresh pair using the loopback application and a disposable test schema."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import ExportManifest
from busconfig.export.workbook import verify_workbook
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from synthetic.renderers.review import render_review
from tests.http_cases import Session, start, with_server
from tests.postgres import isolated_schema
from tests.workflow_cases import invoke_worker


def _edit(site, base, revision, reason):
    result = site.request(
        "PUT",
        "/orders/TRIAL/functions/F-TAG/selection",
        key="choose" if revision else "clear",
        json=dict(
            expected_decision_revision_id=base["decision_revision_id"],
            config_revision_id=revision,
            reason=reason,
        ),
    )
    return site.get("/decisions/" + result["decision_revision_id"])


def _pin(info):
    return dict(
        expected_generation=info["input_generation"],
        payload_hash=info["payload_hash"],
        validation_hash=info["validation_hash"],
    )


def _pair(site, release, source):
    initial = start(site, release, source)
    chosen = _edit(site, initial, "INK.2", "对照合成功能库定义和订单接口，采用线性驱动。")
    url = "/decisions/" + chosen["decision_revision_id"]
    approval = site.post(
        url + "/approvals",
        "approve",
        {**_pin(chosen), "reason": "核对当前接线、配置差异与整单校验，批准此版本。"},
    )
    draft = _edit(site, chosen, None, "收到新的复核请求，清空选择，等待确认驱动方式。")
    if (
        draft["approval_eligible"]
        or draft["selections"]
        or site.get("/orders/TRIAL")["current_approval"]
    ):
        raise ValueError("Invalid draft")
    for name, info, scope in (("draft", draft, "CURRENT"), ("approved", chosen, "HISTORICAL")):
        job = site.post(
            "/decisions/" + info["decision_revision_id"] + "/exports",
            name,
            {**_pin(info), "kind": name.upper(), "scope": scope},
            202,
        )
        yield name, job["export_id"], approval if name == "approved" else None


def _capture(site, out, name, identity, approval):
    path = out / (name + ".xlsx")
    url = "/exports/" + identity
    job = site.get(url)
    if job["status"] != "READY":
        raise ValueError("Export failed")
    response = site.client.get(url + "?download=true", headers=site.headers(role="viewer"))
    response.raise_for_status()
    path.write_bytes(response.content)
    repo = site.runner.repo
    rev = repo.revision(job["decision_revision_id"])
    report = repo.report(rev.decision_revision_id, job["validation_hash"])
    manifest = ExportManifest.model_validate(job["manifest"])
    reload = verify_workbook(path, rev, report, manifest, repo=repo, scope=job["scope"])
    return dict(
        file=path.name,
        export_id=identity,
        manifest=manifest.model_dump(mode="json"),
        manifest_hash=job["manifest_hash"],
        reload=reload,
        selected=dict(rev.payload.selections),
        approval=approval,
    )


def generate(out: Path):
    if out.exists() or out.is_symlink():
        raise FileExistsError("Use a new output directory")
    with TemporaryDirectory() as scratch, isolated_schema() as db:
        root = Path(scratch)
        source = root / "bundle"
        render_review(source)
        folder = source / "knowledge"
        inputs = KnowledgeInputs.model_validate_json(
            (folder / "knowledge-inputs.json").read_bytes()
        )
        release = compile_knowledge(inputs, directory=folder).validated_snapshot()
        with with_server(Session(db, root / "objects")) as site:
            pending = list(_pair(site, release, source))
            invoke_worker(db, site.runner, "--drain")
            out.mkdir(parents=True)
            results = {
                name: _capture(site, out, name, identity, approval)
                for name, identity, approval in pending
            }
            data = dict(
                knowledge_snapshot_id=release.snapshot_id,
                catalog=[[c.function_id, c.config_revision_id] for c in release.config_revisions],
                examples=results,
            )
            (out / "reload.json").write_text(
                json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            for example in results.values():
                print(example["file"], example["manifest"]["file_hash"], example["selected"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    generate(cli.parse_args().directory)
