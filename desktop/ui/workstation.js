"use strict";

// Only opaque grants, domain commands and bounded pages cross the Tauri boundary.
const UI = (() => {
  const $ = (id) => document.getElementById(id);
  const state = {
    ready: false,
    busy: false,
    project: null,
    systems: [],
    screen: "projects",
    pages: {},
    picks: {},
    view: null,
    ticker: null,
    running: false,
    edit: null,
  };
  const screens = {};
  const roles = { vehicle: "车型配置", pins: "引脚定义", switches: "开关布局", logic: "逻辑表" };
  const compactName = (text) => {
    const parts = Array.from(text);
    return parts.length > 18 ? parts.slice(0, 17).join("") + "…" : text;
  };
  const names = {
    projects: "项目中心",
    library: "功能库",
    experience: "经验规则",
    order: "订单资料",
    run: "整单选配",
    review: "复核确认",
    delivery: "交付与对照",
    settings: "连接设置",
  };
  const icons = {
    projects: "M3 6V5a1 1 0 0 1 1-1h6l2 3h8a1 1 0 0 1 1 1v11H3z M3 10h18",
    library: "M3 6l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4",
    experience: "M5 3h14v18H5z M9 8h6 M9 12h2 M10 16l2 2 5-5",
    order: "M7 3h8l5 5v13H7z M15 3v6h5 M3 7v12 M10 13h6 M10 17h6",
    run: "M5 3v18l15-9z",
    review: "M20 10a9 9 0 1 1-5-6 M8 11l4 4 9-11",
    delivery: "M4 13v7h16v-7 M12 3v12 M7 10l5 5 5-5",
    settings: "M3 7h4m5 0h9 M3 17h10m5 0h3 M7 5h5v4H7z M13 15h5v4h-5z",
    plus: "M12 4v16 M4 12h16",
    right: "M5 12h14 M13 6l6 6-6 6",
    close: "M6 6l12 12 M18 6L6 18",
    check: "M4 12l5 5L20 6",
    refresh: "M4 11a8 8 0 0 1 14-5l2 3 M20 3v6h-6 M20 13a8 8 0 0 1-14 5l-2-3 M4 21v-6h6",
    upload: "M4 15v5h16v-5 M12 15V3 M6 9l6-6 6 6",
    restore: "M4 11a8 8 0 1 1 2 7 M4 5v6h6 M12 7v5l4 2",
    link: "M7 7v5a5 5 0 0 0 10 0V7z M9 3v4 M15 3v4 M12 17v4",
  };
  function icon(name) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", icons[name]);
    svg.append(path);
    return svg;
  }
  function h(tag, cls, ...children) {
    const element = document.createElement(tag);
    if (cls) element.className = cls;
    for (const child of children.flat()) {
      if (child !== false && child != null)
        element.append(child instanceof Node ? child : String(child));
    }
    return element;
  }
  function btn(label, action, id = "", cls = "", disabled = false, glyph = "") {
    const b = h("button", cls, glyph && icon(glyph), label);
    b.type = "button";
    if (id) b.id = id;
    b.disabled = disabled;
    b.addEventListener("click", () => guard(action));
    return b;
  }
  function field(label, control, hint = "") {
    const l = h("label", "field", h("span", "label", label), control, hint && h("small", "muted", hint));
    return l;
  }
  function input(id, value = "", placeholder = "", maxLength = 160) {
    const el = h("input");
    Object.assign(el, { id, value, placeholder, maxLength, autocomplete: "off", spellcheck: false });
    return el;
  }
  function select(id, items, value = null) {
    const control = h("select");
    control.id = id;
    for (const [key, label] of items) {
      const o = h("option", "", label);
      o.value = key;
      control.append(o);
    }
    if (value != null) control.value = value;
    return control;
  }
  function form(fields, label, id, submit, disabled = false) {
    const b = h("button", "primary", label);
    Object.assign(b, { id, type: "submit", disabled });
    const el = h("form", "stack", ...fields, b);
    el.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!b.disabled) guard(submit);
    });
    return el;
  }
  const pill = (text, color = "") => h("span", "pill " + color, text);
  const line = (...children) => h("div", "line", ...children);
  const actions = (...children) => h("div", "actions", ...children);
  const note = (text) => h("p", "muted", text);
  function heading(title, info = "", ...buttons) {
    return h(
      "div",
      "heading",
      h("div", "", h("h1", "", title), info && note(info)),
      (buttons.length && actions(...buttons)) || null
    );
  }
  function panel(title, ...elements) {
    return h("section", "panel", title && h("h2", "", title), ...elements);
  }
  const empty = (text) => h("div", "empty", text);
  function short(value) {
    return value ? value.replace(/^sha256:/, "").slice(0, 10) : "—";
  }
  function hash(value) {
    const el = h("code", "hash", short(value));
    if (value) el.title = value;
    return el;
  }
  function table(head, rows) {
    if (!rows.length) return empty("暂无记录");
    const frame = h(
      "div",
      "table-wrap",
      h(
        "table",
        "",
        h(
          "thead",
          "",
          h(
            "tr",
            "",
            head.map((col) => h("th", "", col))
          )
        ),
        h(
          "tbody",
          "",
          rows.map((row) =>
            h(
              "tr",
              "",
              row.map((c) => h("td", "", c ?? "—"))
            )
          )
        )
      )
    );
    frame.tabIndex = 0;
    return frame;
  }
  function notice(text = "", bad = false) {
    const box = $("notice");
    box.hidden = !text;
    box.className = bad ? "warn" : "ok";
    const clear = h("button", "icon-only", icon("close"));
    clear.type = "button";
    clear.setAttribute("aria-label", "关闭提示");
    clear.addEventListener("click", () => {
      box.hidden = true;
    });
    box.replaceChildren(h("span", "", text), clear);
  }
  function modal(title, ...children) {
    const dialog = $("dialog");
    const caption = h("h2", "", title);
    caption.id = "dialog-title";
    const close = h("button", "icon-only", icon("close"));
    close.type = "button";
    close.id = "dialog-close";
    close.setAttribute("aria-label", "关闭");
    close.addEventListener("click", () => dialog.close());
    dialog.replaceChildren(line(caption, close), ...children.filter(Boolean));
    if (!dialog.open) dialog.showModal();
    else close.focus({ preventScroll: true });
    dialog.scrollTop = 0;
  }
  const faults = {
    STALE_STATE: "项目已变更，已刷新。请以当前版本重新操作。",
    SCHEDULE_REBIND_REQUIRED: "旧版原件记录仅供回放。请重新核对并绑定四份原件，再运行、复核或新建导出。",
    PREVIEW_CHANGED: "预览已过期或文件内容已变化。请重新核对原件版式。",
    DUPLICATE_INPUT: "发现内容完全相同的文件。请为四份资料分别选取正确的工作簿。",
    MIXED_ORDERS: "订单号、修订或生效日期不一致，请核对四份资料。",
    INCOMPLETE_SYSTEMS: "功能库须包含九个系统的完整版本。",
    WORD_NEW_VERSION_REQUIRED: "已发布的版本清单发生变化，请更换功能库业务版本。",
    STALE_PREVIEW: "预览已过期。请重新预览。",
    INVALID_GRANT: "文件选择已过期。请重新选择。",
    GRANT_LIMIT: "本次打开的文件过多。请关闭并重新打开项目后重新选择。",
    WRONG_PROJECT: "当前项目已变更。请重新打开。",
    PROJECT_BUSY: "项目已在其他窗口打开。请先关闭其他窗口。",
    NOT_ELIGIBLE: "仍有阻断项，暂不能确认。请先复核整单。",
    CONFIRM_FIRST: "请先确认当前版本。",
    INELIGIBLE_SELECTION: "这个版本未通过必要条件核验。",
    INVALID_CLARIFICATION: "无法核验这条澄清。请检查来源和数据类型。",
    SELECTION_CONFLICT: "与其他选配或经验规则冲突。",
    TEMPLATE_MISMATCH: "空白模板和当前发布库不匹配。",
    WRONG_WORKSHEET: "工作表名称或数量不符合要求，请核对所选文件。",
    REFERENCE_MISMATCH: "对照表的订单或功能库版本不匹配。",
    INVALID_DESTINATION: "请选择交付目录之外的可写文件夹。",
    STORAGE_ERROR: "无法读写。请检查文件锁、权限和磁盘空间。",
    OUTPUT_MISMATCH: "文件复核未通过。保留原文件，另选新目录。",
    STAGING_MISMATCH: "无法核验上次操作的临时文件。已保留现场，请先核对原目录和备份。",
    TEST_EXPERIENCE_FIRST: "当前经验草稿尚未通过测试。",
    COUNTEREXAMPLE_REQUIRED: "旧经验仅供回放。请给每条规则填写反例，已发布的规则请使用新版本号。",
    INVALID_COUNTEREXAMPLE: "反例需要同一字段的另一个已登记取值。",
    INCOMPATIBLE_PARENT: "触发值与前提版本的必要属性不一致。请核对前提版本及触发条件。",
    INCOMPATIBLE_TARGET: "触发值与目标版本的必要属性不一致。请核对目标版本及触发条件。",
    INVALID_RULE_SET: "请检查规则版本的重叠日期、例外关系和循环依赖。",
    NEW_RULE_VERSION_REQUIRED: "已发布的规则不能改变含义。请修改版本号。",
    RUN_IN_PROGRESS: "正在选配。请等待完成或取消运行。",
    INVALID_RUN: "无法核实原运行的完成记录。请核对项目备份和历史订单。",
    RUN_INPUTS_CHANGED: "原运行的资料或固定清单不一致。请核对项目备份。",
    INVALID_BASELINE: "请选择首次运行 R0，不能使用手工修订。",
    WRONG_LIBRARY: "请选择使用同一功能库的历史订单。",
    INVALID_REQUEST: "请检查必填项、文本长度或输入类型。",
    NEWER_SCHEMA: "请使用支持此项目的新版本。旧程序不能降级项目。",
    RECOVER_WITH_PRIOR_VERSION: "请在旧版本中恢复未完成的操作，关闭旧程序后再升级。",
    INVALID_BACKUP: "备份不完整或核验失败。当前项目保持不变。",
    UPGRADE_REQUIRED: "此项目需要升级。请按恢复指南先备份再还原。",
    DEADLINE: "请求超时。重新连接后先核对提交状态。",
    NETWORK_MISMATCH: "地址和所选网络范围不一致。",
    HTTPS_REQUIRED: "此连接需要 HTTPS。",
    INVALID_ENDPOINT: "请检查服务地址和接口路径。",
    INVALID_CREDENTIAL_REF: "请填写 1 至 32 位的凭据别名，使用英文字母开头。",
    INVALID_MODEL: "请检查模型名称。",
  };
  function explain(code) {
    code = String(code);
    const safe = /^[A-Z0-9_]{1,64}$/.test(code) ? code : "CLIENT_ERROR";
    if (safe.startsWith("WORD_") && safe.includes("_B")) {
      const blocks = safe.match(/B[0-9]+/g);
      let reason = "请检查 Word 的标题归属、有效内容和适用条件。";
      if (safe.includes("VERSION_CONFLICT")) reason = "已发布的版本内容发生变化，请更换业务版本。";
      if (safe.includes("TEXT_LIMIT")) reason = "请缩短过长的章节文字或修订内容。";
      return reason + (blocks ? " 原文块 " + blocks.join("、") : "") + " (" + safe + ")";
    }
    const location = safe.match(/_([A-Z]?\d+)$/);
    const role = roles[safe.split("_", 1)[0].toLowerCase()];
    if (role) {
      const where = location ? "的 " + location[1] + " 位置" : "的工作表和版式";
      if (safe.includes("_TEXT_LIMIT_")) {
        return role + where + "的文字超出审核表单元格上限。请核对原件。 (" + safe + ")";
      }
      return "请检查" + role + where + "。 (" + safe + ")";
    }
    return (
      (faults[safe] ||
        (location && faults[safe.slice(0, location.index)] &&
          faults[safe.slice(0, location.index)] + " 位置 " + location[1]) ||
        (location
          ? "请检查输入表中的 " + location[1] + " 位置。"
          : "操作未完成。请检查输入、版本和文件权限。")) +
      " (" +
      safe +
      ")"
    );
  }
  function save(key, data) {
    try {
      if (data == null) sessionStorage.removeItem(key);
      else sessionStorage.setItem(key, JSON.stringify(data));
    } catch {
      /* Host storage is optional. */
    }
  }
  function restore(key) {
    try {
      return JSON.parse(sessionStorage.getItem(key));
    } catch {
      return null;
    }
  }
  let serial = Promise.resolve();
  function invoke(command, args = {}) {
    const work = serial.then(() => window.__TAURI__.core.invoke(command, args));
    serial = work.catch(() => {});
    return work;
  }
  const send = (op, args = {}) => invoke("exchange", { body: { op, ...args } });
  const pick = (purpose) => invoke("pick", { purpose });
  async function read(...queries) {
    const list = queries.map((q) => (typeof q === "string" ? { resource: q } : q));
    try {
      return (await send("read", { queries: list })).pages;
    } catch (e) {
      if (e !== "RESPONSE_LIMIT") throw e;
      if (list.length > 1) {
        const pages = [];
        for (const q of list) pages.push((await read(q))[0]);
        return pages;
      }
      const q = list[0],
        n = q.limit || 25;
      if (n === 1) throw e;
      return read({ ...q, limit: Math.floor(n / 2) });
    }
  }
  async function rows(resource, extra = {}) {
    const result = [];
    let cursor = 0;
    do {
      const [page] = await read({ resource, limit: 100, ...extra, cursor });
      result.push(...page.rows);
      cursor = page.next_cursor;
    } while (cursor != null);
    return result;
  }
  async function page(resource, extra = {}, key = resource, limit = 20, redraw = render) {
    const stack = state.pages[key] || [0];
    const cursor = stack.at(-1);
    const [data] = await read({ resource, ...extra, cursor, limit });
    if (cursor && !data.rows.length) {
      delete state.pages[key];
      return page(resource, extra, key, limit, redraw);
    }
    function move(target) {
      state.pages[key] = target;
      return redraw();
    }
    const nav =
      data.total > data.rows.length
        ? h(
            "div",
            "pager",
            btn("上一页", () => move(stack.slice(0, -1)), key + "-previous", "compact", !cursor),
            h("span", "muted", cursor + 1 + "–" + (cursor + data.rows.length) + " / " + data.total),
            btn(
              "下一页",
              () => move([...stack, data.next_cursor]),
              key + "-next",
              "compact",
              data.next_cursor == null
            )
          )
        : null;
    return { ...data, nav };
  }
  const key = () =>
    Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join(
      ""
    );
  function expected() {
    const p = state.project;
    return { project: p.project, generation: p.generation, revision: p.revision };
  }
  async function refresh() {
    const [p] = await rows("state");
    state.project = p;
    state.running =
      !!(p.run && !p.revision) &&
      ["running", "queued"].includes((await send("run.status", { run: p.run })).status);
    save("project", p.project);
    return p;
  }
  function reset() {
    state.picks = {};
    state.view = null;
    state.pages = {};
    state.comparison = null;
    state.releaseBaseline = null;
    state.title = null;
    state.edit = null;
    state.running = false;
  }
  async function mutate(op, args = {}) {
    const publishing = op === "experience.publish";
    const installing = ["project.create", "project.restore", "project.upgrade"].includes(op);
    const body = { ...(installing ? {} : expected()), ...args, key: key() };
    save("pending", { op, key: body.key, project: body.project });
    let committed = false;
    try {
      const reply = await send(op, body);
      committed = true;
      if (installing || publishing) reset();
      // Show the receipt before another read can fail. Keep its key until the screen is current.
      if (publishing) UI.publicationNotice(reply.regression);
      await refresh();
      if (publishing) await render();
      save("pending", null);
      return reply;
    } catch (e) {
      if (publishing && (committed || e === "STORAGE_ERROR")) throw "DISCONNECTED";
      if (!committed && !["TIMEOUT", "DEADLINE", "DISCONNECTED", "INVALID_RESPONSE", "STORAGE_ERROR"].includes(e)) {
        save("pending", null);
      }
      throw e;
    }
  }
  function connectionStatus(text, cls = "") {
    const status = $("status");
    status.textContent = text;
    status.setAttribute("aria-label", text);
    status.className = cls;
  }
  function disconnect() {
    state.ready = false;
    state.edit = null;
    clearTimeout(state.ticker);
    state.picks = {};
    $("dialog").close();
    for (const item of $("nav").querySelectorAll("button")) item.disabled = true;
    connectionStatus("工作进程未连接", "down");
    $("retry").disabled = false;
    $("content").replaceChildren(
      heading("本地连接已中断"),
      panel("请重新连接", note("已保存的项目不会丢失。重新连接后将核对上次提交，文件需重新选择。"))
    );
    $("retry").focus();
  }
  async function guard(task) {
    if (state.busy) return;
    state.busy = true;
    $("progress").hidden = false;
    $("content").setAttribute("aria-busy", "true");
    try {
      notice();
      await task();
    } catch (e) {
      if (e === "CANCELLED") return notice("已取消选择。");
      if (["TIMEOUT", "DEADLINE", "DISCONNECTED", "INVALID_RESPONSE"].includes(e)) return disconnect();
      if ($("dialog").open) $("dialog").close();
      if (["STALE_STATE", "STALE_PREVIEW"].includes(e)) {
        reset();
        try {
          await refresh();
          await render();
        } catch {
          disconnect();
        }
      }
      notice(explain(e), true);
    } finally {
      state.busy = false;
      $("progress").hidden = true;
      $("content").removeAttribute("aria-busy");
    }
  }
  async function go(screen) {
    if (state.project) await refresh();
    state.screen = screen;
    state.pages = {};
    state.view = null;
    await render(true);
  }
  async function render(first = false) {
    if (!state.ready) return;
    clearTimeout(state.ticker);
    if (!state.project) state.screen = "projects";
    const main = $("content"),
      pos = main.scrollTop;
    const focus = document.activeElement?.id;
    const expanded = Array.from(main.querySelectorAll("details"), (d) => d.open);
    const elements = await screens[state.screen]();
    save("screen", state.screen);
    const p = state.project;
    if (p)
      save("location", {
        project: p.project,
        revision: p.revision,
        generation: p.generation,
        screen: state.screen,
        view: state.view,
        pages: state.pages,
      });
    main.replaceChildren(...elements.filter(Boolean));
    if (state.running && ["projects", "library", "experience", "order"].includes(state.screen)) {
      for (const b of main.querySelectorAll(
        "button:not(#next):not([id^=open-]):not(#create):not(#restore):not(#close-project)"
      )) {
        if (!b.closest("table,.pager")) b.disabled = true;
      }
      main.prepend(h("p", "caution", "选配正在运行。请等待完成，或在整单选配页取消后再修改资料。"));
    }
    if (!first)
      main.querySelectorAll("details").forEach((d, i) => {
        d.open = !!expanded[i];
      });
    main.scrollTop = first ? 0 : pos;
    UI.nav();
    if (first) main.focus({ preventScroll: true });
    else if (focus && $(focus)) $(focus).focus({ preventScroll: true });
  }
  return {
    $,
    state,
    screens,
    names,
    roles,
    compactName,
    icon,
    h,
    btn,
    field,
    input,
    select,
    form,
    pill,
    line,
    actions,
    note,
    heading,
    panel,
    empty,
    short,
    hash,
    table,
    notice,
    modal,
    explain,
    rebindNotice: faults.SCHEDULE_REBIND_REQUIRED,
    connectionStatus,
    save,
    restore,
    invoke,
    send,
    pick,
    read,
    rows,
    page,
    expected,
    refresh,
    reset,
    mutate,
    disconnect,
    guard,
    go,
    render,
  };
})();
