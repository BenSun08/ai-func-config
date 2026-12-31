"""Drive local assets with keyboard input. Only the native chooser and Tauri are simulated."""

import json
import mimetypes
import os
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import expect

from busconfig.desktop.boundary import Fault
from synthetic.renderers.desktop import render
from tests.browser.conftest import browser_type_launch_args as browser_type_launch_args
from tests.desktop.expected import COMPLETE
from tests.desktop.pipe_host import Pipe
from tests.desktop.prior import PRIOR, evidence, prior
from tests.desktop.test_exports import opened
from tests.desktop.test_schedule_facts import bound_original as bound_original
from tests.desktop.test_schedule_facts import earlier_scoped_run

UI = Path(__file__).resolve().parents[1] / "ui"
TITLE = "=独立核验 · 展车 🚍"
BRIDGE = """
window.__TAURI__ = {core: {invoke: async (op,args) => {
  const r = await window.fromHost(op,args);
  if (r.error) throw r.error;
  return r.result;
}}};
"""


class Window:
    def __init__(self, page, pipe, files, destination):
        self.page = page
        self.pipe = pipe
        self.files = files
        self.output = destination
        self.case = "complete"
        self.choices = {}
        self.crash = None
        self.errors = []
        self.network = []
        page.expose_function("fromHost", self.host)
        page.add_init_script(BRIDGE)
        page.on("pageerror", lambda error: self.errors.append(str(error)[:120]))
        origin = "http://tauri.localhost/"
        assets = {origin + file.name: file for file in UI.iterdir() if file.is_file()}
        policy = json.loads((Path("desktop/src-tauri/tauri.conf.json")).read_text())["app"][
            "security"
        ]["csp"]

        def serve(route):
            file = assets.get(route.request.url)
            if file is None:
                self.network.append("external")
                return route.abort()
            return route.fulfill(
                body=file.read_bytes(),
                content_type=mimetypes.guess_type(file.name)[0],
                headers={"Content-Security-Policy": policy},
            )

        page.route("**/*", serve)
        page.set_default_timeout(50000)
        page.set_viewport_size({"width": 1280, "height": 840})
        page.goto(origin + "index.html")
        self.wait()

    def host(self, op, args):
        try:
            if op == "reconnect":
                crash, self.crash = self.crash, None
                result = self.pipe.start(crash)
            elif op == "exchange":
                assert args["body"]["op"] not in {"hello", "host.grant"}
                result = self.pipe.send(**args["body"])
            else:
                assert op == "pick"
                purpose = args["purpose"]
                path = self.choices.get(purpose)
                if purpose not in self.choices:
                    if purpose in {"library", "experience", "template"}:
                        path = self.files / (purpose + ".xlsx")
                    elif purpose in {"destination", "backup"}:
                        path = self.output
                    else:
                        path = self.files / "orders" / self.case / (purpose + ".xlsx")
                if not path:
                    raise Fault("CANCELLED")
                result = {"handle": self.pipe.pick(path, purpose), "name": path.name}
        except Fault as exc:
            return {"error": exc.code}
        return {"result": result}

    def wait(self):
        self.page.locator("#content:not([aria-busy])").wait_for()
        assert not self.errors, self.errors

    def focus(self, selector):
        page = self.page
        target = page.locator(selector)
        target.wait_for()
        for _ in range(90):
            if target.evaluate("(el) => document.activeElement===el"):
                return
            page.keyboard.press("Tab")
        raise AssertionError(f"Cannot reach {selector} using Tab")

    def press(self, name):
        self.focus("#" + name)
        self.page.keyboard.press("Enter")
        self.wait()

    def fill(self, name, text):
        self.focus("#" + name)
        self.page.keyboard.press("Control+a")
        self.page.keyboard.insert_text(text)

    def screen(self, name):
        content = self.page.locator("#content").inner_text()
        assert "undefined" not in content and "[object Object]" not in content
        expect(self.page.locator("#mode span")).to_be_visible()
        expect(self.page.locator("#mode span")).to_be_in_viewport(ratio=0.99)
        expect(self.page.locator("#status")).to_be_in_viewport(ratio=0.99)
        if name != "projects":
            expect(self.page.locator("#top-identity b")).to_be_in_viewport(ratio=0.99)
        assert self.page.locator("body, #content, #sidebar").evaluate_all(
            "items => items.every(e => e.scrollWidth <= e.clientWidth)"
        )
        if folder := os.environ.get("BUSCONFIG_UI_SCREENS"):
            path = Path(folder)
            path.mkdir(exist_ok=True, parents=True)
            if self.page.evaluate("devicePixelRatio") == 1.5:
                name = "compact-" + name
            self.page.screenshot(path=path / (name + ".png"))

    def step(self, n):
        self.page.keyboard.press("Alt+" + str(n))
        self.wait()

    def reload(self, crash=None):
        self.crash = crash
        self.page.reload()
        self.wait()
        expect(self.page.locator("#status")).to_contain_text("本地就绪")

    def ready(self):
        self.screen("projects")
        self.fill("project-name", "展车样例 08")
        self.fill("actor", "测试工程师")
        for key in ["create", "library-import", "library-publish"]:
            self.press(key)
        self.screen("library")
        self.press("next")
        for key in ["experience-import", "experience-test", "experience-publish"]:
            self.press(key)
        self.screen("experience")
        self.press("next")

    def run(self):
        for role in ("vehicle", "pins", "switches", "logic"):
            self.press("pick-" + role)
        self.screen("intake")
        self.press("bind")
        self.screen("bound")
        self.press("next")
        self.press("start")
        self.page.locator("#compare-F-CALL").wait_for()
        self.wait()
        self.screen("run")
        self.press("next")
        self.screen("review")


@pytest.fixture(scope="session")
def files(tmp_path_factory):
    return render(tmp_path_factory.mktemp("ui-inputs") / "展车", reviewed=True)


@pytest.fixture
def window(page, tmp_path, files):
    pipe = Pipe(tmp_path)
    try:
        host = Window(page, pipe, files, tmp_path)
        yield host
        assert not host.errors and not host.network
    finally:
        pipe.stop()


def test_replacing_file_can_be_cancelled_before_picking_next_role(window):
    w = window
    w.ready()
    w.press("pick-vehicle")
    w.choices["vehicle"] = None
    w.press("pick-vehicle")
    expect(w.page.locator("#notice")).to_contain_text("已取消选择")
    expect(w.page.locator("#content")).to_contain_text("vehicle.xlsx")
    for role in ("pins", "switches", "logic"):
        w.press("pick-" + role)
    expect(w.page.locator("#notice")).to_be_hidden()
    w.press("bind")
    assert len(w.pipe.rows("inputs")) == 4


