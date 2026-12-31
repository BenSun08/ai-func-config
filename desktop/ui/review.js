"use strict";

(() => {
  const {
    $,
    state: s,
    screens,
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
    hash,
    table,
    notice,
    modal,
    send,
    rows,
    page,
    expected,
    mutate,
    render,
    forward,
  } = UI;
  const issueNames = {
    SOURCE_CONFLICT: "来源相互冲突",
    DEPENDENCY_CONFLICT: "依赖发生冲突",
    INCOMPLETE_SELECTION: "整单选配不完整",
    MISSING_REQUIRED_SELECTION: "必需功能仍未选定",
    UNCOVERED_REQUIREMENT: "需求尚未覆盖",
    UNKNOWN_REQUIRED_FIELD: "必要证据缺失",
    UNVERIFIED_CONDITION: "必要条件未核验",
    PARSE_INCOMPLETE: "资料未完整解析",
    BUDGET_EXHAUSTED: "达到搜索上限",
    EXCLUSION_CONFLICT: "选项互斥",
  };
  function details(item, revision) {
    modal(
      issueNames[item.code] || item.code,
      note(item.message),
      line(hash(item.issue_id), pill(item.severity)),
      h("p", "wrap", "处理对象  " + item.resolution_target),
      item.affected.length > 0 && h("h3", "", "相关候选"),
      actions(item.affected.map((key) => btn(key, () => UI.candidates(key, revision), "", "compact"))),
      ...item.paths.map((edge) =>
        note(edge.source_function_id + " → " + edge.target_function_id + " · " + edge.rule_revision_id)
      ),
      item.blocks.length > 0 && h("h3", "", "原始证据"),
      actions(
        item.blocks.map((b, i) => btn("定位 " + (i + 1), () => UI.evidence(b, revision), "", "compact"))
      )
    );
  }

  function confirmation(head) {
    modal(
      "确认整单结果",
      note("确认前将重放原始输入、经验规则、工作版改动和独立校验。"),
      line(h("b", "", s.project.actor), hash(head.revision), pill(head.selected + " 项已选", "green")),
      btn(
        "确认并保存",
        async () => {
          await mutate("review.confirm", { payload: head.payload, report: head.report });
          $("dialog").close();
          await render();
          notice("已生成独立确认回执，可以导出交付文件。");
        },
        "confirm-save",
        "primary",
        false,
        "check"
      )
    );
  }
  function preview(proposal, change) {
    const impact = proposal.impact;
    const changed = impact.affected_function_ids.map((fn) => [
      fn,
      impact.before[fn] || "未选",
      impact.after[fn] || "未选",
    ]);
    const rules = [
      ...impact.added_rules.map((k) => "新增 " + k),
      ...impact.removed_rules.map((k) => "移除 " + k),
    ];
    modal(
      "复核影响预览",
      line(
        pill(
          impact.approval_eligible ? "通过整单核验" : "仍有阻断项",
          impact.approval_eligible ? "green" : "amber"
        ),
        note("受影响的功能 " + changed.length + " 项")
      ),
      table(["功能", "更改前", "更改后"], changed),
      note(
        "变化的核验项 " +
          impact.changed_check_ids.length +
          " · 需求 " +
          impact.changed_requirements.length
      ),
      rules.length > 0 && h("p", "wrap", rules.join(" · ")),
      h("p", "wrap", "依据  " + change.reason),
      s.project.confirmed && h("p", "caution", "应用后需重新确认。原确认回执将保留。"),
      actions(
        btn(
          "返回编辑",
          () => {
            $("dialog").close();
          },
          "preview-back"
        ),
        btn(
          "应用修改",
          async () => {
            await mutate("review.commit", {
              change,
              preview: proposal.preview,
              revision: proposal.parent,
            });
            s.edit = null;
            s.view = null;
            s.pages = {};
            s.title = null;
            s.comparison = null;
            $("dialog").close();
            await render();
            notice("已保存新的工作版。原始 R0 保持不变。");
          },
          "apply-review",
          "primary",
          false,
          "check"
        )
      )
    );
  }

  async function correction(head) {
    const facts = await rows("targets", { revision: head.revision });
    const coverage = await rows("coverage", { revision: head.revision });
    const byFunction = new Map(coverage.map((row) => [row.function, []]));
    for (const block of await rows("trace", { target: "alternatives", revision: head.revision })) {
      byFunction.get(block.function).push(...block.replaceable);
    }
    const action = select("correction-kind", [
      ["clarify", "澄清事实"],
      ["replace", "指定可用版本"],
      ["clear", "清除选择"],
    ]);
    const target = select("correction-target", []);
    const reason = input("correction-reason", "", "填写修改依据", 2048);
    reason.required = true;
    const area = h("div", "stack");
    let getValue = () => null;
    function changeTarget() {
      area.replaceChildren();
      const unavailable = !target.value;
      submit.querySelector("button[type=submit]").disabled = unavailable;
      if (unavailable) {
        area.append(
          note(
            action.value === "replace"
              ? "没有其他已通过必要条件核验的版本。请先核对证据。"
              : "没有可操作的目标。请检查原始资料和已选方案。"
          )
        );
        return;
      }
      if (action.value === "clarify") {
        const fact = facts.find((f) => f.fact_id === target.value);
        const source = actions(
          ...fact.blocks.map((b, i) =>
            btn("查看来源 " + (i + 1), () => UI.evidence(b, head.revision), "", "plain")
          )
        );
        const type = select(
          "correction-type",
          [
            ["string", "文本"],
            ["number", "整数"],
            ["boolean", "布尔值"],
          ],
          ["boolean", "number"].includes(typeof fact.value) ? typeof fact.value : "string"
        );
        const value = input("correction-value", "", "填写澄清后的值", 2048);
        value.required = true;
        const boolean = select("correction-boolean", [
          ["true", "是 · true"],
          ["false", "否 · false"],
        ]);
        const values = h("div", "grow");
        const update = () => {
          values.replaceChildren(field("新值", type.value === "boolean" ? boolean : value));
          value.type = type.value === "number" ? "number" : "text";
        };
        type.addEventListener("change", update);
        update();
        getValue = () =>
          type.value === "number"
            ? value.valueAsNumber
            : type.value === "boolean"
              ? boolean.value === "true"
              : value.value.trim();
        area.append(
          line(note("原值 · " + String(fact.value ?? fact.value_state)), source),
          h("div", "typed", field("类型", type), values)
        );
      } else if (action.value === "replace") {
        const row = coverage.find((r) => r.function === target.value);
        const dropdown = select(
          "correction-value",
          byFunction.get(row.function).map((k) => [k, k])
        );
        getValue = () => dropdown.value;
        submit.querySelector("button[type=submit]").disabled = !dropdown.value;
        area.append(
          field("配置版本", dropdown, "仅能提交已通过必要条件核验的版本。"),
          btn("比较候选", () => UI.candidates(row.function, head.revision), "", "plain")
        );
      } else {
        getValue = () => null;
        area.append(note("清除必需功能后，整单可能暂时不能确认。"));
      }
    }
    function changeAction() {
      const options =
        action.value === "clarify"
          ? facts.map((r) => [
              r.fact_id,
              r.function + " · " + r.property + " · " + UI.short(r.subject_id),
            ])
          : coverage
              .filter((r) =>
                action.value === "clear" ? r.choice : byFunction.get(r.function).length > 0
              )
              .map((r) => [r.function, r.function]);
      const choices = select("tmp", options);
      target.replaceChildren(...choices.children);
      target.selectedIndex = options.length ? 0 : -1;
      changeTarget();
    }
    const submit = form(
      [field("修改类型", action), field("对象", target), area, field("修改依据", reason)],
      "预览影响",
      "preview",
      async () => {
        const change = {
          action: action.value,
          target: target.value,
          value: getValue(),
          reason: reason.value.trim(),
        };
        preview(await send("review.preview", { ...expected(), change }), change);
      }
    );
    action.addEventListener("change", changeAction);
    target.addEventListener("change", changeTarget);
    const saved = s.edit?.revision === head.revision ? s.edit : null;
    if (saved) action.value = saved.action;
    changeAction();
    if (saved && [...target.options].some((o) => o.value === saved.target)) {
      target.value = saved.target;
      changeTarget();
      reason.value = saved.reason;
      const type = area.querySelector("#correction-type");
      if (type) {
        type.value = saved.type;
        type.dispatchEvent(new Event("change"));
      }
      const value = area.querySelector("#correction-value,#correction-boolean");
      if (value) value.value = saved.value;
    }
    function remember() {
      // Unsubmitted text stays in this window, never in session storage or the journal.
      s.edit = {
        revision: head.revision,
        action: action.value,
        target: target.value,
        reason: reason.value,
        type: area.querySelector("#correction-type")?.value,
        value: area.querySelector("#correction-value,#correction-boolean")?.value,
      };
    }
    submit.addEventListener("input", remember);
    submit.addEventListener("change", remember);
    return panel("修改工作版", submit);
  }

  screens.review = async () => {
    const p = s.project;
    if (!p.revision) return [heading("复核确认"), panel("需要先完成整单选配", forward("run"))];
    const run = await send("run.status", { run: p.run });
    const receipts = (await rows("confirmations")).filter((r) => r.run === p.run);
    const confirmed = receipts[0];
    const view = s.view === "confirmed" && !confirmed ? "current" : s.view || "current";
    const revision =
      view === "root"
        ? run.r0.revision
        : view === "confirmed" && confirmed
          ? confirmed.revision
          : p.revision;
    const [head] = await rows("revisions", { revision });
    const issues = await page("issues", { revision }, "issues", 6);
    const working = view === "current" && !p.rebind_required;
    const tabs = actions(
      ...[
        ["root", "R0 · 初始版"],
        ["current", "当前工作版"],
        ["confirmed", "Rn · 最近确认"],
      ].map(([key, label]) =>
        btn(
          label,
          async () => {
            s.view = key;
            s.pages = {};
            await render();
          },
          "view-" + key,
          view === key ? "active compact" : "compact",
          key === "confirmed" && !confirmed
        )
      )
    );
    const queue = panel(
      "",
      line(h("h2", "", "复核队列"), pill(issues.total + " 项", issues.total ? "amber" : "green")),
      ...(issues.rows.length
        ? issues.rows.map((i, n) =>
            h(
              "article",
              "issue",
              line(
                actions(
                  pill(["冲突", "缺证", "遗漏", "提示"][i.rank], i.rank === 0 ? "red" : "amber"),
                  h("b", "", issueNames[i.code] || i.code)
                ),
                btn("查看依据", () => details(i, revision), "issue-" + n, "plain")
              ),
              note(
                (i.affected.join("、") || i.resolution_target) +
                  " · " +
                  i.alternatives.length +
                  " 个相关候选"
              )
            )
          )
        : [
            h(
              "div",
              "clear",
              UI.icon("check"),
              h(
                "div",
                "",
                h("b", "", working ? "当前版本没有未决项" : "该版本当时没有未决项"),
                working && !p.confirmed && head.eligible && note("确认时将再次核验整单。")
              )
            ),
          ]),
      issues.nav
    );
    const [last] = await rows("trace", { target: "review", revision });
    const info = panel(
      "",
      line(h("h2", "", "版本记录"), hash(head.revision)),
      actions(
        pill(head.selected + " 项已选"),
        pill(
          head.eligible ? UI.passedLabel(working, "可确认") : "未通过核验",
          head.eligible ? "green" : "red"
        )
      ),
      UI.ruleButton(revision),
      last ? note(last.actor + " · " + last.change.reason) : note("初次选配结果已冻结。"),
      p.confirmed && revision === p.revision && actions(note("确认回执"), hash(p.confirmed)),
      p.rebind_required
        ? h("p", "caution", UI.rebindNotice)
        : !working && note("历史视图只读。切回工作版可继续复核。")
    );
    return [
      heading(
        "复核确认",
        p.binding.title,
        p.rebind_required && forward("order", "重新绑定"),
        working &&
          (p.confirmed
            ? forward("delivery", "导出交付")
            : btn("确认整单", () => confirmation(head), "confirm", "primary", !head.eligible, "check"))
      ),
      tabs,
      h(
        "div",
        "grid review-grid",
        h("div", "stack", queue, info),
        working
          ? await correction(head)
          : panel(
              "只读版本",
              note("此视图不会改变当前工作版。"),
              actions(note("决策"), hash(head.payload), note("核验"), hash(head.report))
            )
      ),
      await UI.coverage(revision),
    ];
  };
})();
