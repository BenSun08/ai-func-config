import { InvalidInput, escapePart, jsonBody, submission, identifyFiles, factHelp, root } from "./inputs.js";

const $ = selector => document.querySelector(selector);
const page = document.body.dataset;
const message = $(".notice");
const alert = $(".feedback");
let csrf = $('meta[name="csrf"]')?.content;
const keys = new WeakMap();
let pending = false;
let confirmation;
let retry;
const retryButton = $("#retry-confirmed");

const explanations = {
  UNAUTHORIZED: csrf ? "登录已失效。请在新标签页登录，返回此页恢复当前表单。" : "令牌无效，请检查后重试。",
  INVALID_CSRF: "登录会话已变更。请核对身份，再恢复当前表单。",
  IDENTITY_CHANGED: "登录身份已变更，未恢复表单。请切回原身份后重试。先前操作的结果请查阅版本记录。",
  SESSION_UNAVAILABLE: "暂时无法读取登录状态。请检查连接后再恢复表单。",
  WORKBOOK_READER_CHANGED: "工作簿读取版本已更新，请重新上传全部订单工作簿后再运行。",
  WORKBOOK_POLICY_CHANGED: "原工作簿未通过检查，无法批准。请核对文件类型、重复单元格、隐藏内容和删除线。再检查工作表、公式范围和显示格式，更新 .xlsx 后重新运行。若部分更新无法还原资料，请一并上传全部订单工作簿，选择“以本次上传的文件替换全部资料”，再核对并运行。",
  REPORT_REPLAY_MISMATCH: "原校验报告与本次复核不一致。请读取最新版本，重新生成决策后再审批。若设备别名已变更，请重新上传全部订单工作簿，并选择“以本次上传的文件替换全部资料”。",
  ALREADY_APPROVED: "此版本已获批准。已保留原理由，请读取最新版本查看审批记录。",
  EXPORT_STATUS_UNAVAILABLE: "无法核对文件版本，未下载。请刷新状态后重试。",
  EXPORT_NOW_HISTORICAL: "这份文件现为历史版本，未下载。请刷新状态后核对，再选择下载。",
  EXPORT_STATUS_CHANGED: "文件状态已变化，未下载。请刷新状态后核对，再选择下载。",
  DOWNLOAD_INTERRUPTED: "下载中断，请检查连接并使用本机回环地址或 HTTPS 重试。",
  REQUEST_TIMEOUT: "请求超时，请确认连接后重试。",
  INVALID_DOCUMENT: "文件检查未通过。请检查文件类型、角色、版本、表头和清单，确认工作表齐全，公式范围没有重叠。",
  INVALID_REQUEST: "提交内容无效，请核对编号、字段类型与必填项。",
  REQUEST_TOO_LARGE: "文件或请求过大，请检查文件大小。",
  INVALID_FACT: "字段值与本次审核条件不符，请核对数据类型、单位和范围。",
  INVALID_VERIFICATION: "该检查不允许由这条人工证据确认。",
  DEMAND_CONFLICT: "结论与已生效的资料冲突，请检查原始需求。",
  FORBIDDEN: "当前身份无权执行此操作。",
  INELIGIBLE_SELECTION: "配置尚未通过必要检查，请先补充证据。",
  SELECTION_CONFLICT: "变更不符合全单约束，请检查相关功能和规则。",
  REPLACEMENT_REQUIRED: "业务版本变更时，请一并更新全部资料。",
  UNSUPPORTED_ORDER_CONTEXT: "无法按原有规则和审核记录还原本次资料。若部分更新无法还原资料，请一并上传全部订单工作簿，选择“以本次上传的文件替换全部资料”，再核对并运行。如仍失败，请联系管理员核对历史版本。",
  UNCHANGED_INPUT: "资料和关联知识库未变化，已保留当前审核记录。",
  KNOWLEDGE_REVIEW_REQUIRED: "此知识版本仅供追溯。请核对订单资料并关联已复核的版本，再重新运行。",
  KNOWLEDGE_CONTENT_CONFLICT: "此版本未通过当前校验。请返回版本列表，核对原始文件并重新导入。已保留发布依据。",
  IDENTITY_CONFLICT: "标识与既有内容冲突，请核对标识和版本。",
  KNOWLEDGE_PUBLICATION_BLOCKED: "此版本不能发布。请返回版本列表，检查问题后重新导入。",
  KNOWLEDGE_ALREADY_RELEASED: "相同内容已有发布记录，请返回知识库核对。",
  BUSY: "服务繁忙，请稍后重试。",
  STORAGE_UNAVAILABLE: "暂时无法读取本地存储，请恢复服务后重试。",
  ARTIFACT_MISMATCH: "文件完整性校验失败，请联系管理员恢复原件后重试。",
  QUEUE_FULL: "队列已满，请稍后重试。",
  ORDER_EXISTS: "订单编号已存在，请打开已有订单或使用新编号。",
};