def test_keyboard_only_review_restart_export_and_reopen(window):
    keyboard_journey(window)


@pytest.mark.browser_context_args(device_scale_factor=1.5)
def test_compact_keyboard_workflow_keeps_the_project_and_mode_visible(window):
    p = window.page
    p.set_viewport_size({"width": 640, "height": 420})
    assert p.evaluate("devicePixelRatio") == 1.5
    keyboard_journey(window)
    expect(p.locator("#mode span")).to_have_text("模型已禁用")
    expect(p.locator("#top-identity b")).to_have_text("展车样例 08")
    for width, height in [(854, 480), (1280, 680), (1280, 840), (800, 540)]:
        p.set_viewport_size({"width": width, "height": height})
        expect(p.locator("#mode span")).to_be_in_viewport(ratio=0.99)
        expect(p.locator("#top-identity b")).to_be_in_viewport(ratio=0.99)
        expect(p.locator("#retry")).to_be_in_viewport(ratio=0.99)
    assert len(window.pipe.rows("exports")) == 1


def keyboard_journey(window):
    w = window
    c = w.pipe
    p = w.page
    w.ready()
    w.run()
    expect(p.locator("#correction-target option:checked")).to_contain_text("F-CALL · call")
    w.fill("correction-value", "text")
    w.fill("correction-reason", "调整显示方式")
    w.step(5)
    expect(p.locator(".metrics")).to_contain_text("可进入确认")
    w.step(6)
    expect(p.locator("#correction-reason")).to_have_value("调整显示方式")
    assert p.evaluate("!JSON.stringify(sessionStorage).includes('调整显示方式')")
    w.press("preview")
    expect(p.locator("#apply-review")).to_be_in_viewport(ratio=0.99)
    w.screen("impact")
    w.reload(("review.commit", "after_commit"))
    assert not p.locator("#dialog").is_visible() and len(c.rows("revisions")) == 1
    expect(p.locator("#correction-reason")).to_have_value("")
    expect(p.locator("#correction-target option:checked")).to_contain_text("F-CALL · call")
    w.fill("correction-value", "text")
    w.fill("correction-reason", "更正按键显示方式")
    w.press("preview")
    w.press("apply-review")
    expect(p.locator("#status")).to_have_text("工作进程未连接")
    w.press("retry")
    expect(p.locator("#notice")).to_contain_text("上次操作已保存")
    assert "command" in c.operations and len(c.rows("revisions")) == 2
    assert sum(r["op"] == "review.commit" for r in c.rows("events")) == 1
    assert c.selections() == COMPLETE | {"F-CALL": "CALL-B.1"}
    w.step(5)
    expect(p.locator(".metrics")).to_contain_text("当时通过核验")
    expect(p.locator(".metrics")).not_to_contain_text("可进入确认")
    w.step(6)
    w.press("view-root")
    expect(p.locator("#content")).to_contain_text("当时通过核验")
    expect(p.locator("#content").get_by_text("可确认", exact=True)).to_have_count(0)
    assert not p.locator("#confirm").count()
    w.press("view-current")
    w.press("confirm")
    expect(p.locator("#confirm-save")).to_be_in_viewport(ratio=0.99)
    w.press("confirm-save")
    revision = c.state["revision"]
    w.press("next")
    w.reload(("export.pair", "after_pair_publish"))
    w.fill("delivery-title", TITLE)
    w.press("export")
    expect(p.locator("#status")).to_have_text("工作进程未连接")
    w.press("retry")
    (pending,) = c.rows("exports", target="pending")
    w.press("recover-" + pending["key"])
    w.screen("delivery")
    w.reload()
    expect(p.locator("#delivery-title")).to_have_value(TITLE)
    assert c.state["revision"] == revision
    (result,) = c.rows("exports")
    assert result["receipt"] == c.state["confirmed"]
    keys = [r["choice"] for r in c.rows("library", target="published")]
    opened(w.output, result, TITLE, keys, c.selections())
    assert len(list(w.output.glob("BusConfig-*"))) == 1
    assert "compare" not in c.operations
    subprocess.run(
        [
            sys.executable,
            "-I",
            str(Path(__file__).with_name("check_pair.py")),
            str(c.home / c.state["project"]),
            str(w.output),
            TITLE,
        ],
        check=True,
        timeout=30,
    )


def test_conflict_history_and_markup_at_narrow_widths(window):
    from desktop.tests.prepare import history_probe

    w, p, c = window, window.page, window.pipe
    marker = '<img src="https://invalid.example.org/" onerror="window.ran=true">'
    w.case = "conflict"
    path = w.output / "长中文资料.xlsx"
    long_text = history_probe(path, marker)
    w.choices["vehicle"] = path
    w.ready()
    w.run()
    assert not c.state["confirmed"]
    expect(p.locator("#confirm")).to_be_disabled()
    for width, height in ((1024, 672), (854, 560), (800, 540), (640, 420)):
        p.set_viewport_size({"width": width, "height": height})
        assert p.locator("body").evaluate("e=>e.scrollWidth<=e.clientWidth")
        assert p.locator("main").evaluate("e=>e.scrollWidth<=e.clientWidth")
    w.screen("conflict-narrow")
    w.press("issue-0")
    expect(p.locator("#dialog")).to_be_visible()
    p.keyboard.press("Escape")
    w.press("compare-F-CALL")
    expect(p.locator("#dialog")).to_contain_text("CALL-A.1")
    expect(p.locator("#dialog")).to_contain_text("CALL-B.1")
    expect(p.locator("#dialog")).not_to_contain_text("undefined")
    p.keyboard.press("Escape")
    w.press("view-root")
    assert not p.locator("#confirm").count()
    w.reload()
    assert not p.locator("#confirm").count()
    w.step(7)
    assert not p.locator("#export").count()
    w.step(4)
    row = p.locator("tbody tr").filter(has_text=marker)
    while not row.count():
        expect(p.locator("#blocks-next")).to_be_enabled()
        w.press("blocks-next")
    w.reload()
    expect(row).to_have_count(1)
    expect(row).to_contain_text("历史参考")
    expect(row).not_to_contain_text("当前订单")
    expect(row).to_contain_text("有效")
    row.get_by_role("button").click()
    w.wait()
    expect(p.locator("#dialog .source")).to_have_text(long_text)
    expect(p.locator("#dialog")).to_contain_text("历史参考")
    expect(p.locator("#dialog")).not_to_contain_text("当前订单")
    expect(p.locator("#dialog")).to_contain_text("有效")
    assert not p.locator("#dialog img").count() and p.evaluate("!window.ran")
    assert not w.network and not c.rows("confirmations")
    w.screen("evidence-narrow")


