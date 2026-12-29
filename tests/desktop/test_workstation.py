"""Run the workstation through the length-delimited interface, without a browser."""

import pytest

from busconfig.desktop.boundary import Fault
from tests.desktop.expected import COMPLETE
from tests.desktop.pipe_host import Pipe
from tests.desktop.test_exports import opened


def ready(c, prism, case="complete"):
    c.create()
    c.publish_library(prism / "library.xlsx")
    c.publish_experience(c.import_experience(prism)["draft"])
    c.bind(prism, case)
    return c.run()


def test_real_worker_commit_before_lost_reply_and_recovery(tmp_path, prism):
    with Pipe(tmp_path) as c:
        root = ready(c, prism)
        live = c.state
        target = next(r for r in c.rows("targets") if r["property"] == "call")
        change = dict(action="clarify", target=target["fact_id"], value="text", reason="展车复核")
        c.start(("review.commit", "after_commit"))
        assert c.send("project.open", project=live["project"]) == live
        with pytest.raises(Fault, match="DISCONNECTED"):
            c.edit(change)
        assert c.pending
        c.start()
        c.send("project.open", project=live["project"])
        (command,) = c.rows("command", target=c.pending)
        assert command["stage"] == "committed"
        child = command["result"]
        assert child["parent"] == root["revision"]
        assert len(c.rows("revisions")) == 2
        assert sum(r["op"] == "review.commit" for r in c.rows("events")) == 1
        assert c.selections(root["revision"]) == COMPLETE
        c.confirm(child)
        selections = c.selections()
        assert selections == COMPLETE | {"F-CALL": "CALL-B.1"}
        title = "=展车复核 · 交付"
        c.start(("export.pair", "after_pair_publish"))
        c.send("project.open", project=live["project"])
        with pytest.raises(Fault, match="DISCONNECTED"):
            c.mutate("export.pair", title=title, destination=c.pick(tmp_path, "destination"))
        c.start()
        c.send("project.open", project=live["project"])
        (pending,) = c.rows("exports", target="pending")
        assert pending["key"] == c.pending
        result = c.mutate(
            "export.recover", original=c.pending, destination=c.pick(tmp_path, "destination")
        )
        assert c.reopen()["revision"] == child["revision"]
        keys = [r["choice"] for r in c.rows("library", target="published")]
        opened(tmp_path, result, title, keys, selections)
        assert len(c.rows("exports")) == len(list(tmp_path.glob("BusConfig-*"))) == 1
        assert not c.rows("exports", target="pending")
        assert c.rows("exports")[0]["title"] == title


def test_reconnected_conflict_keeps_confirmation_and_delivery_closed(tmp_path, prism):
    with Pipe(tmp_path) as c:
        root = ready(c, prism, "conflict")
        project = c.state["project"]
        c.start()
        c.send("project.open", project=project)
        assert not root["eligible"] and c.rows("issues")
        with pytest.raises(Fault, match="NOT_ELIGIBLE"):
            c.confirm(root)
        with pytest.raises(Fault, match="CONFIRM_FIRST"):
            c.mutate("export.pair", destination=c.pick(tmp_path, "destination"))
        assert not c.rows("confirmations") and not list(tmp_path.glob("BusConfig-*"))


def test_lost_create_reply_is_identifiable_without_exposing_unrelated_slots(tmp_path):
    with Pipe(tmp_path) as c:
        first = c.create()
        c.start(("project.create", "project_published"))
        with pytest.raises(Fault, match="DISCONNECTED"):
            c.create(key="other", name="独立项目")
        c.start()
        (recovered,) = c.rows("projects", target="other")
        assert recovered["project"] != first["project"] and recovered["name"] == "独立项目"
        assert c.rows("projects", target="unknown") == []
        c.send("project.open", project=recovered["project"])
        assert c.rows("command", target="other")[0]["stage"] == "committed"
        assert len(c.rows("events")) == 1
