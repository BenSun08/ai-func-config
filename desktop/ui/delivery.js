"use strict";

(() => {
  const {
    state: s,
    screens,
    h,
    btn,
    field,
    input,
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
    send,
    pick,
    page,
    mutate,
    render,
    forward,
  } = UI;

  async function compare(blank) {
    const args = { project: s.project.project, revision: s.project.revision };
    if (!blank) args.reference = (await pick("reference")).handle;
    args.destination = (await pick("destination")).handle;
    const result = await send(blank ? "compare.template" : "compare", args);
    s.comparison = result;
    await render();
    notice("已单独导出  " + result.folder + " / " + result.name);
  }

  function comparison() {
    const result = s.comparison;
    return panel(
      "独立人工对照",
      note("可选。对照表不会参与选配或交付。先导出空表，将填好的副本用于比较。"),
      note("每个功能至多标记一个“是”，其他版本均填“否”。任一版本留空，整组不计入严格对照。"),
      actions(
        btn("导出空表", () => compare(true), "reference-blank", "", false, "delivery"),
        btn("选择对照表并比较", () => compare(false), "reference-compare")
      ),
      result && note(result.folder + " / " + result.name),
      result?.counts &&
        table(
          ["版本", "一致", "漏选", "多选", "错版", "隔离"],
          Object.entries(result.counts).map(([label, v]) => [
            label,
            v.match + v.negative,
            v.missed,
            v.extra,
            v.wrong,
            v.quarantined,
          ])
        )
    );
  }

  screens.delivery = async () => {
    const p = s.project;
    const legacy = p.rebind_required && panel(
      "旧版原件",
      note(UI.rebindNotice),
      p.confirmed && note("如有待恢复的导出，请先完成恢复。"),
      forward("order", "重新绑定")
    );
    if (legacy && !p.confirmed) return [heading("交付与对照"), legacy];
    if (!p.confirmed)
      return [
        heading("交付与对照"),
        panel(
          "当前版本尚未确认",
          note("完成整单校验并确认后，即可生成交付文件。"),
          forward(p.revision ? "review" : "run")
        ),
      ];
    const history = await page("exports", { revision: p.revision }, "exports", 8);
    const pending = await page("exports", { revision: p.revision, target: "pending" }, "pending", 6);
    // The restored history cursor can point at any page. Start from the
    // most recent export of this revision, independent of browsing.
    if (s.title == null) {
      const [latest] = await UI.read({ resource: "exports", revision: p.revision, limit: 1 });
      s.title = latest.rows[0]?.title ?? p.binding.title;
    }
    const title = input("delivery-title", s.title, "填写交付标题", 2048);
    title.required = true;
    title.addEventListener("input", () => {
      s.title = title.value;
    });
    const template = s.picks.template;
    async function doExport(original = null) {
      const { handle } = await pick("destination");
      try {
        const result = original
          ? await mutate("export.recover", { original, destination: handle })
          : await mutate("export.pair", {
              destination: handle,
              title: title.value,
              template: template?.handle ?? null,
            });
        s.title = result.title;
        s.pages = {};
        await render();
        notice("已生成并核验两份工作簿  " + result.folder);
      } catch (e) {
        if (!["DISCONNECTED", "TIMEOUT", "DEADLINE", "INVALID_RESPONSE"].includes(e)) await render();
        throw e;
      }
    }
    const files = panel(
      "导出工作簿",
      form(
        [
          field("交付标题 · D1", title, "标题将按原文写入，并随本次导出保存。"),
          line(
            h("div", "grow", h("b", "", "交付布局"), note(template?.name || "使用已绑定的功能库行序")),
            btn(
              template ? "恢复默认" : "选择空白模板",
              async () => {
                s.picks.template = template ? null : await pick("template");
                await render();
              },
              "template",
              "compact"
            )
          ),
          h(
            "div",
            "output-list",
            line(UI.icon("delivery"), h("b", "", "审核明细.xlsx"), note("全部候选、证据与核验记录")),
            line(UI.icon("delivery"), h("b", "", "交付配置.xlsx"), note("原行序与选用标记"))
          ),
        ],
        "选择目录并导出",
        "export",
        () => doExport()
      )
    );
    return [
      heading("交付与对照", p.binding.title, pill("已确认", "green"), hash(p.confirmed)),
      pending.total > 0 &&
        panel(
          "待恢复的导出",
          note("请重新选择当时的目标文件夹，核对原始文件，不会覆盖任何已有文件。"),
          ...pending.rows.map((r) =>
            line(
              note(r.title),
              btn(
                "恢复导出",
                () => doExport(r.key),
                "recover-" + r.key,
                "compact",
                r.receipt !== p.confirmed
              )
            )
          ),
          pending.nav
        ),
      h("div", "grid split", legacy || files, comparison()),
      history.total > 0 &&
        panel(
          "此版本的交付记录",
          table(
            ["标题", "输出目录", "布局", "清单"],
            history.rows.map((r) => [
              r.title,
              r.folder,
              r.blank ? "空白模板" : "功能库",
              hash(r.manifest),
            ])
          ),
          history.nav
        ),
    ];
  };
})();