def test_pending_export_warns_about_foreign_files_then_resumes_the_same_pair(window):
    w, p, c = window, window.page, window.pipe
    w.ready()
    w.run()
    w.press("confirm")
    w.press("confirm-save")
    w.step(5)
    expect(p.locator(".metrics")).to_contain_text("已确认")
    expect(p.locator(".metrics")).not_to_contain_text("可进入确认")
    w.step(6)
    w.press("next")
    w.reload(("export.pair", "audit_written"))
    w.fill("delivery-title", TITLE)
    w.press("export")
    expect(p.locator("#status")).to_have_text("工作进程未连接")
    w.press("retry")
    (pending,) = c.rows("exports", target="pending")
    recover = "recover-" + pending["key"]
    (stage,) = w.output.glob(".pair-*")
    audit = (stage / "审核明细.xlsx").read_bytes()
    extra = stage / "unrelated.txt"
    extra.write_bytes(b"synthetic")
    w.press(recover)
    expect(p.locator("#notice")).to_contain_text("无法核验上次操作的临时文件")
    assert extra.read_bytes() == b"synthetic" and not c.rows("exports")
    extra.rename(w.output / extra.name)
    w.press(recover)
    expect(p.locator("#notice")).to_contain_text("已生成并核验两份工作簿")
    expect(p.locator("#delivery-title")).to_have_value(TITLE)
    (result,) = c.rows("exports")
    assert not c.rows("exports", target="pending") and not stage.exists()
    assert (w.output / result["folder"] / "审核明细.xlsx").read_bytes() == audit


def test_history_paging_and_reload_preserve_latest_title(window):
    w, p, c = window, window.page, window.pipe
    w.ready()
    w.run()
    w.press("confirm")
    w.press("confirm-save")
    for i in range(9):
        c.mutate("export.pair", title=f"交付 {i}", destination=c.pick(w.output, "destination"))
    w.press("next")
    title = p.locator("#delivery-title")
    expect(title).to_have_value("交付 8")
    w.press("exports-next")
    expect(title).to_have_value("交付 8")
    w.reload()
    expect(p.locator("#exports-previous")).to_be_enabled()
    expect(title).to_have_value("交付 8")
    w.fill("delivery-title", "新标题")
    w.press("exports-previous")
    expect(title).to_have_value("新标题")
    w.press("export")
    assert c.rows("exports")[0]["title"] == "新标题"


def test_restore_picker_cancel_and_pending_project_lookup(window):
    w, p, c = window, window.page, window.pipe
    w.choices["restore"] = None
    w.press("restore")
    assert not c.rows("projects")
    w.reload(("project.create", "project_published"))
    w.fill("project-name", "<script>window.ran=true</script>")
    w.fill("actor", "工程师")
    w.press("create")
    w.press("retry")
    expect(p.locator("#notice")).to_contain_text("上次操作已保存")
    assert len(c.rows("projects")) == 1 and not p.locator("#top-identity script").count()
    assert p.evaluate("!window.ran")
    w.step(8)
    p.select_option("#mode-select", "external")
    w.fill("endpoint", "https://provider.example.org/v1")
    w.fill("model", "fixture-v1")
    w.fill("credential-ref", "projectA")
    w.press("connection-save")
    p.set_viewport_size({"width": 800, "height": 540})
    expect(p.get_by_role("status", name="外部模型")).to_be_visible()
    expect(p.locator("#mode span")).to_be_in_viewport(ratio=0.99)
    expect(p.locator("#credential-name")).to_have_value(
        c.rows("command", target=c.rows("events")[0]["key"])[0]["result"]["credential_name"]
    )
    p.keyboard.press("Escape")
    w.step(1)
    w.press("backup")
    (backup,) = list(w.output.glob("*/manifest.json"))
    w.choices["restore"] = backup.parent
    w.press("restore")
    assert len(c.rows("projects")) == 2
    assert c.state["connection"] == {"mode": "disabled"}
    expect(p.locator("#mode span")).to_have_text("模型已禁用")
    w.step(8)
    expect(p.locator("#mode-select")).to_have_value("disabled")
    expect(p.locator("#endpoint")).not_to_be_visible()


def test_rule_authoring_pinned_fallback_and_separate_reference(window):
    from openpyxl import load_workbook

    w, p, c = window, window.page, window.pipe
    w.fill("project-name", "经验编写")
    w.fill("actor", "测试工程师")
    for name in ("create", "library-import", "library-publish", "next", "rule-add"):
        w.press(name)
    form = load_workbook(w.files / "experience.xlsx")
    values = list(form.active.values)[2]
    form.close()
    for index, value in enumerate(values):
        if not value:
            continue
        field = p.locator(f"#rule-{index}")
        if index == 4:
            field.select_option(value)
        elif index == 9:
            expect(field).to_have_value(value)
        else:
            field.fill(value)
    w.press("rule-save")
    expect(p.locator("#experience-publish")).to_be_disabled()
    w.press("experience-test")
    w.press("cases")
    expect(p.locator("#dialog tbody tr")).to_have_count(4)
    expect(p.locator("#dialog")).to_contain_text("工程反例")
    expect(p.locator("#dialog")).to_contain_text("F-CALL.call = text")
    expect(p.locator("#dialog")).to_contain_text("预期 不成立，实测 不成立")
    p.keyboard.press("Escape")
    w.press("experience-publish")
    w.step(8)
    p.select_option("#mode-select", "intranet")
    w.fill("endpoint", "http://127.0.0.1:50123/v1")
    w.fill("model", "fixture-v1")
    w.press("connection-save")
    assert not c.state["connection"]["allow_redacted"]
    expect(p.locator("#mode span")).to_have_text("内网模型")
    w.step(4)
    w.run()
    assert c.rows("trace", target="model")[0]["fallback"] == "REDACTION_DENIED"
    w.step(5)
    expect(p.locator("#content")).to_contain_text("未启用脱敏发送")
    w.press("next")
    w.press("confirm")
    w.press("confirm-save")
    w.press("next")
    w.choices["template"] = w.files / "experience.xlsx"
    w.press("template")
    w.press("export")
    expect(p.locator("#notice.warn")).to_contain_text("工作表名称或数量不符合要求")
    expect(p.locator("#notice.warn")).to_contain_text("(WRONG_WORKSHEET)")
    assert not list(w.output.glob("BusConfig-*"))
    w.press("template")
    w.choices["template"] = w.files / "template.xlsx"
    w.press("template")
    w.press("export")
    (result,) = c.rows("exports")
    assert result["blank"] is True
    before = c.rows("events")
    expect(p.locator("#content")).to_contain_text("整组不计入严格对照")
    w.press("reference-blank")
    (blank,) = w.output.glob("Comparison-*/人工对照空表.xlsx")
    w.choices["reference"] = blank
    w.press("reference-compare")
    expect(p.locator("#content")).to_contain_text("独立差异.xlsx")
    assert c.rows("events") == before and c.selections() == COMPLETE
    assert len(list(w.output.glob("Comparison-*/独立差异.xlsx"))) == 1