class RequestError extends Error {
  constructor(code) {
    const stale = code.startsWith("STALE_") || code === "CURRENT_REVISION" || code === "CLARIFICATION_PENDING";
    const note = stale ? "版本已更新。未覆盖当前结果，请读取最新版本后再核对。" :
      explanations[code] || "请求未能完成，请检查输入和处理记录。";
    super(note + "（" + code + "）");
    this.code = code;
    this.stale = stale;
  }
}

function closeCancellation() {
  const cancel = $('form[data-operation="cancel"]');
  if (cancel) {
    cancel.dataset.closed = "true";
    cancel.querySelector("button").disabled = true;
  }
}

function reviewFailure(form, error) {
  const action = form?.dataset.operation;
  if (action !== "release" && action !== "approve") return;
  const storage = ["ARTIFACT_MISMATCH", "STORAGE_UNAVAILABLE"].includes(error.code);
  const mark = $(".page-head .status");
  if (action === "release") {
    const duplicate = error.code === "KNOWLEDGE_ALREADY_RELEASED";
    const retired = ["KNOWLEDGE_CONTENT_CONFLICT", "KNOWLEDGE_PUBLICATION_BLOCKED", "IDENTITY_CONFLICT"].includes(error.code);
    if (!(storage || duplicate || retired)) return;
    if (error.code === "IDENTITY_CONFLICT") {
      $(".feedback span").textContent = "此标识已绑定其他内容。请核对已发布记录，为变更内容建立新版本后重新导入。（IDENTITY_CONFLICT）";
    }
    const definitions = $("#knowledge-definitions");
    if (retired && definitions) definitions.hidden = true;
    if (retired || duplicate) form.dataset.closed = "true";
    mark.textContent = duplicate ? "同内容已发布" : "发布受阻";
  } else {
    const approved = error.code === "ALREADY_APPROVED";
    const retired = error.code === "KNOWLEDGE_REVIEW_REQUIRED";
    const policy = retired || ["WORKBOOK_POLICY_CHANGED", "WORKBOOK_READER_CHANGED"].includes(error.code);
    if (!(approved || policy || storage || error.stale || error.code === "REPORT_REPLAY_MISMATCH")) return;
    const verdict = $("#report-verdict");
    if (verdict) verdict.textContent = "原报告通过。已排除的功能无需选择。";
    mark.textContent = storage ? "待恢复原件" : approved ? "已有审批记录" : "需重新校验";
    if (!storage) {
      form.dataset.closed = "true";
      $("#latest").hidden = false;
      if (policy) {
        $("#latest").href = "/app" + root + "/sources";
        $("#latest").textContent = retired ? "核对知识库" : "核对工作簿";
      }
    }
  }
  mark.className = "status";
}

