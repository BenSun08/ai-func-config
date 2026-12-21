// Transform labeled fields into typed API requests. Server rules are authoritative.
const order = document.body.dataset;
export const escapePart = encodeURIComponent;
export const root = "/orders/" + escapePart(order.order);
export const decision = "/decisions/" + escapePart(order.revision);
const base = {
  expected_decision_revision_id: order.revision || null,
  expected_generation: Number(order.generation),
};
const hashes = {
  expected_generation: base.expected_generation,
  payload_hash: order.payload,
  validation_hash: order.validation,
};

export class InvalidInput extends Error {}

const roles = ["logic", "trim", "switches", "pins", "parent-decision", "submission"];
const auxiliary = role => ["parent-decision", "submission"].includes(role);

export function identifyFiles(files) {
  const box = document.querySelector("#roles");
  box.replaceChildren();
  for (const file of files) {
    const row = document.createElement("div");
    const label = document.createElement("label");
    label.textContent = file.name + " · 角色";
    const select = document.createElement("select");
    select.required = true;
    select.name = "role";
    select.add(new Option("选择文件角色", ""));
    for (const role of roles) select.add(new Option(role, role));
    const suggested = file.name.replace(/\.xlsx$/i, "");
    select.value = roles.includes(suggested) ? suggested : "";
    label.append(select);
    const layoutLabel = document.createElement("label");
    layoutLabel.textContent = file.name + " · 表格模板";
    const layout = document.createElement("select");
    layout.name = "layout";
    layout.add(new Option("Mica v1 · 基础列", "v1"));
    layout.add(new Option("Mica v2 · 实例与工程字段", "v2"));
    layoutLabel.append(layout);
    const other = document.createElement("label");
    other.textContent = "外部记录版本";
    const version = document.createElement("input");
    version.name = "external";
    version.maxLength = 128;
    other.append(version);
    function update() {
      other.hidden = !auxiliary(select.value);
      version.required = !other.hidden;
      layoutLabel.hidden = !["logic", "switches", "pins"].includes(select.value);
      layout.value = "v1";
    }
    select.addEventListener("change", update);
    update();
    row.append(label, layoutLabel, other);
    box.append(row);
  }
}

function documents(fields) {
  const names = fields.getAll("role");
  if (new Set(names).size !== names.length) throw new InvalidInput("每种文件角色只能使用一次。");
  if (!names.length || names.length > 6) throw new InvalidInput("请上传 1 到 6 个工作簿。");
  const parts = new FormData();
  const revisions = Object.create(null);
  const layouts = Object.create(null);
  const business = fields.get("business").trim();
  fields.getAll("workbooks").forEach((file, i) => {
    const role = names[i];
    if (fields.getAll("layout")[i] === "v2") layouts[role] = "mica-" + role + "-v2";
    revisions[role] = auxiliary(role) ? fields.getAll("external")[i].trim() : business;
    parts.append(role, file);
  });
  parts.append("metadata", JSON.stringify({
    ...base, revisions, order_revision: business, replace_all: fields.get("replace") === "true",
    ...(Object.keys(layouts).length ? {layout_profiles: layouts} : {}),
    ...(fields.get("replacement") ? {replacement_knowledge_snapshot_id: fields.get("replacement")} : {}),
    reason: fields.get("reason") || "登记原始工作簿",
  }));
  return parts;
}

export function factHelp(field) {
  const {type, unit, domain, operator} = field.selectedOptions[0].dataset;
  const hint = document.querySelector("#type-note");
  if (!type) {
    hint.textContent = "请选择字段以查看类型与允许值。";
    return;
  }
  const format = {
    BOOLEAN: "仅填 true 或 false", INTEGER: "整数", DECIMAL: "十进制数",
    STRING_ID: "原样填写文本", ENUM: "填写枚举值",
  };
  const kind = operator === "ONE_OF" ? "单个枚举值或多个允许值的 JSON 数组"
    : operator === "RANGE_WITHIN" ? "填写下限和上限组成的 JSON 数组"
    : format[type] || "填写 JSON 数组";
  hint.textContent = [kind, unit && "单位 " + unit, domain]
    .filter(Boolean).join(" · ");
}

// JSON.parse is used for shape checks only. Preserve numeric tokens, including
// 2.0 and integers above 2^53, across the browser's IEEE-754 representation.
class FactLiteral {
  constructor(text) {
    this.text = text;
  }
}

export function jsonBody(payload) {
  if (!(payload?.value instanceof FactLiteral)) return JSON.stringify(payload);
  const {value, ...fields} = payload;
  // The only inserted text is one complete parsed JSON value.
  return JSON.stringify(fields).slice(0, -1) + ',"value":' + value.text + "}";
}