def test_prior_version_upgrades_as_a_copy_after_losing_the_reply(window):
    w, p, c = window, window.page, window.pipe
    old = prior(c.home)
    before = evidence(old)
    w.reload(("project.upgrade", "project_published"))
    expect(p.locator("#upgrade-" + PRIOR)).to_have_text("备份并升级")
    w.press("upgrade-" + PRIOR)
    w.press("retry")
    expect(p.locator("#notice")).to_contain_text("上次操作已保存")
    assert len(c.rows("projects")) == 2 and c.state["project"] != PRIOR
    assert len(list(w.output.glob("backup-*"))) == 1
    assert len(c.rows("events")) == 1 and evidence(old) == before
    w.step(1)
    expect(p.locator("#upgrade-" + PRIOR)).to_be_enabled()


def test_accessible_status_tracks_a_live_worker_and_nine_systems(window):
    status = window.page.get_by_role("status", name="本地就绪 · v1 · 9 个系统", exact=True)
    expect(status).to_be_visible(timeout=2500)
    window.pipe.stop()
    offline = window.page.get_by_role("status", name="工作进程未连接", exact=True)
    expect(offline).to_be_visible(timeout=10000)
    window.press("retry")
    expect(status).to_be_visible()


def test_original_layout_preview_cancel_chapters_and_pinned_decision(window, tmp_path):
    from synthetic.renderers.quartz import render as render_quartz

    w = window
    c, p = w.pipe, w.page
    q = render_quartz(tmp_path / "合成原件", reviewed=True)
    w.files = q
    w.fill("project-name", "原件复核")
    w.fill("actor", "示例审核员")
    w.press("create")
    w.choices["library"] = None
    w.press("library-import")
    assert c.state["library_draft"] is None
    w.choices["library"] = q / "library.docx"
    w.press("library-import")
    w.screen("word-library")
    w.press("chapter-6")
    modal = p.locator("#dialog")
    expect(modal).to_contain_text("08.2.01 1号图案")
    expect(modal).to_contain_text("旧图")
    expect(modal).to_contain_text("修订删除")
    w.screen("word-history")
    w.press("chapters-next")
    expect(modal).to_contain_text("再显示图案")
    expect(modal).to_contain_text("表 1.1")
    p.keyboard.press("Escape")
    w.press("library-publish")
    w.press("next")
    for key in ("experience-import", "experience-test", "experience-publish", "next"):
        w.press(key)
    w.choices["pins"] = None
    for role in ("vehicle", "pins", "switches", "logic"):
        w.press("pick-" + role)
    expect(p.locator("#calibrate")).to_be_disabled()
    del w.choices["pins"]
    w.press("pick-pins")
    before = c.state
    w.press("calibrate")
    expect(modal).to_contain_text("核对原件版式")
    expect(modal).to_contain_text("填表说明")
    expect(modal).to_contain_text("订货要求")
    expect(modal).to_contain_text("A5")
    expect(p.locator("#calibration-confirm")).to_be_in_viewport(ratio=0.99)
    w.screen("order-preview")
    w.press("layout-pins")
    expect(modal).to_contain_text("接线明细")
    expect(modal).to_contain_text("规划")
    expect(modal).to_contain_text("001")
    w.press("layout-logic")
    expect(modal).to_contain_text("时窗（毫秒）")
    w.press("calibration-cancel")
    assert c.state == before and not p.locator("#dialog").is_visible()
    w.press("calibrate")
    # Delay only the host reply. A confirmation in flight no longer offers
    # a cancellation which could not undo an already committed binding.
    p.evaluate(
        """() => {
          const bridge = window.__TAURI__.core;
          const original = bridge.invoke;
          bridge.invoke = async (op, args) => {
            if (args.body?.op === "order.bind") {
              await new Promise(done => { window.continueBind = done; });
            }
            return original(op, args);
          };
        }"""
    )
    w.focus("#calibration-confirm")
    p.keyboard.press("Enter")
    p.wait_for_function("typeof window.continueBind === 'function'")
    expect(modal).to_be_hidden()
    expect(p.locator("#notice")).to_contain_text("正在核对原件")
    p.evaluate("window.continueBind()")
    w.wait()
    assert c.state["binding"]["layouts"]
    w.screen("original-bound")
    w.press("next")
    w.press("start")
    p.locator("#compare-F-Q-S1-08_2").wait_for()
    w.wait()
    assert len(c.selections()) == 9
    events = c.rows("events")
    w.press("rule-checks")
    expect(modal).to_contain_text("已检索")
    expect(modal).to_contain_text("已触发")
    expect(modal).to_contain_text("CALL-AIR.1")
    references = modal.locator(".rule-sources button")
    expect(references.first).to_be_visible()
    assert references.evaluate_all("buttons => buttons.every(b => b.offsetHeight <= 68)")
    w.screen("rule-trace")
    w.press("impact-0")
    expect(modal).to_contain_text("决定未变")
    expect(modal).to_contain_text("0 组决定变化")
    assert c.rows("events") == events
    w.press("impact-back")
    p.keyboard.press("Escape")
    w.press("compare-F-Q-S5-08_2")
    w.press("open-scopes")
    expect(modal).to_contain_text("PANEL-5")
    expect(modal).to_contain_text("2026-05-01")
    expect(modal).to_contain_text("时窗（毫秒） 0")
    expect(modal).to_contain_text("首次按下")
    w.press("scope-source-0-0")
    expect(modal).to_contain_text("订单证据")
    expect(modal).to_contain_text("本单")
    p.keyboard.press("Escape")
    w.press("compare-F-Q-S1-08_2")
    w.press("open-scopes")
    expect(modal).to_contain_text("ART-1")
    expect(modal).to_contain_text("ART-2")
    w.press("scopes-back")
    w.press("original-6")
    expect(modal).to_contain_text("日光")
    w.press("chapter-back")
    expect(modal).to_contain_text("候选比较")
    p.keyboard.press("Escape")
    w.step(4)
    w.case = "alternative"
    for role in ("vehicle", "pins", "switches", "logic"):
        w.press("pick-" + role)
    w.press("calibrate")
    expect(modal).to_contain_text("复用已核对版式")
    p.set_viewport_size({"width": 640, "height": 460})
    w.screen("order-reuse")
    expect(p.locator("#calibration-confirm")).to_be_in_viewport(ratio=0.99)
    w.press("calibration-cancel")
    assert len(c.selections()) == 9