function report(error, form) {
  message.hidden = true;
  const text = error instanceof RequestError || error instanceof InvalidInput
    ? error.message : "连接中断，暂时无法确认结果。请保持原输入重试或核对处理记录。";
  let notice = text;
  if (watch && error.code === "UNAUTHORIZED") {
    notice = "登录已失效。请在新标签页登录，返回此页手动刷新。（UNAUTHORIZED）";
  }
  if (watch && error.code === "INVALID_CSRF") {
    notice = "登录会话已变更。请手动刷新，核对运行状态后再操作。（INVALID_CSRF）";
  }
  if (watch && ["UNAUTHORIZED", "INVALID_CSRF"].includes(error.code)) closeCancellation();
  $(".feedback span").textContent = notice;
  if ($("#latest")) $("#latest").hidden = !error.stale;
  const needLogin = csrf && ["UNAUTHORIZED", "INVALID_CSRF", "IDENTITY_CHANGED", "SESSION_UNAVAILABLE"].includes(error.code);
  $("#reauth").hidden = !needLogin || (!!watch && error.code === "INVALID_CSRF");
  recoverButton.hidden = !needLogin || !!watch;
  reviewFailure(form, error);
  alert.hidden = false;
  alert.focus();
}

function status(text) {
  message.textContent = text;
  message.hidden = !text;
}

const recoverButton = $("#resume-session");
recoverButton.addEventListener("click", async () => {
  if (pending) return;
  recoverButton.disabled = true;
  try {
    const response = await fetch("/session", {
      credentials: "same-origin", cache: "no-store", signal: AbortSignal.timeout(12000),
    });
    const data = await response.json();
    if (!response.ok || !data.csrf) throw new RequestError("UNAUTHORIZED");
    // Each role has exactly one provisioned identity in this local version.
    if (data.role !== page.role) throw new RequestError("IDENTITY_CHANGED");
    csrf = data.csrf;
    $('meta[name="csrf"]').content = csrf;
    alert.hidden = true;
    status("会话已恢复，表单已保留。请核对后重新提交或重试原操作。");
    message.focus();
  } catch (error) {
    report(error instanceof RequestError ? error : new RequestError("SESSION_UNAVAILABLE"));
  } finally {
    recoverButton.disabled = false;
  }
});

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
    case "resume": return navigate(target, "已恢复更正，校验完成");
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
  const body = payload instanceof FormData ? payload : jsonBody(payload);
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
  $("#readiness").textContent = result.approval_eligible ? "预计通过，审批时仍需核对原件" : "仍有问题待处理";
  $("#choice-reason").textContent = reason;
}

