"""End-to-end checks. These must execute against a fresh local Linux Docker project."""

import re


def test_deployment_starts_from_clean_state(deployed):
    build = deployed["build"]
    assert build["builds"] == 2
    assert build["build_project"] == "bc-build-" + build["software"]["runtime_sha256"][:24]
    assert re.fullmatch("sha256:[0-9a-f]{64}", build["image"])
    assert len(build["layers"]) > 1 and build["wheel_count"] == 32
    assert {k for k in build["toolchain"]} == {"python", "uv", "database"}
    assert all("@sha256:" in t["pin"] for t in build["toolchain"].values())
    app = build["software"]
    assert app["installed_files"] >= 156 and app["uid"] == 10001
    assert len(app["prompts"]) == 3 and app["model"]["weights"].startswith("sha256:")
    assert len(app["schema"]) == 6
    assert deployed["install"]["migrations"] == app["schema"]
    assert deployed["install"]["image"] == build["image"]
    assert deployed["install"]["purpose"] == "active"
    for status in (deployed["first"], deployed["restart"], deployed["outage"]["health"]):
        services = status["services"]
        assert services["db"]["image"] == build["toolchain"]["database"]["image"]
        assert not any(services["db"]["published"].values())
        for name in ("api", "worker"):
            assert services[name]["status"] == "healthy"
            assert services[name]["image"] == build["image"]
            assert services[name]["read_only"] and services[name]["user"] == "10001:10001"
        assert not services["worker"]["published"]
        assert services["api"]["published"] == {
            "8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(deployed["install"]["port"])}]
        }
        assert services["api"]["volumes"] == services["worker"]["volumes"]
        assert services["api"]["volumes"] == deployed["first"]["services"]["api"]["volumes"]
        assert status["artifacts"]["free_bytes"] > 0 and status["artifacts"]["mode"] == "0700"
        assert status["live"] == status["ready"] == status["reviewer"] == 200
        assert status["guest"] == 401


def test_refuse_maintenance_overlap_and_model_enabled_demo(deployed):
    assert (
        deployed["refused_start"]
        == "Resolve unfinished maintenance or unexpected storage users first"
    )
    assert deployed["refused_smoke"] == "Ordinary smoke requires model-disabled API and worker"


def test_file_loss_recovers_in_the_same_volume(deployed):
    assert deployed["storage"] == {
        "interrupted": {"order": "SIGKILL", "knowledge": "SIGKILL", "object": "SIGKILL"},
        "retried": True,
        "restored": 2,
    }


def test_secrets_absent_from_manifest(deployed):
    # The host checks the exact generated values before sending the report here.
    assert deployed["credentials_checked"] >= 3
    assert deployed["credentials_found"] == 0
    assert deployed["cleaned"] is True


def test_model_down_does_not_break_review_health(deployed):
    outage = deployed["outage"]
    assert outage["model"] == {"mode": "http", "status": "unavailable", "inference_calls": 0}
    prior = deployed["demo"]
    assert outage["approval"] == prior["approval"]
    assert outage["payload_hash"] == prior["payload_hash"]
    assert outage["revision_id"] == prior["revision_id"]
    assert outage["file_hash"] == prior["file_hash"]
    assert outage["evidence_count"] > 0
    assert outage["health"]["ready"] == 200


def test_deployed_native_demo_and_replacement(deployed):
    demo = deployed["demo"]
    assert demo["mode"] == "demo"
    cases = demo["scenarios"]
    assert cases["E01"]["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert cases["M35-r1"]["selections"] == cases["E19"]["selections"] == {}
    assert "SAME_FUNCTION_COMPOSITION_FORBIDDEN" in cases["M35-r1"]["issue_codes"]
    assert "SOURCE_CONFLICT" in cases["E19"]["issue_codes"]
    assert all(c["evidence"] and c["model_pin"] is None for c in cases.values())
    assert demo["history"]["selections"] == {"F-TAG": "INK.2"}
    assert demo["history"]["rejections"] == ["STALE_REVISION", "STALE_VALIDATION"]
    assert demo["selections"] == {"F-TAG": "WAX.1"}
    assert demo["approval"]["decision_revision_id"] == demo["revision_id"]
    assert demo["approval"]["payload_hash"] == demo["payload_hash"]
    assert len(demo["sheet_hashes"]) == 5
    observed = deployed["observation"]
    assert observed["model"]["mode"] == "disabled"
    assert observed["workflow"]["waiting_review"] == 4
    assert observed["exports"]["total"] == 2
    assert observed["workflow"]["failed"] == observed["exports"]["failed"] == 0
    assert observed["checks"]["conflicting"] > 0
    assert observed["run"]["run_id"] == cases["E19"]["run_id"]
    assert "SOURCE_CONFLICT" in observed["run"]["issue_codes"]