@pytest.mark.browser_context_args(device_scale_factor=1.5)
def test_native_long_names_source_changes_and_recalibration(window, tmp_path):
    from synthetic.renderers.quartz import SCHEDULES, schedule
    from synthetic.renderers.quartz import render as render_quartz
    from synthetic.renderers.quartz_word import chapters

    w, p, c = window, window.page, window.pipe
    p.set_viewport_size({"width": 640, "height": 420})
    w.files = render_quartz(tmp_path / "长名称", reviewed=True)
    doc = chapters()
    doc.paragraphs[2].text = "08.2 " + "展" * 2048
    doc.paragraphs[5].text = "08.2.01 " + "图" * 2048
    path = w.files / "library.docx"
    doc.save(path)
    w.choices["library"] = path
    w.fill("project-name", "长标题")
    w.fill("actor", "示例审核员")
    for key in ("create", "library-import", "chapter-6"):
        w.press(key)
    expect(p.locator(".chapter-list")).to_be_in_viewport()
    expect(p.locator(".chapter-list")).to_contain_text("图" * 2048)
    p.keyboard.press("Escape")
    for key in (
        "library-publish",
        "next",
        "experience-import",
        "experience-test",
        "experience-publish",
        "next",
    ):
        w.press(key)

    def write(role, *, changed=False, drift=False, invalid=False, oversize=False):
        workbook = schedule(role)
        sheet = workbook.active
        sheet["B2"] = "展" * 128
        sheet["D2"] = "V" * 128
        if changed:
            sheet["F8"] = "更新后的提示"
        if invalid:
            sheet["C5"] = "未登记标题"
        if oversize:
            sheet["A6"] = "🚌" * 16384
        if drift:
            sheet.title = "调整后的端子表"
        workbook.save(w.files / "orders" / "complete" / (role + ".xlsx"))
        workbook.close()

    for role in SCHEDULES:
        write(role)
        w.press("pick-" + role)
    before = c.state
    write("pins", invalid=True)
    w.press("calibrate")
    expect(p.locator("#notice")).to_contain_text("请检查引脚定义的 C5 位置")
    assert c.state == before
    write("pins", oversize=True)
    w.press("calibrate")
    expect(p.locator("#notice")).to_contain_text("引脚定义的 A6 位置的文字超出审核表单元格上限")
    assert c.state == before
    write("pins")
    w.press("calibrate")
    expect(p.locator("#calibration-confirm")).to_be_in_viewport(ratio=0.99)
    p.locator(".calibration summary").click()
    expect(p.locator(".calibration details")).to_contain_text("展" * 128 + " · " + "V" * 128)
    write("logic", changed=True)
    w.press("calibration-confirm")
    expect(p.locator("#notice")).to_contain_text("请重新核对原件版式")
    assert c.state == before
    w.press("calibrate")
    w.press("calibration-confirm")
    saved = c.state
    assert saved["binding"]["layouts"]
    write("pins", drift=True)
    for role in SCHEDULES:
        w.press("pick-" + role)
    w.press("calibrate")
    expect(p.locator("#dialog")).to_contain_text("版式已变化")
    w.press("recalibrate")
    w.press("layout-pins")
    expect(p.locator("#dialog")).to_contain_text("调整后的端子表")
    p.keyboard.press("Escape")
    assert c.state == saved


@pytest.mark.parametrize("confirmed", [False, True])
def test_earlier_schedule_is_read_only_and_offers_rebinding(
    window, bound_original, monkeypatch, confirmed
):
    w, p = window, window.page
    old, head, _ = earlier_scoped_run(
        bound_original, monkeypatch, pending_export=w.output if confirmed else None
    )
    project = old.state["project"]
    events = old.rows("events")
    old.close()
    w.pipe.home = old.home
    w.reload()
    w.press("open-" + project)
    content = p.locator("#content")
    expect(content).to_contain_text("重新绑定")
    w.step(5)
    expect(content).to_contain_text("旧版原件")
    expect(content).not_to_contain_text("可进入确认")
    expect(p.locator("#start")).to_have_count(0)
    expect(p.locator("#compare-F-Q-S5-08_2")).to_be_visible()
    w.step(6)
    expect(content).to_contain_text("只读版本")
    expect(content).not_to_contain_text("可确认")
    expect(content).not_to_contain_text("修改工作版")
    expect(content).not_to_contain_text("确认时将再次核验")
    expect(p.locator("#confirm")).to_have_count(0)
    w.screen("legacy-confirmed" if confirmed else "legacy-candidate")
    w.step(7)
    expect(content).to_contain_text("旧版原件")
    expect(p.locator("#export")).to_have_count(0)
    assert w.pipe.rows("events") == events and w.pipe.state["revision"] == head["revision"]
    if confirmed:
        expect(content).to_contain_text("已确认")
        [pending] = w.pipe.rows("exports", target="pending")
        [folder] = w.output.glob("BusConfig-*")
        contents = {x.name: x.read_bytes() for x in folder.iterdir()}
        w.press("recover-" + pending["key"])
        expect(p.locator("#notice")).to_contain_text("已生成并核验两份工作簿")
        assert not w.pipe.rows("exports", target="pending")
        assert len(w.pipe.rows("exports")) == 1
        assert {x.name: x.read_bytes() for x in folder.iterdir()} == contents
        expect(p.locator("#export")).to_have_count(0)
    w.press("next")
    expect(p.locator("#calibrate")).to_be_visible()
    expect(content).to_contain_text("旧版原件")


