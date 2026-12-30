"use strict";

(() => {
  const {
    state: s,
    screens,
    h,
    btn,
    pill,
    line,
    actions,
    note,
    heading,
    panel,
    hash,
    table,
    notice,
    modal,
    send,
    rows,
    page,
    refresh,
    mutate,
    guard,
    render,
    forward,
  } = UI;
  const stages = {
    queued: "等待选配",
    discovery: "检索全部版本",
    assessment: "核验候选条件",
    planning: "整单组合",
    validation: "独立校验",
    advice: "获取辅助比较",
    saving: "保存结果",
    complete: "已完成",
    interrupted: "已中断",
    cancelled: "已取消",
    failed: "运行失败",
  };
  const labels = {
    REQUIRED: "必需",
    NOT_REQUIRED: "无需",
    UNDETERMINED: "待确定",
    PROPOSED: "已选",
    EXCLUDED: "排除",
    NEEDS_EVIDENCE: "缺少证据",
    AMBIGUOUS_CHOICE: "多项可用",
    CONFLICT: "有冲突",
    NO_MATCH_FOUND: "无匹配项",
    LIBRARY_GAP_CONFIRMED: "功能库缺项",
    UNVERIFIED: "未核验",
    PASS: "通过",
    FAIL: "未通过",
    UNKNOWN: "未知",
    NOT_APPLICABLE: "不适用",
    SUPPORT: "支持",
    REJECT: "不支持",
    REVIEW: "待复核",
    CREDENTIAL_UNAVAILABLE: "凭据不可用",
    REDACTION_DENIED: "未启用脱敏发送",
    REDACTION_LIMIT: "超出脱敏范围",
    NETWORK_MISMATCH: "网络范围不符",
    UNAVAILABLE: "服务不可用",
    SETTINGS_CHANGED: "连接设置已变更",
    DISPATCH_UNCERTAIN: "发送结果不确定",
    TIMEOUT: "请求超时",
    INVALID_COVERAGE: "候选或证据不完整",
    REDIRECT: "拒绝重定向",
    PROVIDER_REFUSED: "服务拒绝",
    INVALID_RESPONSE: "响应无效",
    RESPONSE_LIMIT: "响应超限",
    UNSUPPORTED_PROPOSAL: "建议缺少核验支持",
    disabled: "禁用模型",
    external: "外部 API",
    intranet: "内网模型",
  };
  const caption = (value) => labels[value] || value;
  const metric = (v, label, detail) =>
    h("article", "metric", note(label), h("strong", "", v), h("small", "", detail));
  const badge = (value) =>
    pill(
      caption(value),
      ["PROPOSED", "PASS"].includes(value) ? "green" : ["FAIL", "CONFLICT"].includes(value) ? "red" : ""
    );
  function watch() {
    s.ticker = setTimeout(() => {
      if (s.screen !== "run" || !s.ready) return;
      if (s.busy) return watch();
      guard(async () => {
        await refresh();
        await render();
      });
    }, 900);
  }

  const sourceNames = { vehicle: "车型配置", pins: "引脚定义", switches: "开关布局", logic: "低压控制" };
  const scopeFields = {
    Location: "位置", qualification: "限定", controller: "控制器", pin: "端子", direction: "方向",
    multiplex: "复用", entry: "入口", channel: "通道", message_role: "报文角色", prior: "前态",
    event: "事件", guard: "守卫", window_ms: "时窗（毫秒）",
  };
  function reading(row) {
    if (row.value == null) return row.raw || "空白";
    if (typeof row.value === "boolean") return row.value ? "是" : "否";
    if (typeof row.value === "object") return JSON.stringify(row.value);
    return String(row.value) + (row.unit ? " " + row.unit : "");
  }
  async function scopes(owner, revision, more = false) {
    if (!more) delete s.pages.scopes;
    const data = await page("scopes", { revision, target: owner }, "scopes", 10, () =>
      scopes(owner, revision, true)
    );
    modal(
      owner + " · 设备证据",
      note("仅列出本单原件。点击单元格可查看依据或同一范围内的反证。"),
      table(
        ["设备与生效日", "来源与范围", "字段与取值", "原件位置"],
        data.rows.map((row, i) => {
          const context = Object.entries(row.context)
            .filter(([key, value]) => scopeFields[key] && value != null)
            .map(([key, value]) => scopeFields[key] + " " + value);
          const label = row.property === "function.required" ? "功能必需" : row.cells[0]?.label;
          return [
            h("div", "wrap", h("b", "", row.device || "待核设备"), note(row.as_of)),
            h("div", "wrap", sourceNames[row.role], note(context.join(" · "))),
            h("div", "wrap", label, h("pre", "source", reading(row))),
            actions(...row.cells.map((cell, j) =>
              btn(
                (cell.side === "support" ? "依据 " : "反证 ") + cell.cell,
                () => UI.evidence(cell.block, revision),
                "scope-source-" + i + "-" + j,
                "compact"
              )
            )),
          ];
        })
      ),
      data.nav,
      btn("返回候选比较", () => UI.candidates(owner, revision, true), "scopes-back")
    );
  }

  UI.candidates = async (owner, revision, more = false) => {
    if (!more) delete s.pages.alternatives;
    const data = await page("choices", { revision, target: owner }, "alternatives", 6, () =>
      UI.candidates(owner, revision, true)
    );
    const items = data.rows;
    const facts = await rows("targets", { revision, target: owner });
    const edges = (await rows("trace", { target: "dependencies", revision })).filter((e) =>
      [e.source_function_id, e.target_function_id].includes(owner)
    );
    const cards = items.map((item) =>
      h(
        "article",
        "candidate" + (item.selected ? " selected" : ""),
        line(
          h("b", "", item.choice),
          actions(
            item.selected && pill("已选", "green"),
            pill(
              item.eligible ? "候选可用" : item.eligible === false ? "暂不可用" : "待核验",
              item.eligible ? "green" : "amber"
            )
          )
        ),
        item.local_choice &&
          btn(
            "查看章节 " + item.local_choice,
            () => UI.chapter(item, revision),
            "original-" + item.row,
            "compact"
          ),
        note(item.description),
        h("pre", "source", item.condition),
        ...item.checks.map((check) =>
          line(actions(badge(check.outcome), hash(check.check_id)), note(check.comparator))
        )
      )
    );
    modal(
      UI.compactName(items[0]?.name || owner) + " · 候选比较",
      actions(
        items[0]?.scoped && btn("查看设备证据", () => scopes(owner, revision), "open-scopes", "compact"),
        ...facts.flatMap((f) =>
          f.blocks.map((b) =>
            btn(f.property + " · 查看来源", () => UI.evidence(b, revision), "", "compact")
          )
        )
      ),
      ...edges.map((e) =>
        note(e.source_function_id + " → " + e.target_function_id + " · " + e.rule_revision_id)
      ),
      h("div", "grid candidates", cards),
      data.nav
    );
  };

  UI.coverage = async (revision, history = null) => {
    const data = await page(
      "coverage",
      { revision },
      history ? "archive" : "coverage",
      18,
      history || render
    );
    return panel(
      "",
      line(h("h2", "", "系统覆盖"), pill(data.total + " 项功能")),
      table(
        ["系统", "功能名称", "需求", "配置版本", "状态", ""],
        data.rows.map((row) => [
          row.system,
          h("div", "", h("b", "", row.name), note(row.function)),
          caption(row.demand),
          row.choice || "—",
          badge(row.status),
          btn("比较", () => UI.candidates(row.function, revision), "compare-" + row.function, "plain"),
        ])
      ),
      data.nav
    );
  };

  async function trace(revision) {
    const [model] = await rows("trace", { revision, target: "model" });
    const [manifest] = await rows("trace", { revision, target: "manifest" });
    const dependency = await page("trace", { revision, target: "dependencies" }, "edges", 8);
    const rejected = await page("trace", { revision, target: "rejected" }, "rejected", 6);
    const rules = await page("trace", { revision, target: "rules" }, "rules", 8);
    return panel(
      "运行依据",
      actions(
        pill(caption(model.effective)),
        note("请求 " + model.dispatches + " 次"),
        model.fallback &&
          pill(caption(model.intended) + " 已回退 · " + caption(model.fallback), "amber"),
        model.elapsed_ms != null && note("通信耗时 " + model.elapsed_ms + " 毫秒"),
        model.uncertain && pill("发送结果不确定，不会自动重试", "amber")
      ),
      actions(
        note("功能库"),
        hash(manifest.library),
        note("经验"),
        hash(manifest.experience),
        note("搜索节点上限 " + manifest.budget.max_nodes)
      ),
      model.comparisons?.length > 0 &&
        h(
          "details",
          "",
          h("summary", "", "辅助比较 · " + model.comparisons.length),
          table(
            ["配置", "建议", "核验数"],
            model.comparisons.map((r) => [r.choice, caption(r.advice), r.checks.length])
          )
        ),
      h(
        "details",
        "",
        h("summary", "", "适用规则 · " + rules.total),
        ...rules.rows.map((r) => line(h("b", "", r.rule_revision_id), note(r.basis))),
        rules.nav
      ),
      h(
        "details",
        "",
        h("summary", "", "依赖关系 · " + dependency.total),
        ...dependency.rows.map((e) =>
          line(h("b", "", e.source_function_id + " → " + e.target_function_id), note(e.rule_revision_id))
        ),
        dependency.nav
      ),
      h(
        "details",
        "",
        h("summary", "", "排除的组合 · " + rejected.total),
        ...rejected.rows.map((r) => h("pre", "source", JSON.stringify(r, null, 2))),
        rejected.nav
      )
    );
  }

  screens.run = async () => {
    let p = s.project;
    if (!p.binding) return [heading("整单选配"), panel("请先绑定四份订单资料", forward("order"))];
    const job = p.run ? await send("run.status", { run: p.run }) : null;
    if (job?.status === "complete" && !p.revision) p = await refresh();
    const running = job && ["running", "queued"].includes(job.status);
    s.running = !!running;
    const stopped = job?.status === "interrupted";
    const start = btn(
      job ? "重新选配" : "开始选配",
      async () => {
        await mutate("run.start");
        s.pages = {};
        s.comparison = null;
        s.title = null;
        await render();
      },
      "start",
      job?.status === "complete" ? "" : "primary",
      false,
      "run"
    );
    const cancel = btn(
      "取消运行",
      async () => {
        await mutate("run.cancel", { run: p.run });
        await render();
        notice("已取消，本次未发布结果。");
      },
      "cancel-run",
      "danger"
    );
    const resume = btn(
      "继续运行",
      async () => {
        await mutate("run.resume", { run: p.run });
        await render();
      },
      "resume",
      "primary",
      false,
      "run"
    );
    const head = heading(
      "整单选配",
      p.binding.title + " · 输入代次 " + p.generation,
      running || stopped ? cancel : start,
      stopped && resume,
      !!p.revision && forward("review", "复核结果")
    );
    if (running) {
      const key = job.stage;
      const percent = Math.max(1, Object.keys(stages).indexOf(key) + 1);
      const progress = h("progress");
      progress.max = 8;
      progress.value = percent;
      watch();
      return [
        head,
        panel(
          "正在处理九个系统",
          line(h("b", "", stages[key] || "处理中"), hash(p.run)),
          progress,
          note("可以取消运行，或切换页面查看资料。结果将在独立校验后一起保存。")
        ),
      ];
    }
    if (!job || job.status !== "complete") {
      return [
        head,
        panel(
          job ? stages[job.status] : "已具备选配条件",
          stopped
            ? note("可以按原始输入重新计算。已发出的模型请求不会重复发送。")
            : job?.status === "failed"
              ? h("p", "caution", UI.explain(job.stage))
              : note("选配会检查每个功能的全部可用版本，并核验跨系统依赖和互斥关系。"),
          h(
            "div",
            "systems",
            s.systems.map((r) => h("span", "", r.name))
          ),
          actions(
            pill(caption(p.connection.mode)),
            note("功能库"),
            hash(p.library),
            note("经验"),
            hash(p.experience)
          )
        ),
      ];
    }
    const root = job.r0;
    const history = await page("runs", {}, "history", 8);
    return [
      head,
      h(
        "div",
        "metrics",
        metric("R0", "复核前版本", UI.short(root.revision)),
        metric(root.selected, "已选功能", "每个功能至多一个版本"),
        metric(root.issues, "核验提示", root.eligible ? "可进入确认" : "有未解决项")
      ),
      root.exhausted && h("p", "caution", "本次搜索达到上限，不能确认。"),
      p.revision !== root.revision && note("下方保留复核前结果。请在复核确认中查看最新工作版。"),
      await UI.coverage(root.revision),
      await trace(root.revision),
      panel(
        "运行历史",
        table(
          ["运行", "输入代次", "状态", "清单", ""],
          history.rows.map((r) => [
            hash(r.id),
            r.generation,
            stages[r.status] || r.status,
            hash(r.manifest),
            r.status === "complete"
              ? btn(
                  "查看 R0",
                  async () => {
                    const prior = await send("run.status", { run: r.id });
                    delete s.pages.archive;
                    const show = async () =>
                      modal("历史 R0 · " + UI.short(r.id), await UI.coverage(prior.r0.revision, show));
                    await show();
                  },
                  "",
                  "plain"
                )
              : "—",
          ])
        ),
        history.nav
      ),
    ];
  };
})();
