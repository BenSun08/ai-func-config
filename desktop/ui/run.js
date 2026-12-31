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
  UI.passedLabel = (current, action) => {
    if (!current) return "当时通过核验";
    return s.project.confirmed ? "已确认" : action;
  };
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
    if (row.state === "UNRESOLVED") return "待核实 · " + row.raw;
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
      ...Object.entries(items[0]?.hints || {}).map(([rule, text]) =>
        note("复核建议 · " + rule + " · " + text)
      ),
      items[0]?.hint_count > 3 && note("其余建议请查看经验核对。"),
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

  function ruleState(rule) {
    if (!rule.in_scope) return "范围或日期不符";
    if (rule.excepted_by.length) return "被例外阻止 · " + rule.excepted_by.join("、");
    if (rule.pending_exceptions.length) return "例外缺证 · " + rule.pending_exceptions.join("、");
    if (rule.match === "EXCEPTED") return "被字段例外阻止";
    if (rule.already_required) return "订单已明确要求该功能。规则条件仍待核，保留 " +
      rule.retained + " 组选择，整单不可确认。" + (rule.deferred ? rule.deferred + " 仍待核，未选版本。" : "");
    if (rule.retained) return "目标待核。按本单现有证据，无论是否要求该功能，均保留 " + rule.retained + " 组选择，整单不可确认。";
    if (rule.condition === "UNKNOWN") return "缺少证据";
    if (rule.condition === "FALSE") return "条件不成立";
    if (rule.hint) return "已加入复核建议";
    if (rule.device_count) return "已推导 · " + rule.device_count + " 台设备";
    if (rule.applied) return "已触发";
    if (rule.parent && !rule.condition) return "当前选择未满足前提";
    return "未应用";
  }
  const decisionLabel = (r) => [caption(r.demand), caption(r.resolution), r.choice || "未选"].join(" · ");
  const comparisonReasons = {
    LIMIT: "搜索或验证达到上限。",
    UNWITNESSED: "两次运行有差异，未找到该规则影响选择的证据。",
    REFERENCED: "其他规则引用了这条规则，无法单独移除。",
    INCOMPLETE: "两边的候选或证据不完整。",
    AMBIGUOUS: "存在无法区分的最优方案。",
    REVIEWED: "只对首次运行 R0 核对影响。",
    LEGACY: "旧版原件使用较早的读入规则，需重新绑定并运行。",
    NO_HISTORY: "本项目暂无使用同一功能库的首次运行 R0。",
  };
  UI.compareRelease = async (draft, revision) => {
    const [r] = await rows("release_checks", { target: draft, revision });
    if (r.reason === "NO_HISTORY") return;
    const warning = r.lost || r.lost_eligibility;
    modal(
      "历史回归 · " + UI.short(r.revision),
      actions(r.previous && note("原经验"), r.previous && hash(r.previous), note("测试草稿"), hash(r.draft)),
      note("业务日期 " + r.as_of + " · 范围和日期适用 " + r.in_scope_count + " / " + r.rule_count + " 条"),
      UI.coverageWarning(r) && h("p", "caution",
        "本次 R0 " + UI.coverageWarning(r) + "请选择其他历史订单复核。",
        r.inactive_changes?.length > 0 && note("未覆盖的增改规则（最多 20 条） · " + r.inactive_changes.join("、"))
      ),
      note("使用原运行的四表、功能库与预算，替换整份经验。只比较结果，不判定对错，也不保存新选型。"),
      note("只核对本单的业务日和范围。缩短有效期、调整范围或移除规则时，请另选受影响的历史订单复核。"),
      r.reason && h("p", "caution",
        "未能核实变化。" + (r.side === "DRAFT" ? "草稿" : "原运行") + " · " + comparisonReasons[r.reason]
      ),
      r.changes && line(
        pill("原版本 " + r.selected + " 项 · " + (r.eligible ? "校验通过" : "待复核")),
        pill("草稿 " + r.draft_selected + " 项 · " + (r.draft_eligible ? "校验通过" : "待复核")),
        note(r.changed + " 组决定变化")
      ),
      r.changes && h("p", warning ? "caution" : "muted",
        "不再选用 " + r.lost + " 组，新增 " + r.gained + " 组。" +
        UI.eligibilityWarning(r) +
        (warning ? "发布前请核对规则范围、缺证策略和其他受影响的功能。" : "")
      ),
      r.missing_count > 0 && note("缺少必要证据的规则 " + r.missing.join("、") +
        (r.missing_count > 20 ? "（共 " + r.missing_count + " 条）" : "")),
      r.diagnostics_only > 0 && note(r.diagnostics_only + " 组仅诊断原因不同。"),
      r.changed > 0 && table(
        ["功能", "原决定", "草稿对照"],
        r.changes.map((d) => [d.function, decisionLabel(d.original), decisionLabel(d.draft)])
      ),
      r.changed > 20 && note("列出前 20 组，不再选用的功能优先。")
    );
  };
  async function compareRule(revision, rule) {
    const [result] = await rows("rule_checks", { revision, target: rule.rule });
    const status = { CHANGED: "已改变决定", UNCHANGED: "决定未变", UNVERIFIED: "影响未证实" };
    modal(
      rule.rule + " · " + status[result.impact] + " · " + UI.short(result.revision),
      result.changes && note("同一份原件、功能库与搜索预算，仅在本次离线对照中移除这条规则。原决定和发布记录保留。"),
      result.reason && note(
        (result.side === "ORIGINAL" ? "原决定 · " : result.side === "WITHOUT" ? "移除后 · " : "") +
        comparisonReasons[result.reason]
      ),
      result.consumers && note("引用规则 " + result.consumers.join("、")),
      result.changes &&
        line(
          pill("原版本" + (result.eligible ? "校验通过" : "待复核")),
          pill("移除后" + (result.without_eligible ? "校验通过" : "待复核")),
          note(result.changed + " 组决定变化")
        ),
      result.impact === "UNCHANGED" && result.eligible !== result.without_eligible &&
        h("p", "caution", result.without_eligible
          ? "需求和选型未变。移除规则后，对照结果通过校验。"
          : "需求和选型未变。移除规则后，对照结果未通过校验。"),
      result.diagnostics_only > 0 && note(result.diagnostics_only + " 组仅诊断原因不同。"),
      result.rejected && note("在被拒分支触发。" + (result.rejected.length ? "分支问题 " + result.rejected.join("、") : "")),
      result.changed > 0 &&
        table(
          ["功能", "原决定", "移除后"],
          result.changes.map((d) => [
            h("div", "wrap", d.function, note(d.target ? "规则目标" : "其他变化")),
            decisionLabel(d.with),
            decisionLabel(d.without),
          ])
        ),
      result.changed > 20 && note("列出前 20 组，规则目标优先。"),
      btn("返回经验核对", () => ruleChecks(revision, true), "impact-back")
    );
  }
  UI.ruleButton = (revision, id = "rule-checks") =>
    btn("核对经验规则", () => ruleChecks(revision), id, "compact");

  function ruleSource(cell, revision) {
    const label = cell.sheet + " " + cell.cell + (cell.field ? " · " + cell.field + " = " +
      (cell.state === "NOT_APPLICABLE" ? "不适用" : reading(cell)) +
      (cell.reviewed ? "（人工补证）" : "") : "");
    return btn(
      cell.matched_exception ? [label, pill("命中例外", "amber")] : label,
      () => UI.evidence(cell.block, revision), "", "compact"
    );
  }

  async function ruleChecks(revision, more = false) {
    if (!more) delete s.pages.rules;
    const data = await page("rule_checks", { revision }, "rules", 6, () => ruleChecks(revision, true));
    modal(
      "经验核对 · " + data.total + " 条 · " + UI.short(revision),
      note("检索记录来自候选组。触发状态按所选版本复算。仅首次运行 R0 能核对移除单条规则后的影响。"),
      table(
        ["经验与依据", "检索与范围", "触发条件与本单证据", "最终选择中的作用"],
        data.rows.map((r, i) => [
          h("div", "wrap", h("b", "", r.rule), note(r.basis), note(r.author + " · " + r.source)),
          h("div", "wrap", r.retrieved.length ? "已检索" : "未检索",
            note(r.retrieved.join("、")), note(r.as_of + (r.in_scope ? " · 适用" : " · 不适用"))),
          h("div", "wrap", r.trigger, r.parent && note((r.effect === "互斥" ? "互斥版本 " : "前提版本 ") + r.parent),
            r.unless && r.unless !== "无" && note("字段例外 " + r.unless),
            r.parents?.length > 0 && note("依据推导 " + r.parents.join("、")),
            ...(r.derived || []).map((d) => actions(note("设备 " + d.device + " · " + d.assertions + " 项断言"), hash(d.fact))),
            r.device_count > 8 && note("显示前 8 台设备"),
            h("div", "rule-sources", ...r.sources.map((cell) => ruleSource(cell, revision))),
            r.source_count > 8 && note("共 " + r.source_count + " 个位置，显示前 8 个"),
            r.owner && btn("全部设备证据", () => scopes(r.owner, revision), "", "compact")),
          h("div", "wrap", r.effect + " " + (r.version || r.target), note(ruleState(r)),
            btn("核对影响", () => compareRule(revision, r), "impact-" + i, "compact")),
        ])
      ),
      data.nav,
      data.rows.length > 0 && actions(note("经验版本测试回执"), hash(data.rows[0].receipt))
    );
  }

  async function trace(revision) {
    const [model] = await rows("trace", { revision, target: "model" });
    const [manifest] = await rows("trace", { revision, target: "manifest" });
    const dependency = await page("trace", { revision, target: "dependencies" }, "edges", 8);
    const rejected = await page("trace", { revision, target: "rejected" }, "rejected", 6);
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
      actions(UI.ruleButton(revision)),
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
      running || stopped ? cancel : !p.rebind_required && start,
      stopped && !p.rebind_required && resume,
      p.rebind_required
        ? forward("order", "重新绑定")
        : !!p.revision && forward("review", "复核结果")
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
    const legacy = p.rebind_required && h("p", "caution", UI.rebindNotice);
    if (!job || job.status !== "complete") {
      if (legacy) return [head, legacy];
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
    const current = !legacy && p.revision === root.revision;
    const history = await page("runs", {}, "history", 8);
    return [
      head,
      legacy,
      h(
        "div",
        "metrics",
        metric("R0", "复核前版本", UI.short(root.revision)),
        metric(root.selected, "已选功能", "每个功能至多一个版本"),
        metric(
          root.issues,
          "核验提示",
          root.eligible ? UI.passedLabel(current, "可进入确认") : "有未解决项"
        )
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
                      modal(
                        "历史 R0 · " + UI.short(r.id),
                        UI.ruleButton(prior.r0.revision, "history-rules"),
                        await UI.coverage(prior.r0.revision, show)
                      );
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