async function process(form, command, transaction) {
  if (pending || form.dataset.closed) return;
  pending = true;
  alert.hidden = true;
  const action = form.dataset.operation;
  const modal = $("dialog[open]");
  const disabled = Array.from(document.querySelectorAll("button:enabled"));
  const wasFocused = document.activeElement;
  let leaving = false;
  try {
    const [path, data, method = "POST", confirmedKey] = transaction || submission(form, command);
    const previous = keys.get(form);
    const key = confirmedKey || (previous?.command === command && previous?.key) || crypto.randomUUID();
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
      confirmation = {form, command, data: [path, data, method, key]};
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
    // A transport failure leaves the committed outcome unknown. A subsequent busy
    // or expired session response must not lose the request or its original key.
    if (transaction) {
      const temporary = !(error instanceof RequestError) ||
        ["SERVICE_ERROR", "STORAGE_UNAVAILABLE", "ARTIFACT_MISMATCH", "BUSY", "REQUEST_TIMEOUT"].includes(error.code);
      const session = ["UNAUTHORIZED", "INVALID_CSRF"].includes(error.code);
      if (temporary) retry = {form, command, transaction};
      else if (!session && retry?.form === form && retry.transaction[3] === transaction[3]) retry = undefined;
      retryButton.hidden = !retry;
    }
    report(error, form);
  } finally {
    if (!leaving) {
      form.inert = false;
      form.removeAttribute("aria-busy");
      disabled.forEach(control => control.disabled = !!control.form?.dataset.closed);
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

async function downloadExport(button) {
  if (pending) return;
  pending = true;
  alert.hidden = true;
  const badge = button.closest(".line").querySelector(".status");
  button.setAttribute("aria-busy", "true");
  badge.textContent = "正在核验";
  badge.className = "status";
  status("正在下载并核对文件指纹。");
  try {
    const response = await fetch(button.dataset.url, {
      credentials: "same-origin", cache: "no-store", redirect: "error",
      signal: AbortSignal.timeout(60000),
    });
    if (!response.ok) {
      const result = await response.json();
      throw new RequestError(result.code || "SERVICE_ERROR");
    }
    const current = response.headers.get("X-Export-Current");
    if (current !== "true" && current !== "false") {
      throw new RequestError("EXPORT_STATUS_UNAVAILABLE");
    }
    if (current !== button.dataset.current) {
      // Retire the stale approval and download controls together.
      document.querySelectorAll("[data-history-snapshot]").forEach(item => item.remove());
      throw new RequestError(current === "false" ? "EXPORT_NOW_HISTORICAL" : "EXPORT_STATUS_CHANGED");
    }
    const expected = button.dataset.receipt;
    if (response.headers.get("ETag") !== '"' + expected + '"') {
      throw new RequestError("ARTIFACT_MISMATCH");
    }
    const bytes = await response.arrayBuffer();
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    const actual = Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2, "0")).join("");
    if ("sha256:" + actual !== expected) throw new RequestError("ARTIFACT_MISMATCH");

    const copy = document.createElement("a");
    copy.download = button.dataset.filename;
    copy.href = URL.createObjectURL(new Blob([bytes], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }));
    copy.click();
    setTimeout(() => URL.revokeObjectURL(copy.href), 30000);
    badge.className = "status READY";
    badge.textContent = "可下载";
    status(current === "true" ? "文件指纹已核对，请查看浏览器的下载记录。" :
      "已核对历史版本的文件指纹，请查看浏览器的下载记录。");
  } catch (error) {
    badge.textContent = "下载未完成";
    badge.className = "status FAILED";
    report(error instanceof RequestError ? error : new RequestError("DOWNLOAD_INTERRUPTED"));
    if (error.code === "UNAUTHORIZED") {
      $(".feedback span").textContent = "登录已失效。在新标签页登录后，返回此页重新下载。（UNAUTHORIZED）";
      recoverButton.hidden = true;
    }
  } finally {
    button.removeAttribute("aria-busy");
    pending = false;
  }
}

for (const button of document.querySelectorAll("button[data-receipt]")) {
  button.addEventListener("click", () => downloadExport(button));
  button.disabled = false;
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
const workbooks = $('input[name="workbooks"]');
if (workbooks) {
  workbooks.addEventListener("change", () => identifyFiles(workbooks.files));
  // The file picker is usable while this module and its imports are loading.
  if (workbooks.files.length) identifyFiles(workbooks.files);
}
$('select[name="fact"]')?.addEventListener("change", event => factHelp(event.target));

async function refresh(watch, failures = 0) {
  const {watch: url, count, stage, state} = watch.dataset;
  const note = $("#watch-note");
  let delay = 1600;
  try {
    const response = await fetch(url, {
      credentials: "same-origin", cache: "no-store", signal: AbortSignal.timeout(12000),
    });
    const data = await response.json();
    if (!response.ok) {
      if (response.status >= 500 || [408, 429].includes(response.status)) {
        throw new Error("temporary");
      }
      note.textContent = "自动刷新已暂停。请核对登录和运行记录后手动刷新。";
      closeCancellation();
      report(new RequestError(data.code || "SERVICE_ERROR"));
      return;
    }
    if (!pending && (data.status !== state || data.stage !== stage || data.attempts.length !== Number(count))) {
      location.reload();
      return;
    }
    failures = 0;
    note.textContent = note.dataset.online;
  } catch {
    delay = Math.min(10000, 1600 * 2 ** failures);
    failures = Math.min(failures + 1, 4);
    note.textContent = "暂时无法更新运行状态，将自动重试。当前显示的是上次读取的结果。";
  }
  setTimeout(() => refresh(watch, failures), delay);
}
const watch = $("[data-watch]");
if (watch) {
  const note = $("#watch-note");
  note.dataset.online = note.textContent;
  setTimeout(() => refresh(watch), 1000);
}
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
