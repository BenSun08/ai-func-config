"use strict";

(() => {
  const {
    $,
    state: s,
    names,
    h,
    btn,
    icon,
    pill,
    notice,
    invoke,
    send,
    rows,
    save,
    restore,
    reset,
    guard,
    go,
    render,
    disconnect,
    refresh,
    explain,
  } = UI;
  const keys = Object.keys(names);
  const connected = () => s.ready && !s.busy;
  // The icon alone cannot distinguish disabled, intranet and external settings.
  const compact = matchMedia("(max-width: 900px), (max-height: 740px)");
  function placeMode() {
    $(compact.matches ? "status" : "retry").before($("mode"));
  }
  compact.addEventListener("change", placeMode);
  placeMode();
  function nav() {
    const p = s.project;
    const group = $("nav");
    group.replaceChildren();
    const done = {
      library: p?.library,
      experience: p?.experience,
      order: p?.binding,
      run: p?.revision,
      review: p?.confirmed,
    };
    for (const [index, key] of keys.entries()) {
      if (index === 1 || index === 4 || index === 7) {
        group.append(h("span", "rail-caption", { 1: "准备资料", 4: "整单处理", 7: "偏好" }[index]));
      }
      const item = btn(names[key], () => go(key), "nav-" + key, "nav-item", !p && index > 0, key);
      item.setAttribute("aria-label", names[key]);
      item.title = names[key] + " · Alt+" + (index + 1);
      item.setAttribute("aria-keyshortcuts", "Alt+" + (index + 1));
      if (s.screen === key) item.setAttribute("aria-current", "page");
      if (done[key]) item.append(h("span", "rail-tick", icon("check")));
      group.append(item);
    }
    $("crumb").textContent = names[s.screen];
    $("top-identity").replaceChildren();
    if (p) {
      const caption = h("b", "truncate", p.name);
      caption.title = p.name;
      $("top-identity").append(
        caption,
        pill(p.confirmed ? "已确认" : p.revision ? "工作版" : "准备中", p.confirmed ? "green" : "")
      );
    }
    const setting = p?.connection?.mode || "disabled";
    const mode = $("mode");
    if (mode.dataset.mode !== setting) {
      const label = { disabled: "模型已禁用", intranet: "内网模型", external: "外部模型" }[setting];
      mode.dataset.mode = setting;
      mode.setAttribute("aria-label", label);
      mode.replaceChildren(icon("link"), h("span", "", label));
    }
  }
  UI.nav = nav;

  function fail() {
    s.ready = false;
    disconnect();
    notice("连接中断。请检查本地运行环境并重新连接。", true);
  }
  async function connect() {
    $("retry").disabled = true;
    const old = s.project?.project || restore("project");
    const last = restore("screen");
    const pending = restore("pending");
    const prior = s.project;
    reset();
    s.project = null;
    s.ready = false;
    UI.connectionStatus("正在连接…");
    try {
      const health = await invoke("reconnect");
      s.systems = await rows("systems");
      s.ready = true;
      s.screen = "projects";
      UI.connectionStatus(
        "本地就绪 · v" + health.version + " · " + s.systems.length + " 个系统",
        "online"
      );
      let message = "";
      let checked, publication;
      const installing = ["project.create", "project.restore", "project.upgrade"].includes(pending?.op);
      const [recovered] = installing ? await rows("projects", { target: pending.key }) : [];
      const projects = await rows("projects");
      const desired =
        recovered ||
        projects.find((p) => p.project === old) ||
        (!old && projects.length === 1 && projects[0]);
      if (desired && !desired.error && !desired.upgrade) {
        try {
          s.project = await send("project.open", { project: desired.project });
          await refresh();
          if (recovered) s.screen = UI.next(s.project);
          else if (keys.includes(last)) s.screen = last;
          else s.screen = UI.next(s.project);
          const location = restore("location");
          if (
            location?.project === s.project.project &&
            location.revision === s.project.revision &&
            location.generation === s.project.generation &&
            location.screen === s.screen
          ) {
            s.view = location.view;
            s.pages = location.pages || {};
          }
          if (recovered || pending?.project === s.project.project) {
            const [record] = await rows("command", { target: pending.key });
            message =
              record.stage === "committed"
                ? "已核对，上次操作已保存，无需重复提交。"
                : record.stage === "prepared"
                  ? "上次操作尚未完成。请先检查当前状态及待恢复的导出。"
                  : "未找到上次操作记录。请核对项目状态。";
            checked = true;
            if (record.stage === "committed" && record.op === "experience.publish")
              publication = record;
          } else if (prior) message = "已重新连接。临时文件选择和复核预览已清除。";
        } catch (e) {
          s.project = null;
          s.screen = "projects";
          message = explain(e);
        }
      }
      if (installing && !recovered) {
        save("pending", null);
        message = "上次新建、还原或升级未完成。请先核对本机项目。";
      }
      await render(true);
      if (publication) UI.publicationNotice(publication.result?.regression, message);
      else if (message) notice(message, !s.project);
      if (checked) save("pending", null);
    } catch {
      fail();
    } finally {
      $("retry").disabled = false;
    }
  }
  $("retry").title = "重新连接";
  $("retry").setAttribute("aria-label", "重新连接");
  $("retry").addEventListener("click", () => guard(connect));
  $("retry").replaceChildren(icon("refresh"), "重新连接");
  document.querySelector(".skip").addEventListener("click", (e) => {
    e.preventDefault();
    $("content").focus();
  });
  document.addEventListener("keydown", (e) => {
    if (!connected() || $("dialog").open || !e.altKey || e.ctrlKey || e.metaKey) return;
    const key = keys[Number(e.key) - 1];
    if (key && (s.project || key === "projects")) {
      e.preventDefault();
      guard(() => go(key));
    }
  });
  setInterval(async () => {
    if (!connected()) return;
    try {
      await send("health");
    } catch (e) {
      if (e !== "BUSY" && !s.busy) fail();
    }
  }, 3000);
  guard(connect);
})();