def test_review_traces_follow_the_displayed_revision_after_a_clarification(window, tmp_path):
    from synthetic.renderers.quartz import render as render_quartz
    from tests.desktop.test_native_workstation import accept, grants, preview, publish_conditions
    from tests.desktop.test_schedule_facts import write_originals
    from tests.desktop.test_scoped_experience import PRESS_ENTRY, S5, publish

    w, p, c = window, window.page, window.pipe
    q = render_quartz(tmp_path / "补证", reviewed=True)
    w.files = q
    w.choices["library"] = q / "library.docx"
    w.ready()
    publish_conditions(c, q, {S5: ("action", "ALERT")})
    publish(c, [PRESS_ENTRY])
    write_originals(q / "orders/complete", {"logic": {"F8": None, "I8": "再次按下禁止ALERT"}})
    files = grants(c, q)
    accept(c, files, preview(c, files))
    original = c.run()["revision"]
    w.step(6)
    [fact] = [t for t in c.rows("targets", target=S5) if t["property"] == "action"]
    p.locator("#correction-target").select_option(fact["fact_id"])
    w.fill("correction-value", "ALERT")
    w.fill("correction-reason", "核实首次动作")
    w.press("preview")
    w.press("apply-review")
    corrected = c.state["revision"]
    assert corrected != original
    content = p.locator("#content")
    expect(content.get_by_text("可确认", exact=True)).to_be_visible()
    w.press("confirm")
    w.press("confirm-save")
    expect(content).to_contain_text("确认回执")
    expect(content.get_by_text("可确认", exact=True)).to_have_count(0)
    expect(content.get_by_text("已确认", exact=True)).to_be_visible()
    expect(content).not_to_contain_text("确认时将再次核验")
    current = c.edit(
        dict(action="clarify", target=fact["fact_id"], value="BEEP", reason="重新核实动作")
    )["revision"]
    assert len({current, corrected, original}) == 3
    w.reload()
    w.step(6)
    before = c.state, c.rows("events")
    modal = p.locator("#dialog")
    for view in ("root", "current", "confirmed"):
        w.press("view-" + view)
        if view == "confirmed":
            expect(content).to_contain_text("当时通过核验")
            expect(content.get_by_text("可确认", exact=True)).to_have_count(0)
            expect(p.locator("#confirm")).to_have_count(0)
        expect(p.locator("#rule-checks")).to_be_visible()
        w.press("rule-checks")
        if view == "root":
            expect(modal).to_contain_text(original[:10])
            expect(modal).to_contain_text("待核实 · 再次按下禁止ALERT")
            expect(modal).not_to_contain_text("人工补证")
        else:
            revision, value = (current, "BEEP") if view == "current" else (corrected, "ALERT")
            expect(modal).to_contain_text(revision[:10])
            expect(modal).to_contain_text(f"F8 · logic.action = {value}（人工补证）")
            if view == "confirmed":
                expect(modal).not_to_contain_text("待核实 · 再次按下禁止ALERT")
                w.screen("reviewed-rule")
            w.press("impact-0")
            expect(modal).to_contain_text("只对首次运行 R0 核对影响")
        p.keyboard.press("Escape")
    assert before == (c.state, c.rows("events"))


def test_uncertain_current_reading_keeps_the_original_cell_available(window, tmp_path):
    from synthetic.renderers.quartz import render as render_quartz
    from tests.desktop.test_schedule_facts import write_originals

    w, p, c = window, window.page, window.pipe
    w.files = render_quartz(tmp_path / "历史措辞", reviewed=True)
    w.choices["library"] = w.files / "library.docx"
    wording = "旧版：提示"
    write_originals(w.files / "orders/complete", {"logic": {"F8": wording}})
    w.ready()
    for key in (
        "pick-vehicle",
        "pick-pins",
        "pick-switches",
        "pick-logic",
        "calibrate",
        "calibration-confirm",
        "next",
        "start",
    ):
        w.press(key)
    p.locator("#compare-F-Q-S5-08_2").wait_for()
    w.wait()
    assert len(c.selections()) == 8
    before = c.rows("events")
    w.press("compare-F-Q-S5-08_2")
    w.press("open-scopes")
    modal = p.locator("#dialog")
    entry = modal.get_by_role("row").filter(has_text="待核实 · " + wording)
    expect(entry).to_contain_text("PANEL-5")
    expect(entry).not_to_contain_text("反证")
    w.screen("quoted-action")
    entry.get_by_role("button", name="依据 F8", exact=True).press("Enter")
    w.wait()
    expect(modal).to_contain_text("订单证据")
    expect(modal).to_contain_text(wording)
    assert before == c.rows("events")