function typedFact(input, meta) {
  const text = input.trim();
  if (!text) throw new InvalidInput("请填写实测值，空白不代表否或零。");
  const many = meta.type === "ENUM" && meta.operator === "ONE_OF";
  if (meta.type === "STRING_ID" || (meta.type === "ENUM" && !(many && text.startsWith("[")))) return input;
  const fail = () => { throw new InvalidInput("更正值与字段类型不一致，请按提示填写。"); };
  let value;
  try { value = JSON.parse(text); } catch { return fail(); }
  if (meta.type === "BOOLEAN") return typeof value === "boolean" ? value : fail();
  if (["INTEGER", "DECIMAL"].includes(meta.type)) {
    const range = meta.operator === "RANGE_WITHIN";
    if (range) {
      if (!Array.isArray(value) || value.length !== 2 || !value.every(Number.isFinite)) return fail();
    } else if (!Number.isFinite(value)) return fail();
    if (meta.type === "INTEGER" && /[.eE]/.test(text)) return fail();
    // A count such as physical positions is a bare integer in the native profile.
    const count = meta.unit === "1" && meta.type === "INTEGER" && !range;
    return new FactLiteral(meta.unit && !count
      ? '{"value":' + text + ',"unit":' + JSON.stringify(meta.unit) + "}" : text);
  }
  if (!Array.isArray(value)) return fail();
  if (many && (!value.length || !value.every(item => typeof item === "string"))) return fail();
  return new FactLiteral(text);
}

export function clarify(form, fields) {
  const kind = form.dataset.operation;
  const input = {...base, kind, reason: fields.get("reason")};
  if (kind === "gap") return {...input, function_id: order.function, expected_search_hash: form.dataset.search};
  input.basis = fields.get("basis");
  if (kind === "demand") return {...input, function_id: order.function, required: fields.get("required") === "yes"};
  if (kind === "fact") {
    const field = form.elements.namedItem("fact").selectedOptions[0];
    return {...input, fact_id: field.value, value: typedFact(fields.get("value"), field.dataset)};
  }
  const check = form.elements.namedItem("check").selectedOptions[0];
  return {
    ...input, check_id: check.value, config_revision_id: check.dataset.config,
    expected_check_hash: check.dataset.hash, tested_scope: fields.get("scope"),
    conclusion: fields.get("conclusion"),
  };
}

export function submission(form, command) {
  const op = form.dataset.operation;
  const fields = new FormData(form);
  const reason = fields.get("reason");
  if (reason !== null && !reason.trim()) throw new InvalidInput("请说明理由，不能只填空格。");
  switch (op) {
    case "login": return ["/session", {token: fields.get("token")}];
    case "logout": return ["/session", undefined, "DELETE"];
    case "create": return ["/orders", {
      schema_version: "1.0", order_id: fields.get("order").trim(),
      knowledge_snapshot_id: fields.get("snapshot") || null,
      context: {
        label: fields.get("label").trim() || null,
        signal_ids: fields.get("signals").split(",").map(s => s.trim()).filter(Boolean),
      },
    }];
    case "knowledge": return ["/knowledge/imports", fields];
    case "release": return ["/knowledge/releases", {
      import_id: form.dataset.import, knowledge_snapshot_id: form.dataset.snapshot, reason,
    }];
    case "upload": return [root + "/documents", documents(fields)];
    case "rebind": return [root + "/context", {...base, knowledge_snapshot_id: fields.get("snapshot"), reason}];
    case "resume": return [root + "/clarifications/resume", base, "POST", form.dataset.resumeKey];
    case "start": return [root + "/runs", {...base, knowledge_snapshot_id: form.dataset.snapshot}];
    case "cancel": return ["/runs/" + escapePart(form.dataset.run) + "/cancel", {}];
    case "export": return [decision + "/exports", {
      ...hashes, validation_hash: form.dataset.validation, scope: form.dataset.scope, kind: form.dataset.kind,
    }];
    case "approve": return [decision + "/approvals", {...hashes, reason}];
    case "choose": {
      const id = command === "clear" ? null : fields.get("config");
      if (command !== "clear" && (!id || id === form.dataset.selected)) {
        throw new InvalidInput("请改选另一项，或使用清空选择。");
      }
      return [root + "/functions/" + escapePart(order.functionSegment) + "/selection",
        {...base, config_revision_id: id, reason}, "PUT"];
    }
    case "manual": case "fact": case "gap": case "demand":
      return [root + "/clarifications", clarify(form, fields)];
    default: throw new InvalidInput("无法识别此操作，请刷新后重试。");
  }
}
