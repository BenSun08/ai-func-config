"use strict";

(() => {
  const {
    $,
    state: s,
    screens,
    names,
    roles,
    compactName,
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
  UI.next = (p) =>
    !p.library
      ? "library"
      : !p.experience
        ? "experience"
        : !p.binding || (p.rebind_required && !p.confirmed)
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
        "导入 Word 章节库或 Excel 功能表，核对原文和适用条件后发布。",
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
                h(
                  "div",
                  r.local_function ? "chapter-owner" : "",
                  h("b", "", r.local_function ? r.local_function + " " + r.name : r.name),
                  note(r.function)
                ),
                r.local_choice
                  ? h(
                      "div",
                      "chapter-key",
                      h("b", "", r.local_choice + " " + r.choice_name),
                      note(r.choice),
                      btn("查看章节", () => UI.chapter(r), "chapter-" + r.row, "compact")
                    )
                  : r.choice,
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
    "反例",
  ];
  function editor(all, index) {
    const p = s.project;
    const defaults = { 证据缺失: "阻断", 作者: p.actor, 版本: "1", 作用: "要求" };
    const row = index == null ? defaults : all[index];
    const controls = {};
    const fields = columns.map((name, i) => {
      const options =
        name === "作用" ? ["要求", "禁止", "依赖", "互斥", "推导", "提示"] : name === "证据缺失" ? ["阻断", "待核"] : null;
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
    const policy = () => {
      controls["证据缺失"].value = ["推导", "提示"].includes(controls["作用"].value) ? "待核" : "阻断";
    };
    controls["作用"].addEventListener("change", policy);
    controls["证据缺失"].disabled = true;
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
      note("库内规则的触发条件和反例需使用同一字段的两个取值，如 F-CALL.call = blink 和 F-CALL.call = text。"),
      h("details", "",
        h("summary", "", "同设备条件、推导和提示的填写示例"),
        note("同一设备上各条件同时成立。如 F-PANEL:pins.direction=输入 & switches.enabled=TRUE，反例 pins.direction=输出。"),
        note("例外填写 pins.multiplex=维护 或 无。数量写 1件，时窗写 0ms。推导的目标功能必须与条件主体相同。"),
        note("引用推导用 F-PANEL:derived.ENTRY.1=TRUE，反例仍填原始字段。提示只增加复核建议，问题写在依据中。")
      ),
      form([h("div", "grid fields", fields)], "保存草稿", "rule-save", saveRule)
    );
  }
  function testKind(name) {
    const [kind, field] = name.split("/");
    const label = {
      positive: "正例", counterexample: "工程反例", missing: "缺证", regression: "有效期回归",
      second_device: "第二台设备命中", split_device: "不同设备各满足部分条件",
      exception: "例外", unknown_exception: "例外缺证",
    }[kind] || kind;
    return field ? label + " · " + field : label;
  }
  function showCase(r) {
    const outcome = (value) => ({ TRUE: "成立", FALSE: "不成立", UNKNOWN: "缺证", EXCEPTED: "被例外阻止" }[value] || "不适用");
    if (!r.inputs) return note("旧版自动测试");
    return h("div", "wrap",
      ...r.inputs.map((input, i) =>
        note((r.inputs.length > 1 ? "设备 " + (i + 1) + " · " : "") +
          Object.entries(input).map(([key, value]) => key + " = " + (value ?? "缺证")).join(" · "))
      ),
      note("预期 " + outcome(r.expected) + "，实测 " + outcome(r.observed)),
      r.applied != null && note(r.applied ? "已触发" : r.excepted_by.length
        ? "被例外阻止 · " + r.excepted_by.join("、") : "未触发")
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
  UI.coverageWarning = (r) => {
    const all = r.in_scope_count === 0 ? "未覆盖草稿的生效期或适用范围。" : "";
    const edited = r.inactive_change_count ? "未覆盖 " + r.inactive_change_count + " 条新增或修改的规则。" : "";
    return all + edited;
  };
  UI.eligibilityWarning = (r) =>
    r.lost_eligibility ? "原版本当时通过核验，草稿未通过核验。" : "";
  UI.publicationNotice = (r, prefix = "") => {
    if (!r) return notice(prefix + "这次发布没有历史回归记录，请核对原订单。", true);
    const outcome = r.reason === "NO_HISTORY" ? "暂无同库历史订单。"
      : r.reason ? "历史订单对照未核实。"
      : "历史回归 " + UI.short(r.revision) + " · " + r.changed + " 组决定变化。";
    const warning = UI.coverageWarning(r) +
      (r.lost ? "不再选用 " + r.lost + " 组。" : "") +
      UI.eligibilityWarning(r);
    const unverified = r.reason && r.reason !== "NO_HISTORY";
    notice(prefix + "已发布经验版本。" + outcome + warning + "请绑定四份订单资料。", !!(warning || unverified));
  };

  screens.experience = async () => {
    const p = s.project;
    if (!p.library) return [heading("经验规则"), panel("需要先发布功能库", forward("library"))];
    const draft = p.experience_draft;
    const [receipt] = await rows("experience", { target: "receipt" });
    const published = !!draft && draft === p.experience;
    const history = !published && receipt?.passed
      ? await rows("revisions", { target: "baselines" })
      : [];
    const baseline = history.length && select("check-revision",
      history.map((r) => [
        r.revision || "",
        "第 " + r.generation + " 代 · " + (r.revision
          ? UI.short(r.revision) + " · " + r.selected + " 项"
          : "完成记录不一致，请核对备份"),
      ])
    );
    async function withBaseline(control, action) {
      if (control && !control.value) throw "INVALID_RUN";
      if (control) control.disabled = true;
      try {
        await action(control ? control.value : null);
      } finally {
        if (control) control.disabled = false;
      }
    }
    const compare = (control) => withBaseline(control, (revision) => UI.compareRelease(draft, revision));
    if (baseline) {
      if (s.releaseBaseline && history.some((r) => r.revision === s.releaseBaseline)) {
        baseline.value = s.releaseBaseline;
      }
      baseline.addEventListener("change", () => { s.releaseBaseline = baseline.value; });
    }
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
                const selected = baseline && baseline.value;
                const result = await mutate("experience.test", { draft });
                await render();
                notice(
                  result.passed ? "规则测试已通过。" : "测试未通过，请核对冲突。",
                  !result.passed
                );
                if (result.passed && !published && $("check-revision")) {
                  const current = $("check-revision");
                  if (selected && selected !== current.value) {
                    notice("先前选择的历史 R0 已不可用，请重新选择。", true);
                    return;
                  }
                  await compare(current);
                }
              },
              "experience-test",
              "",
              !draft
            ),
            published
              ? forward("order", "绑定资料")
              : btn(
                  "发布经验",
                  () => withBaseline(baseline, (revision) =>
                    mutate("experience.publish", { draft, baseline: revision })
                  ),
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
                    ["规则", "类型", "输入与判断", "结果"],
                    cases.map((r) => [
                      r.rule,
                      r.case === "counterexample" && !r.inputs ? "自动反例" : testKind(r.case),
                      showCase(r),
                      r.passed ? "通过" : "失败",
                    ])
                  )
                );
              },
              "cases",
              "plain"
            )
          ),
        !published && receipt?.passed && (history.length
          ? actions(
              field("同一功能库的历史 R0", baseline),
              btn("历史回归", () => compare(baseline), "release-check"),
              note("选择一份原运行，核对整份草稿对选型和校验的影响。")
            )
          : note("本项目暂无使用同一功能库的首次运行 R0，未做历史订单对照。")),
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
  const coords = (items) => items.map((i) => i + 1).join(".");
  UI.chapter = async (row, revision = null, more = false) => {
    if (!more) delete s.pages.chapters;
    const data = await page("chapters", { target: row.choice, revision }, "chapters", 8, () =>
      UI.chapter(row, revision, true)
    );
    const blocks = data.rows.map((b) => {
      const loc = b.locator;
      const change = b.formatting.revision_kind;
      return h(
        "article",
        "chapter-block",
        line(
          actions(
            h("b", "", "B" + (loc.block_index + 1)),
            pill(status(b), b.effective_status === "CURRENT" ? "green" : "amber"),
            change && pill(change === "ins" ? "修订插入" : "修订删除"),
            loc.table_path.length > 0 && pill("表 " + coords(loc.table_path)),
            loc.cell && note("行列 " + coords(loc.cell))
          ),
          hash(b.block_id)
        ),
        b.raw_text && h(b.effective_status === "DELETED" ? "del" : "span", "wrap", b.raw_text),
        h(
          "details",
          "",
          h("summary", "", "原件位置"),
          note(loc.heading_path.join(" / ")),
          note(loc.xml_path),
          note(b.block_id)
        )
      );
    });
    modal(
      row.system + " · " + compactName(row.local_choice + " " + row.choice_name),
      note(compactName(row.local_function + " " + row.name) + " · " + row.choice),
      note("按原文顺序显示功能说明与版本正文。已删除内容不参与选配。"),
      h("div", "chapter-list", blocks),
      data.nav,
      revision &&
        actions(btn("返回候选比较", () => UI.candidates(row.function, revision, true), "chapter-back"))
    );
  };
  UI.evidence = async (block, revision = null) => {
    const [value] = await rows("evidence", { target: block, revision });
    if (!value) return notice("未找到这一版的证据块。", true);
    const loc = value.locator,
      span = loc.text_span,
      f = value.formatting;
    modal(
      "订单证据",
      line(
        h("b", "", loc.sheet + " · " + loc.cells.join("、")),
        pill(scope(value)),
        pill(status(value))
      ),
      f.schedule &&
        note(f.scope_text + " " + (f.scope_range || f.scope_cell) + " / " + f.label +
          " " + f.header_cell + (f.unit ? " · 单位 " + f.unit : "")),
      f.merged_range && note("合并区域 " + f.merged_range + (f.inherited_from ? " · 继承自 " + f.inherited_from : "")),
      f.formula_cell && note("公式来源 " + f.formula_cell + " · 未执行"),
      ...(f.images || []).map((img) => actions(note("图片覆盖 " + (img.range || img.anchor)), hash(img.digest))),
      note("文本位置 " + (span ? span.start + "–" + span.end : "—") + " · " + value.document_id),
      h("pre", "source", value.raw_text ?? "空白"),
      note(block)
    );
  };
  function layoutView(layout) {
    const { sheet, header_row, rows, samples, columns, ignored } = layout;
    return h(
      "section",
      "calibration",
      line(
        h("b", "", sheet + " · " + rows + " 行"),
        actions(note("表头行 " + header_row), note("版式"), hash(layout.digest), note("原件"), hash(layout.source))
      ),
      note("忽略工作表 " + (ignored.join("、") || "无")),
      table(
        ["范围", "字段", "首行位置", "样例"],
        columns.map((col, i) => {
          const item = samples[i];
          return [
            h("div", "", col.scope_text, note(col.scope_range || col.scope_cell)),
            h(
              "div",
              "",
              col.label,
              note(col.header_cell + (col.unit ? " · " + col.unit : "")),
              col.header === layout.inherit && pill("合并继承")
            ),
            item.cell,
            h(
              "div",
              "wrap",
              (item.text || "空白") + (item.truncated ? "…" : ""),
              item.status === "UNRESOLVED" && pill("待核对", "amber")
            ),
          ];
        })
      )
    );
  }

  async function inspect(files, recalibrate = false) {
    let result;
    try {
      result = await send("order.preview", { ...UI.expected(), ...files, recalibrate });
    } catch (e) {
      const drift = String(e).match(/^(VEHICLE|PINS|SWITCHES|LOGIC)_LAYOUT_DRIFT$/);
      if (!drift) throw e;
      return modal(
        "原件版式已变化",
        note(roles[drift[1].toLowerCase()] + "与上次校准结果不一致。请核对文件，或重新检查四份资料的表头与范围。"),
        actions(
          btn("取消", () => $("dialog").close()),
          btn("重新校准", () => inspect(files, true), "recalibrate", "primary")
        )
      );
    }
    const sample = h("div", "calibration-body");
    const tabs = Object.entries(roles).map(([role, label]) =>
      btn(label, () => show(role), "layout-" + role, "compact")
    );
    function show(role) {
      for (const tab of tabs) tab.setAttribute("aria-pressed", String(tab.id === "layout-" + role));
      const body = layoutView(result.layouts.find((d) => d.role === role));
      if (result.title !== compactName(result.title)) {
        body.prepend(
          h("details", "", h("summary", "", "完整订单号与修订"), h("p", "wrap", result.title))
        );
      }
      sample.replaceChildren(body);
      sample.scrollTop = 0;
    }
    show("vehicle");
    modal(
      result.reused ? "复用已核对版式" : "核对原件版式",
      line(h("b", "", compactName(result.title)), pill(result.as_of), pill(result.requirements + " 条需求")),
      note("请逐表核对范围、字段和样例。历史及规划列只供查阅，确认后保存版式并绑定本单。"),
      result.issues > 0 &&
        h("p", "caution", result.issues + " 项待核对。绑定后可定位原文，阻断项解决前无法确认选配。"),
      h("div", "actions layout-tabs", tabs),
      sample,
      actions(
        btn("取消", () => $("dialog").close(), "calibration-cancel"),
        btn(
          "确认版式并绑定",
          async () => {
            $("dialog").close();
            notice("正在核对原件并绑定资料…");
            await mutate("order.bind", { ...files, calibration: result.calibration });
            reset();
            await render();
            notice("已绑定原件，版式与来源已固定。");
          },
          "calibration-confirm",
          "primary"
        )
      )
    );
  }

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
    const handles = () => Object.fromEntries(Object.keys(roles).map((k) => [k, s.picks[k].handle]));
    const bind = btn(
      "绑定标准表",
      async () => {
        await mutate("order.bind", handles());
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
        btn("核对原件版式", () => inspect(handles()), "calibrate", "", !ready),
        bind,
        binding && forward("run", p.rebind_required ? "查看旧版记录" : "整单选配")
      ),
      panel(
        "",
        line(
          h("h2", "", "输入文件"),
          actions(note("功能库"), hash(p.library), note("经验"), hash(p.experience))
        ),
        note("标准表可直接绑定。原始选装、端子、面板和低压控制表请先核对版式。"),
        p.rebind_required && h("p", "caution", UI.rebindNotice),
        p.rebind_required && p.confirmed && note("如有待恢复的导出，请先前往交付与对照完成恢复。"),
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