@pytest.mark.parametrize(
    "multiplex,direct,deferred",
    [
        ("常用", False, False),
        ("/", False, False),
        ("/", True, False),
        ("旧版：常用", False, False),
        ("/", True, True),
        ("维护", False, False),
    ],
    ids=["active", "pending", "independent", "quotation", "deferred", "maintenance"],
)
def test_device_rule_receipt_evidence_and_matched_impact(
    window, tmp_path, multiplex, direct, deferred
):
    from synthetic.renderers.quartz import render as render_quartz
    from tests.desktop.test_schedule_facts import write_originals
    from tests.desktop.test_scoped_experience import BASE, HARD, HINT, S4, S5

    w, p = window, window.page
    q = render_quartz(tmp_path / "同设备经验", reviewed=True)
    w.files = q
    w.choices["library"] = q / "library.docx"
    write_originals(
        q / "orders/complete",
        {
            "switches": {"I7": (f"功能 {S4} 必需\n" if direct else "") + "设置 pattern = flash"},
            "pins": {"H8": multiplex, "H9": "维护" if multiplex == "维护" else "常用"},
            "logic": {"F8": "显示图标。是否提示？"} if deferred else {},
        },
        pair=True,
    )
    w.fill("project-name", "同设备经验复核")
    w.fill("actor", "示例审核员")
    for name in ("create", "library-import", "library-publish", "next"):
        w.press(name)
    modal = p.locator("#dialog")
    for row in (BASE, HARD, HINT):
        w.press("rule-add")
        for i, value in enumerate(row.values()):
            if value is None:
                continue
            control = p.locator(f"#rule-{i}")
            if i == 4:
                control.select_option(value)
            elif i == 9:
                expect(control).to_have_value(value)
                expect(control).to_be_disabled()
            else:
                control.fill(value)
        w.press("rule-save")
        expect(modal).to_be_hidden()
    w.press("experience-test")
    w.press("cases")
    expect(modal).to_contain_text("不同设备各满足部分条件")
    expect(modal).to_contain_text("例外缺证")
    expect(modal).to_contain_text("pins.direction = 输出")
    p.keyboard.press("Escape")
    for name in (
        "experience-publish",
        "next",
        "pick-vehicle",
        "pick-pins",
        "pick-switches",
        "pick-logic",
        "calibrate",
        "calibration-confirm",
        "next",
        "start",
    ):
        w.press(name)
    p.locator("#compare-" + S5).wait_for()
    w.wait()
    before = w.pipe.rows("events")
    if multiplex == "维护":
        assert S4 not in w.pipe.selections()
        w.press("rule-checks")
        row = modal.get_by_role("row").filter(has=p.get_by_text("NEED.1", exact=True))
        expect(row).to_contain_text("被字段例外阻止")
        marked = row.get_by_role("button").filter(has_text="命中例外")
        expect(marked).to_have_count(1)
        expect(marked).to_contain_text("H8 · pins.multiplex = 维护")
        expect(row.get_by_role("button", name="H9 · pins.multiplex = 维护")).to_be_visible()
        marked.scroll_into_view_if_needed()
        w.screen("matching-exception")
        marked.press("Enter")
        w.wait()
        expect(modal).to_contain_text("订单证据")
        expect(modal).to_contain_text("接线明细 · H8")
        expect(modal.locator("pre.source")).to_have_text("维护")
        assert before == w.pipe.rows("events")
        return
    if multiplex == "旧版：常用":
        assert S4 not in w.pipe.selections()
        w.press("rule-checks")
        row = modal.get_by_role("row").filter(has=p.get_by_text("NEED.1", exact=True))
        cell = row.get_by_role("button", name="H8 · pins.multiplex = 待核实 · " + multiplex)
        expect(cell).to_be_visible()
        w.screen("unverified-source")
        cell.press("Enter")
        w.wait()
        expect(modal).to_contain_text("订单证据")
        expect(modal).to_contain_text(multiplex)
        assert before == w.pipe.rows("events")
        return
    if multiplex == "/":
        count = 9 if direct and not deferred else 8
        assert len(w.pipe.selections()) == count
        if deferred:
            assert S4 in w.pipe.selections() and S5 not in w.pipe.selections()
        w.press("rule-checks")
        row = modal.get_by_role("row").filter(has=p.get_by_text("NEED.1", exact=True))
        expect(row).to_contain_text("订单已明确要求该功能" if direct else "目标待核")
        expect(row).to_contain_text("pins.multiplex = /")
        assert row.locator(".rule-sources button").evaluate_all(
            "buttons => buttons.length > 1 && buttons.every(b => b.offsetHeight <= 68)"
        )
        row.scroll_into_view_if_needed()
        expect(row).to_contain_text(f"保留 {count} 组选择，整单不可确认")
        if deferred:
            expect(row).to_contain_text(S5 + " 仍待核，未选版本")
            w.screen("deferred-rule")
        else:
            w.screen("independent-rule" if direct else "pending-rule")
        row.get_by_role("button", name="核对影响").press("Enter")
        w.wait()
        expect(modal).to_contain_text("决定未变")
        expect(modal).to_contain_text("0 组决定变化")
        if deferred:
            expect(modal).to_contain_text("移除后待复核")
            expect(modal).not_to_contain_text("移除规则后，对照结果通过校验")
        elif direct:
            expect(modal).to_contain_text("需求和选型未变。移除规则后，对照结果通过校验")
        assert before == w.pipe.rows("events")
        return
    assert len(w.pipe.selections()) == 9
    w.press("compare-" + S5)
    expect(modal).to_contain_text("复核建议 · LOOK.1")
    p.keyboard.press("Escape")
    w.press("rule-checks")
    for value in ("设备 ART-1", "已推导", "已触发", "已加入复核建议", "依据推导 ENTRY.1"):
        expect(modal).to_contain_text(value)
    w.screen("device-rules")

    def compare(key):
        row = modal.get_by_role("row").filter(has=p.get_by_text(key, exact=True))
        row.get_by_role("button", name="核对影响").press("Enter")
        w.wait()

    compare("ENTRY.1")
    expect(modal).to_contain_text("影响未证实")
    expect(modal).to_contain_text("引用规则 LOOK.1、NEED.1")
    w.press("impact-back")
    compare("NEED.1")
    expect(modal).to_contain_text("1 组决定变化")
    expect(modal).to_contain_text("规则目标")
    w.press("impact-back")
    compare("LOOK.1")
    expect(modal).to_contain_text("决定未变")
    assert before == w.pipe.rows("events")


@pytest.mark.parametrize(
    "ban,recover",
    [(True, None), (False, None), (True, "lost"), (True, "state"), (True, "experience")],
    ids=["choices", "eligibility", "recover-warning", "failed-refresh", "failed-render"],
)
def test_review_historical_losses_before_publishing_a_tested_draft(
    window, tmp_path, ban, recover, monkeypatch
):
    from synthetic.renderers.quartz import render as render_quartz
    from tests.desktop.test_native_workstation import expected
    from tests.desktop.test_scoped_experience import BASE, HARD, HINT, S4

    w, p, c = window, window.page, window.pipe
    q = render_quartz(tmp_path / "历史订单", reviewed=True)
    w.files = q
    w.choices["library"] = q / "library.docx"
    w.fill("project-name", "历史回归")
    w.fill("actor", "复核员")
    for step in (
        "create",
        "library-import",
        "library-publish",
        "next",
        "experience-import",
        "experience-test",
    ):
        w.press(step)
    expect(p.locator("#content")).to_contain_text("未做历史订单对照")
    expect(p.locator("#dialog")).to_be_hidden()
    for step in (
        "experience-publish",
        "next",
        "pick-vehicle",
        "pick-pins",
        "pick-switches",
        "pick-logic",
        "calibrate",
        "calibration-confirm",
        "next",
        "start",
    ):
        w.press(step)
    p.locator("#compare-" + S4).wait_for()
    w.wait()
    assert len(c.selections()) == 9
    previous = c.state["experience"]
    revision = c.state["revision"]
    rule = HARD | {"作用": "禁止", "目标版本": expected("111111111")[S4]} if ban else HARD
    c.edit_experience([BASE, rule, HINT])
    w.step(3)
    expect(p.locator("#experience-publish")).to_be_disabled()
    w.press("experience-test")
    modal = p.locator("#dialog")
    loss = ("草稿 0 项", "不再选用 9 组", S4) if ban else ("草稿 9 项", "不再选用 0 组")
    lost_eligibility = "原版本当时通过核验，草稿未通过核验"
    for text in ("历史回归", "原版本 9 项", lost_eligibility, "NEED.1", *loss):
        expect(modal).to_contain_text(text)
    expect(modal).not_to_contain_text("原版本可确认")
    w.screen("history-regression" if ban else "history-eligibility")
    p.keyboard.press("Escape")
    expect(p.locator("#check-revision")).to_have_value(revision)
    before = c.state, c.rows("events"), c.rows("revisions")
    w.press("release-check")
    expect(modal).to_contain_text("发布前请核对")
    assert before == (c.state, c.rows("events"), c.rows("revisions"))
    assert c.state["experience"] == previous and c.state["revision"] == revision
    p.keyboard.press("Escape")
    if recover == "lost":
        w.reload(("experience.publish", "after_commit"))
    elif recover:
        # Deliver the successful publish reply, then fail one state or screen read.
        send = c.send
        acknowledged = False

        def fail_once(op, **params):
            nonlocal acknowledged
            if acknowledged and op == "read" and params["queries"][0]["resource"] == recover:
                acknowledged = False
                raise Fault("STORAGE_ERROR")
            result = send(op, **params)
            if op == "experience.publish":
                acknowledged = True
            return result

        monkeypatch.setattr(c, "send", fail_once)
    w.press("experience-publish")
    notice = p.locator("#notice")
    if recover:
        if recover != "lost":
            expect(notice).to_contain_text("不再选用 9 组")
        expect(p.locator("#status")).to_have_text("工作进程未连接")
        w.press("retry")
        expect(notice).to_contain_text("上次操作已保存")
        events = [r for r in c.rows("events") if r["op"] == "experience.publish"]
        assert len(events) == 2
        [saved] = c.rows("command", target=events[0]["key"])
        assert saved["result"]["regression"]["revision"] == revision
        w.screen("recovered-release")
    expect(notice).to_contain_text("已发布经验版本")
    expect(notice).to_contain_text(lost_eligibility)
    expect(notice).not_to_contain_text("原版本可确认")
    expect(notice).to_contain_text("不再选用 9 组" if ban else "0 组决定变化")
    expect(notice).to_have_class("warn")
    assert c.state["experience"] != previous
    if recover:
        published = c.state, c.rows("events")
        w.reload()
        assert published == (c.state, c.rows("events"))
        expect(notice).not_to_contain_text("上次操作已保存")


