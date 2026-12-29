"use strict";

const retry = document.getElementById("retry");
const statusLine = document.getElementById("status");
const systems = document.getElementById("systems");

async function connect() {
  retry.disabled = true;
  systems.replaceChildren();
  statusLine.textContent = "正在连接本地工作进程…";
  try {
    const invoke = window.__TAURI__.core.invoke;
    const health = await invoke("reconnect");
    const { pages } = await invoke("exchange", { body: {
      op: "read", queries: [{resource: "systems", limit: 9}]
    } });
    for (const { name } of pages[0].rows) {
      const row = document.createElement("li");
      row.textContent = name;
      systems.append(row);
    }
    statusLine.textContent = "本地工作进程已就绪 · v" + health.version + " · " + pages[0].total + " 个系统";
  } catch {
    statusLine.textContent = "工作进程未连接。请重连并检查状态，已提交的操作不会自动重发。";
  } finally {
    retry.disabled = false;
  }
}
retry.addEventListener("click", connect);
connect();

setInterval(async () => {
  if (retry.disabled || !systems.children.length) return;
  try {
    await window.__TAURI__.core.invoke("exchange", {body: {op: "health"}});
  } catch (err) {
    if (err !== "BUSY" && !retry.disabled) {
      systems.replaceChildren();
      statusLine.textContent = "连接已中断。重新连接后请先检查操作状态。";
    }
  }
}, 3000);
