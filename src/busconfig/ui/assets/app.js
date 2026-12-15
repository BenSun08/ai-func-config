import { InvalidInput, escapePart, submission, identifyFiles, factHelp, root } from "./inputs.js";

const $ = selector => document.querySelector(selector);
const page = document.body.dataset;
const message = $(".notice");
const alert = $(".feedback");
const csrf = $('meta[name="csrf"]')?.content;
const keys = new WeakMap();
let pending = false;
let confirmation;
let retry;
const retryButton = $("#retry-confirmed");

const explanations = {
  UNAUTHORIZED: csrf ? "登录已失效。请重新登录后读取最新版本。" : "令牌无效，请检查后重试。",
  INVALID_CSRF: "登录会话已变更。请重新读取此页面。",
  INVALID_DOCUMENT: "文件检查未通过。请检查文件类型、角色、版本、表头和清单。",
  INVALID_REQUEST: "提交内容无效，请核对编号、字段类型与必填项。",
  REQUEST_TOO_LARGE: "文件或请求过大，请检查文件大小。",
  INVALID_FACT: "字段值与本次审核条件不符，请核对数据类型、单位和范围。",
  INVALID_VERIFICATION: "该检查不允许由这条人工证据确认。",
  DEMAND_CONFLICT: "结论与已生效的资料冲突，请检查原始需求。",
  FORBIDDEN: "当前身份无权执行此操作。",
  INELIGIBLE_SELECTION: "配置尚未通过必要检查，请先补充证据。",
  SELECTION_CONFLICT: "变更不符合全单约束，请检查相关功能和规则。",
  REPLACEMENT_REQUIRED: "业务版本变更时，请一并更新全部资料。",
  UNCHANGED_INPUT: "资料和关联知识库未变化，已保留当前审核记录。",
  KNOWLEDGE_ALREADY_RELEASED: "相同内容已有发布记录，请返回知识库核对。",
  BUSY: "服务繁忙，请稍后重试。",
  STORAGE_UNAVAILABLE: "暂时无法读取本地存储，请恢复服务后重试。",
  QUEUE_FULL: "队列已满，请稍后重试。",
  ORDER_EXISTS: "订单编号已存在，请打开已有订单或使用新编号。",
};

class RequestError extends Error {
  constructor(code) {
    const stale = code.startsWith("STALE_") || code === "CURRENT_REVISION";
    const note = stale ? "版本已更新。未覆盖当前结果，请读取最新版本后再核对。" :
      explanations[code] || "请求未能完成，请检查输入和处理记录。";
    super(note + "（" + code + "）");
    this.code = code;
    this.stale = stale;
  }
}

function report(error) {
  message.hidden = true;
  const text = error instanceof RequestError || error instanceof InvalidInput
    ? error.message : "连接中断，暂时无法确认结果。请保持原输入重试或核对处理记录。";
  $(".feedback span").textContent = text;
  if ($("#latest")) $("#latest").hidden = !error.stale;
  $("#reauth").hidden = !csrf || !["UNAUTHORIZED", "INVALID_CSRF"].includes(error.code);
  alert.hidden = false;
  alert.focus();
}

function status(text) {
  message.textContent = text;
  message.hidden = !text;
}

function navigate(path, notice) {
  if (notice) {
    try {
      sessionStorage.setItem("completed", JSON.stringify({notice, path: new URL(path, location.origin).pathname}));
    } catch { /* Session storage is optional. */ }
  }
  location.assign(path);
}

try {
  const flash = JSON.parse(sessionStorage.getItem("completed"));
  sessionStorage.removeItem("completed");
  if (flash?.path === location.pathname) status(flash.notice);
} catch { /* Only successful response navigation uses this hint. */ }

function finish(action, result) {
  const current = location.pathname;
  const target = "/app/decisions/" + escapePart(result.decision_revision_id);
  const details = target + "/functions/" + escapePart(page.functionSegment);
  const sources = "/app/orders/" + escapePart(result.order_id) + "/sources";
  switch (action) {
    case "login": return navigate("/app");
    case "logout": return navigate("/");
    case "create": return navigate(sources, "订单已创建");
    case "upload": return navigate(sources, "已登记订单资料");
    case "rebind": return navigate(sources, "已更新关联版本");
    case "knowledge": return navigate("/app/knowledge/" + escapePart(result.import_id), "导入检查完成");
    case "release": return navigate(current, "知识库已发布");
    case "start": return navigate("/app/runs/" + escapePart(result.run_id));
    case "cancel": return navigate(current, "取消请求已处理");
    case "approve": return navigate(current, "审批已记录");
    case "export": return navigate("/app" + root + "/history", "导出已排队");
    case "choose": return navigate(details, "选择已保存");
    default: return navigate(details, "已记录证据并完成校验");
  }
}