def test_broken_latest_run_is_not_silently_replaced_with_an_earlier_order(window):
    from contextlib import closing

    from busconfig.desktop.schema import transaction
    from busconfig.desktop.store import project_connection

    w, p, c = window, window.page, window.pipe
    w.ready()
    w.run()
    earlier = c.state["revision"]
    latest = c.run()["revision"]
    [source] = c.rows("experience")
    draft = c.edit_experience([source | {"版本": "2"}])["draft"]
    assert c.mutate("experience.test", draft=draft)["passed"]
    project = c.state["project"]
    c.close()
    with closing(project_connection(c.home / project / "project.sqlite")) as db, transaction(db):
        db.execute("UPDATE revisions SET parent=id WHERE id=?", (latest,))
    c.send("project.open", project=project)
    w.step(3)
    selector = p.locator("#check-revision")
    expect(selector).to_have_value("")
    expect(selector.locator("option:checked")).to_contain_text("完成记录不一致")
    before = c.state, c.rows("events")
    for action in ("release-check", "experience-publish"):
        w.press(action)
        expect(p.locator("#notice")).to_contain_text("INVALID_RUN")
        expect(p.locator("#dialog")).to_be_hidden()
        assert before == (c.state, c.rows("events"))
    selector.select_option(earlier)
    w.press("release-check")
    expect(p.locator("#dialog")).to_contain_text(earlier[:10])
    assert before == (c.state, c.rows("events"))


def test_inactive_changes_remain_visible_when_an_earlier_rule_is_active(window):
    from tests.desktop.test_release_checks import _trim_ban

    w, p, c = window, window.page, window.pipe
    w.ready()
    w.run()
    [source] = c.rows("experience")
    c.edit_experience([source, _trim_ban(source, "2026-05-01")])
    w.step(3)
    w.press("experience-test")
    modal = p.locator("#dialog")
    expect(modal).to_contain_text("只核对本单的业务日和范围")
    expect(modal).to_contain_text("范围和日期适用 1 / 2 条")
    expect(modal).to_contain_text("未覆盖 1 条新增或修改的规则")
    expect(modal).to_contain_text("TRIM.2")
    p.keyboard.press("Escape")
    w.press("experience-publish")
    expect(p.locator("#notice")).to_contain_text("未覆盖 1 条新增或修改的规则")
    expect(p.locator("#notice")).to_have_class("warn")


def test_retesting_preserves_the_chosen_r0_and_discloses_zero_scope_coverage(window):
    w, p, c = window, window.page, window.pipe
    w.ready()
    w.run()
    earlier = c.state["revision"]
    c.bind(w.files, "alternative")
    latest = c.run()["revision"]
    [source] = c.rows("experience")
    ban = source | {"版本": "2", "作用": "禁止", "前提版本": None}
    c.edit_experience([ban])
    w.step(3)
    w.press("experience-test")
    modal = p.locator("#dialog")
    expect(modal).to_contain_text(latest[:10])
    expect(modal).to_contain_text("不再选用 0 组")
    p.keyboard.press("Escape")
    selector = p.locator("#check-revision")
    selector.select_option(earlier)

    def check_locked(step):
        p.evaluate(
            """() => {
              const bridge = window.__TAURI__.core;
              const original = bridge.invoke;
              bridge.invoke = async (op, args) => {
                const reply = await original(op, args);
                if (args.body?.queries?.[0].resource === "release_checks" ||
                    args.body?.op === "experience.publish") {
                  bridge.invoke = original;
                  document.body.dataset.waiting = "reply";
                  await new Promise(done => { window.resumeCheck = done; });
                  delete document.body.dataset.waiting;
                }
                return reply;
              };
            }"""
        )
        w.focus("#" + step)
        p.keyboard.press("Enter")
        p.locator("body[data-waiting=reply]").wait_for()
        expect(selector).to_be_disabled()
        p.evaluate("window.resumeCheck()")
        w.wait()

    for step in ("release-check", "experience-test"):
        check_locked(step)
        expect(selector).to_be_enabled()
        expect(modal).to_contain_text(earlier[:10])
        expect(modal).to_contain_text("不再选用 9 组")
        expect(modal).to_contain_text("范围和日期适用 1 / 1 条")
        p.keyboard.press("Escape")
        expect(selector).to_have_value(earlier)
    c.edit_experience([ban | {"版本": "3", "生效日期": "2026-05-01"}])
    w.step(3)
    w.press("experience-test")
    expect(modal).to_contain_text(earlier[:10])
    expect(modal).to_contain_text("业务日期 2026-04-01")
    expect(modal).to_contain_text("未覆盖草稿的生效期或适用范围")
    expect(modal).to_contain_text("范围和日期适用 0 / 1 条")
    expect(modal).to_contain_text("不再选用 0 组")
    assert c.state["revision"] == latest
    p.keyboard.press("Escape")
    check_locked("experience-publish")
    event = next(row for row in c.rows("events") if row["op"] == "experience.publish")
    [command] = c.rows("command", target=event["key"])
    assert command["result"]["regression"]["revision"] == earlier
    assert command["result"]["regression"]["in_scope_count"] == 0
    expect(p.locator("#notice")).to_contain_text("未覆盖草稿的生效期或适用范围")
    expect(p.locator("#notice")).to_have_class("warn")
