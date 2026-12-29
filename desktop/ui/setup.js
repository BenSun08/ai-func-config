"use strict";

(() => {
  const {
    $,
    state: s,
    screens,
    names,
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
    hash,
    table,
    notice,
    modal,
    send,
    pick,
    rows,
    page,
    reset,
    mutate,
    go,
    render,
    save,
  } = UI;
  const roles = { vehicle: "车型配置", pins: "引脚定义", switches: "开关布局", logic: "逻辑表" };
  UI.next = (p) =>
    !p.library
      ? "library"
      : !p.experience
        ? "experience"
        : !p.binding
          ? "order"
          : !p.revision
            ? "run"
            : !p.confirmed
              ? "review"
              : "delivery";
  const forward = (to, label = "") =>
    btn(label || names[to], () => go(to), "next", "primary", false, "right");
  UI.forward = forward;

  async function open(project) {
    const updated = await send("project.open", { project });
    reset();
    s.project = updated;
    save("project", project);
    await go(UI.next(updated));
  }
  async function upgrade(project) {
    const { handle } = await pick("backup");
    const result = await mutate("project.upgrade", { project, destination: handle });
    await go(UI.next(s.project));
    notice("已核验备份 " + result.backup.folder + " 并升级独立副本。原项目保留在原位置。");
  }
  screens.projects = async () => {
    const p = s.project,
      projects = await page("projects", {}, "projects", 8);
    const name = input("project-name", "", "如：春季展车配置"),
      actor = input("actor", "", "姓名或工号");
    name.required = actor.required = true;
    const restore = btn(
      "还原备份",
      async () => {
        const { handle } = await pick("restore");
        await mutate("project.restore", { handle });
        await go(UI.next(s.project));
        notice("备份已核验，已作为独立项目还原。");
      },
      "restore",
      "",
      false,
      "restore"
    );
    const create = panel(
      "新建项目",
      form(
        [field("项目名称", name), field("工程师", actor, "用于标注发布、修改与确认记录。")],
        "创建项目",
        "create",
        async () => {
          await mutate("project.create", { name: name.value.trim(), actor: actor.value.trim() });
          await go("library");
          notice("项目已创建，接下来请导入功能库。");
        }
      )
    );
    const overview = h(
      "div",
      "welcome",
      h(
        "div",
        "",
        pill("离线工作区"),
        h("h1", "", p ? p.name : "整车功能配置"),
        h(
          "p",
          "",
          p ? "当前工程师  ·  " + p.actor : "汇集四份订单资料，完成九个系统的选配、复核与交付。"
        ),
        p &&
          actions(
            forward(UI.next(p), "继续工作"),
            btn(
              "备份项目",
              async () => {
                const { handle } = await pick("backup");
                const result = await mutate("project.backup", { handle });
                notice("已核验备份目录  " + result.folder);
              },
              "backup",
              "light",
              false,
              "delivery"
            )
          )
      ),
      h("div", "vehicle-art")
    );
    const projectList = panel(
      "本机项目",
      ...(projects.total
        ? projects.rows.map((row) =>
            line(
              h(
                "div",
                "grow",
                h("b", "", row.name || "无法读取的项目"),
                line(
                  hash(row.project),
                  row.project === p?.project && pill("当前", "green"),
                  row.upgrade && pill("旧版 · 升级将创建副本", "amber"),
                  row.error === "NEWER_SCHEMA" && pill("需要新版程序", "amber")
                )
              ),
              btn(
                row.upgrade ? "备份并升级" : "打开",
                () => (row.upgrade ? upgrade(row.project) : open(row.project)),
                (row.upgrade ? "upgrade-" : "open-") + row.project,
                "compact",
                !!row.error,
                "right"
              )
            )
          )
        : [empty("暂无项目。新建项目或从本机备份还原。")]),
      projects.nav,
      actions(
        restore,
        p &&
          btn(
            "关闭项目",
            async () => {
              await send("project.close");
              reset();
              s.project = null;
              save("project", null);
              await go("projects");
            },
            "close-project",
            "plain"
          )
      )
    );
    return [overview, h("div", "grid split", projectList, create)];
  };

  async function previous(kind) {
    const versions = (await rows("experience", { target: "releases" })).filter(
      (r) => r.kind === kind && (kind === "library" || r.library === s.project.library)
    );
    if (!versions.length) return null;
    const dropdown = select(
      "prior-release",
      versions.map((r) => [
        r.digest,
        new Date(r.published_at).toLocaleString("zh-CN", { hour12: false }) +
          " · " +
          UI.short(r.digest) +
          " · " +
          r.published_by,
      ]),
      s.project[kind]
    );
    return h(
      "details",
      "panel",
      h("summary", "", "已发布版本 · " + versions.length),
      note("切换后请重新绑定订单。已保存的历史版本保留。"),
      actions(
        dropdown,
        btn(
          "切换版本",
          async () => {
            await mutate(kind + ".select", { release: dropdown.value });
            reset();
            await render();
            notice("已切换发布版本。");
          },
          "select-release"
        )
      )
    );
  }

  screens.library = async () => {
    const p = s.project;
    const upload = btn(
      "导入功能库",
      async () => {
        const file = await pick("library");
        const info = await mutate("library.import", { handle: file.handle });
        s.pages = {};
        await render();
        notice(
          "已导入 " +
            info.version +
            " 草稿，共 " +
            info.rows +
            " 个版本，" +
            info.unknown +
            " 行含未知条件。"
        );
      },
      "library-import",
      p.library_draft ? "" : "primary",
      false,
      "upload"
    );
    const published = !!p.library && p.library === p.library_draft;
    const publish = btn(
      "发布功能库",
      async () => {
        await mutate("library.publish", { draft: p.library_draft });
        reset();
        await render();
        notice("功能库已发布，请核对当前经验规则。");
      },
      "library-publish",
      "primary",
      !p.library_draft || published,
      "check"
    );
    const list = await page("library");
    return [
      heading(
        "功能库",
        "导入 Excel 后，先核对每个版本的适用条件，再发布。",
        upload,
        published ? forward("experience", "维护经验") : publish
      ),
      panel(
        "",
        line(
          actions(
            h("h2", "", "功能配置"),
            pill(list.total + " 个版本"),
            published ? pill("已发布", "green") : pill("草稿", "amber")
          ),
          actions(note("当前发布"), hash(p.library))
        ),
        p.library_draft &&
          !published &&
          p.library &&
          h("p", "caution", "发布新库会解除经验和订单绑定，历史记录保留。"),
        list.total
          ? table(
              ["系统", "功能", "配置版本", "说明", "适用条件"],
              list.rows.map((r) => [
                r.system,
                h("div", "", h("b", "", r.name), note(r.function)),
                r.choice,
                r.description,
                h(
                  "div",
                  "wrap",
                  r.condition,
                  r.unknown.length > 0 && pill("未知 · " + r.unknown.join("、"), "amber")
                ),
              ])
            )
          : empty("请导入包含全部九个系统的功能配置表。"),
        list.nav
      ),
      await previous("library"),
    ];
  };

  const columns = [
    "编号",
    "版本",
    "范围",
    "触发证据",
    "作用",
    "目标功能",
    "目标版本",
    "前提版本",
    "例外",
    "证据缺失",
    "依据",
    "作者",
    "生效日期",
    "截止日期",
  ];
  function editor(all, index) {
    const p = s.project;
    const defaults = { 证据缺失: "阻断", 作者: p.actor, 版本: "1", 作用: "要求" };
    const row = index == null ? defaults : all[index];
    const controls = {};
    const fields = columns.map((name, i) => {
      const options =
        name === "作用" ? ["要求", "禁止", "依赖", "互斥"] : name === "证据缺失" ? ["阻断"] : null;
      const control = options
        ? select(
            "rule-" + i,
            options.map((n) => [n, n]),
            row[name]
          )
        : input("rule-" + i, row[name] || "", name === "触发证据" ? "F-CALL.call = blink" : "", 2048);
      control.required = ![6, 7, 8, 13].includes(i);
      if (i === 12 || i === 13) control.type = "date";
      controls[name] = control;
      return field(name + (control.required ? " *" : ""), control);
    });
    const saveRule = async () => {
      const edited = Object.fromEntries(columns.map((k) => [k, controls[k].value.trim() || null]));
      const changed = [...all];
      changed[index ?? changed.length] = edited;
      await mutate("experience.edit", { draft: p.experience_draft, rows: changed });
      $("dialog").close();
      await render();
      notice("草稿已保存，请重新运行测试。");
    };
    modal(
      index == null ? "新增经验规则" : "编辑经验规则",
      note("依赖、互斥需要前提版本。修改已发布的含义时请使用新版本号。"),
      form([h("div", "grid fields", fields)], "保存草稿", "rule-save", saveRule)
    );
  }
  function revise(rule, clone) {
    const id = input("clone-id", "", "新编号", 64),
      version = input("clone-version", "1", "版本", 64);
    const through = input("retire-through");
    through.type = "date";
    id.required = version.required = through.required = true;
    const fields = clone
      ? [field("新编号", id), field("新版本", version)]
      : [field("最后生效日期", through)];
    modal(
      clone ? "复制规则" : "停用规则",
      note(rule),
      form(fields, "保存草稿", "revise-save", async () => {
        const data = clone ? { new_id: id.value, version: version.value } : { through: through.value };
        await mutate(clone ? "experience.clone" : "experience.retire", {
          draft: s.project.experience_draft,
          rule,
          ...data,
        });
        $("dialog").close();
        await render();
        notice("新草稿需重新测试后发布。");
      })
    );
  }
  screens.experience = async () => {
    const p = s.project;
    if (!p.library) return [heading("经验规则"), panel("需要先发布功能库", forward("library"))];
    const draft = p.experience_draft;
    const [receipt] = await rows("experience", { target: "receipt" });
    const published = !!draft && draft === p.experience;
    const data = await page("experience", {}, "experience", 10);
    async function edit(row) {
      const all = await rows("experience");
      const index = row
        ? all.findIndex((r) => r["编号"] === row["编号"] && r["版本"] === row["版本"])
        : null;
      editor(all, index);
    }
    const batch = btn(
      "导入经验",
      async () => {
        const file = await pick("experience");
        await mutate("experience.import", { handle: file.handle });
        s.pages = {};
        await render();
        notice("已导入草稿，发布前请先运行测试。");
      },
      "experience-import",
      draft ? "" : "primary",
      false,
      "upload"
    );
    return [
      heading(
        "经验规则",
        "每次发布都会固定规则与功能库版本。请先测试草稿。",
        batch,
        btn("新增规则", () => edit(null), "rule-add", "", false, "plus")
      ),
      panel(
        "",
        line(
          actions(h("h2", "", "当前草稿"), hash(draft), published && pill("已发布", "green")),
          actions(
            btn(
              "导出草稿",
              async () => {
                const file = await pick("destination");
                const out = await mutate("experience.export", { draft, destination: file.handle });
                notice("已导出  " + out.name);
              },
              "experience-export",
              "",
              !draft
            ),
            btn(
              "运行测试",
              async () => {
                const result = await mutate("experience.test", { draft });
                await render();
                notice(
                  result.passed ? "测试已通过，可以发布。" : "测试未通过，请核对冲突。",
                  !result.passed
                );
              },
              "experience-test",
              "",
              !draft
            ),
            published
              ? forward("order", "绑定资料")
              : btn(
                  "发布经验",
                  async () => {
                    await mutate("experience.publish", { draft });
                    reset();
                    await render();
                    notice("已发布经验版本，请绑定四份订单资料。");
                  },
                  "experience-publish",
                  "primary",
                  !receipt?.passed,
                  "check"
                )
          )
        ),
        receipt &&
          actions(
            pill(receipt.passed ? "测试通过" : "测试失败", receipt.passed ? "green" : "red"),
            note(receipt.tests + " 条测试 · " + receipt.interactions + " 次组合检查"),
            receipt.failures.length > 0 && note(receipt.failures.slice(0, 6).join(" · ")),
            btn(
              "查看测试",
              async () => {
                const cases = await rows("experience", { target: "cases" });
                modal(
                  "测试记录",
                  table(
                    ["规则", "类型", "结果"],
                    cases.map((r) => [
                      r.rule,
                      { positive: "正例", counterexample: "反例", missing: "缺证", regression: "回归" }[
                        r.case
                      ],
                      r.passed ? "通过" : "失败",
                    ])
                  )
                );
              },
              "cases",
              "plain"
            )
          ),
        !!p.experience &&
          !published &&
          h("p", "caution", "当前运行使用已发布的经验。切换版本后请重新绑定订单。"),
        data.total
          ? table(
              ["规则", "触发证据", "作用与对象", "有效期", "操作"],
              data.rows.map((r) => {
                const key = r["编号"] + "." + r["版本"];
                return [
                  h("b", "", key),
                  r["触发证据"],
                  r["作用"] + " · " + (r["目标版本"] || r["目标功能"]),
                  r["生效日期"] + " 至 " + (r["截止日期"] || "长期"),
                  actions(
                    btn("编辑", () => edit(r), "", "plain"),
                    btn("复制", () => revise(key, true), "", "plain"),
                    btn("停用", () => revise(key, false), "", "plain")
                  ),
                ];
              })
            )
          : empty("导入规则工作簿，或在这里新增一条规则。"),
        data.nav
      ),
      await previous("experience"),
    ];
  };

  const scope = (block) =>
    ({
      CURRENT_ORDER: "当前订单",
      HISTORICAL_REFERENCE: "历史参考",
      PLANNED_USE: "计划用途",
    })[block.formatting?.statement_scope] || "范围待核对";
  const status = (block) =>
    ({
      CURRENT: "有效",
      DELETED: "已删除",
      SUPERSEDED: "已被替代",
      UNRESOLVED: "待核对",
    })[block.effective_status] || "待核对";
  UI.evidence = async (block, revision = null) => {
    const [value] = await rows("evidence", { target: block, revision });
    if (!value) return notice("未找到这一版的证据块。", true);
    const loc = value.locator,
      span = loc.text_span;
    modal(
      "订单证据",
      line(
        h("b", "", loc.sheet + " · " + loc.cells.join("、")),
        pill(scope(value)),
        pill(status(value))
      ),
      note("文本位置 " + (span ? span.start + "–" + span.end : "—") + " · " + value.document_id),
      h("pre", "source", value.raw_text ?? "空白"),
      note(block)
    );
  };
  screens.order = async () => {
    const p = s.project;
    if (!p.library || !p.experience)
      return [
        heading("订单资料"),
        panel("绑定前先发布功能库和经验", forward(!p.library ? "library" : "experience")),
      ];
    const binding = p.binding;
    const documents = binding ? await rows("inputs") : [];
    const ready = Object.keys(roles).every((k) => s.picks[k]);
    const files = Object.entries(roles).map(([role, title], n) => {
      const current = documents.find((item) => item.role === role);
      return h(
        "article",
        "file",
        line(
          h("span", "file-index", "0" + (n + 1)),
          s.picks[role] ? pill("已选择", "green") : current ? pill("已绑定", "green") : pill("待选择")
        ),
        h("h3", "", title),
        note(
          s.picks[role]?.name ||
            (current
              ? current.business_revision + " · " + UI.short(current.byte_hash)
              : "选择 .xlsx 工作簿")
        ),
        btn(
          s.picks[role] ? "重新选择" : "选择文件",
          async () => {
            s.picks[role] = await pick(role);
            await render();
          },
          "pick-" + role,
          "",
          false,
          "upload"
        )
      );
    });
    const bind = btn(
      "绑定四份资料",
      async () => {
        await mutate(
          "order.bind",
          Object.fromEntries(Object.keys(roles).map((k) => [k, s.picks[k].handle]))
        );
        reset();
        await render();
        notice("已固定四份资料及当前发布版本。");
      },
      "bind",
      "primary",
      !ready
    );
    const result = [
      heading(
        "订单资料",
        "四份工作簿应属于同一订单、修订和生效日期。",
        bind,
        binding && forward("run", "整单选配")
      ),
      panel(
        "",
        line(
          h("h2", "", "输入文件"),
          actions(note("功能库"), hash(p.library), note("经验"), hash(p.experience))
        ),
        h("div", "file-grid", files),
        binding && note("重新绑定将开启新一代输入，当前选配和确认会转入历史。")
      ),
    ];
    if (binding) {
      const data = await page("evidence", {}, "blocks", 12);
      const problems = await page("inputs", { target: "issues" }, "input-issues", 6);
      const [requirements] = await UI.read({ resource: "requirements", limit: 1 });
      result.push(
        panel(
          "",
          line(h("h2", "", binding.title), pill("输入代次 " + p.generation, "green")),
          note(
            requirements.total +
              " 条需求 · " +
              data.total +
              " 个证据块 · " +
              problems.total +
              " 项来源提示"
          ),
          ...problems.rows.map((i) =>
            h("p", "caution", i.code + " · " + i.resolution_target + " · " + i.message)
          ),
          problems.nav,
          table(
            ["工作表", "单元格", "原文", "范围", "状态", ""],
            data.rows.map((b) => [
              b.locator.sheet,
              b.locator.cells.join("、"),
              h("div", "clamp", b.raw_text || "空白"),
              scope(b),
              status(b),
              btn("定位", () => UI.evidence(b.block_id), "", "plain"),
            ])
          ),
          data.nav
        )
      );
    }
    return result;
  };

  screens.settings = async () => {
    const cfg = s.project.connection;
    const mode = select(
      "mode-select",
      [
        ["disabled", "禁用模型"],
        ["intranet", "内网服务"],
        ["external", "外部 API"],
      ],
      cfg.mode
    );
    const url = input("endpoint", cfg.endpoint || "", "https://…/v1", 2048);
    const model = input("model", cfg.model || "", "模型名称");
    const ref = input("credential-ref", cfg.credential_ref || "", "如 projectA", 32);
    const allow = input("allow-redacted");
    allow.type = "checkbox";
    allow.checked = !!cfg.allow_redacted;
    const extra = h(
      "div",
      "stack",
      field("服务地址", url, "仅使用固定的 Chat Completions 地址，外部服务要求 HTTPS。"),
      h("div", "grid fields", field("模型", model), field("系统凭据别名", ref, "请勿填写 API 密钥。")),
      h("label", "check", allow, "允许发送匿名编号与核验结论")
    );
    function update() {
      extra.hidden = mode.value === "disabled";
      model.required = url.required = !extra.hidden;
      ref.required = mode.value === "external";
    }
    mode.addEventListener("change", update);
    update();
    const saveSettings = async () => {
      const fields =
        mode.value === "disabled"
          ? {}
          : {
              endpoint: url.value.trim(),
              model: model.value.trim(),
              credential_ref: ref.value.trim() || null,
              allow_redacted: allow.checked,
            };
      const result = await mutate("connection.set", { mode: mode.value, ...fields });
      await render();
      notice("连接设置已保存。新运行使用此设置，已冻结的结果保持不变。");
      if (result.credential_name)
        modal(
          "添加 Windows 凭据",
          note("在控制面板的凭据管理器中选择 Windows 凭据，添加普通凭据。"),
          field(
            "网络地址",
            Object.assign(input("credential-name", result.credential_name), { readOnly: true })
          ),
          note("用户名填写任意本机标记，密码填写服务密钥。密钥仅保存在系统凭据库。")
        );
    };
    return [
      heading("连接设置", "每次选配只使用一个连接。网络异常时回退到本地核验。"),
      h(
        "div",
        "grid split",
        panel(
          "模型连接",
          form([field("连接方式", mode), extra], "保存设置", "connection-save", saveSettings)
        ),
        panel(
          "数据边界",
          h("h3", "", "留在本机"),
          note("原始订单、人工对照、路径、业务编号、规则及未脱敏的文字。"),
          h("h3", "", "可选的辅助比较"),
          note("仅提交临时编号、候选可用性和条件核验状态。模型建议不替代整单校验。"),
          h("h3", "", "连接变更"),
          note("进行中的运行将停用已失效的建议。可能已计费的请求不会自动重试。")
        )
      ),
    ];
  };
})();