async function submit(path, payload, method = "POST", key) {
  const headers = new Headers();
  if (csrf) headers.set("X-CSRF-Token", csrf);
  if (path !== "/session") headers.set("Idempotency-Key", key);
  const body = payload instanceof FormData ? payload : JSON.stringify(payload);
  if (typeof body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(path, {method, headers, body, credentials: "same-origin", redirect: "error"});
  const data = await response.json();
  if (!response.ok) throw new RequestError(data.code || "SERVICE_ERROR");
  return data;
}

function impact(result, reason) {
  const rows = $("#change-rows");
  rows.replaceChildren();
  for (const id of result.affected_function_ids) {
    const row = document.createElement("p");
    row.textContent = [id, "　", result.before[id] || "未选择", " → ", result.after[id] || "未选择"].join("");
    rows.append(row);
  }
  $("#affected").textContent = result.affected_function_ids.join("、") || "无";
  $("#rules").textContent = "新增 " + (result.added_rules.join("、") || "无") +
    " / 停用 " + (result.removed_rules.join("、") || "无");
  $("#checks").textContent = result.changed_requirements.length + " 条需求变化，" +
    result.changed_check_ids.length + " 项检查变化";
  $("#readiness").textContent = result.approval_eligible ? "变更后可提交审批" : "仍有问题待处理";
  $("#choice-reason").textContent = reason;
}

async function process(form, command, transaction) {
  if (pending) return;
  pending = true;
  alert.hidden = true;
  retryButton.hidden = true;
  retry = undefined;
  const action = form.dataset.operation;
  const modal = $("dialog[open]");
  const disabled = Array.from(document.querySelectorAll("button:enabled"));
  const wasFocused = document.activeElement;
  let leaving = false;
  try {
    const [path, data, method = "POST"] = transaction || submission(form, command);
    const previous = keys.get(form);
    const key = previous && previous.command === command ? previous.key : crypto.randomUUID();
    keys.set(form, {command, key});
    disabled.forEach(control => control.disabled = true);
    // Keep a pending form intact for a retry. Never keep a token in markup or storage.
    form.inert = true;
    form.setAttribute("aria-busy", "true");
    status("正在处理，请稍候…");
    if (!transaction && ["choose", "approve"].includes(action)) {
      if (action === "choose") {
        impact(await submit(path + "/preview", data, "POST", key), data.reason);
      } else {
        $("#approval-reason").textContent = data.reason;
      }
      status("");
      confirmation = {form, command, data: [path, data, method]};
      const dialog = $(action === "choose" ? "#preview" : "#approval");
      dialog.showModal();
      return;
    }
    const result = await submit(path, data, method, key);
    if (modal?.open) modal.close();
    if (action === "login") form.reset();
    finish(action, result);
    leaving = true;
  } catch (error) {
    if (modal?.open) modal.close();
    if (transaction && (!(error instanceof RequestError) ||
        ["SERVICE_ERROR", "STORAGE_UNAVAILABLE"].includes(error.code))) {
      retry = {form, command, transaction};
      retryButton.hidden = false;
    }
    report(error);
  } finally {
    if (!leaving) {
      form.inert = false;
      form.removeAttribute("aria-busy");
      disabled.forEach(control => control.disabled = false);
      pending = false;
      if ($("dialog[open]")) {
        $("dialog[open] [data-confirm]").focus();
        $("dialog[open]").addEventListener("close", () => {
          if (alert.hidden) wasFocused?.focus();
        }, {once: true});
      }
    }
  }
}

retryButton.addEventListener("click", () => {
  if (retry) process(retry.form, retry.command, retry.transaction);
});
document.addEventListener("submit", event => {
  event.preventDefault();
  process(event.target, event.submitter?.value);
});
document.addEventListener("input", event => {
  if (event.target.form) keys.delete(event.target.form);
  if (retry?.form === event.target.form) {
    retry = undefined;
    retryButton.hidden = true;
  }
});
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("cancel", event => { if (pending) event.preventDefault(); });
  dialog.querySelector("[data-dismiss]").addEventListener("click", () => dialog.close());
  dialog.querySelector("[data-confirm]").addEventListener("click", () => {
    process(confirmation.form, confirmation.command, confirmation.data);
  });
}
$('input[name="workbooks"]')?.addEventListener("change", event => identifyFiles(event.target.files));
$('select[name="fact"]')?.addEventListener("change", event => factHelp(event.target));

async function refresh(watch) {
  const {watch: url, count, stage, state} = watch.dataset;
  try {
    const response = await fetch(url, {credentials: "same-origin", cache: "no-store"});
    const data = await response.json();
    if (!response.ok) throw new RequestError(data.code || "SERVICE_ERROR");
    if (!pending && (data.status !== state || data.stage !== stage || data.attempts.length !== Number(count))) {
      location.reload();
      return;
    }
  } catch (error) {
    report(error);
    return;
  }
  setTimeout(() => refresh(watch), 1600);
}
const watch = $("[data-watch]");
if (watch) setTimeout(() => refresh(watch), 1000);
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
