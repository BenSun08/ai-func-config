# Local review demonstration

This walkthrough uses invented Mica documents. It requires the
[project database](../operations/database.md) and a single-user account. It works
with model inference disabled. A successful programmatic check can
also be replayed without populating the application database.

## Prepare once

Follow [database setup](../operations/database.md) through migration. From the
repository root, run the following once, using new output paths.

```bash
uv run --frozen python -m synthetic.renderers.review --output runtime/review-demo
uv run --frozen python -m scripts.local_access
```

The first command creates a native source archive, a file manifest
and a convenience folder named `upload-knowledge`. This folder
contains only the six inputs named by the release contract. The
archive preserves earlier synthetic materials separately. The second
command generates a private local login file. If you already created
`.env.access.local`, keep it and skip the second command.

## Start two local processes

In both terminals use the environment produced by the database setup.
The worker and HTTP process must share the same private data directory.
Run these lines from the root **in both terminals**.

```bash
export BUSCONFIG_DATABASE_URL="$(sed -n 's/^BUSCONFIG_DATABASE_URL=//p' .env.dev.local)"
export BUSCONFIG_DATA_DIR="$PWD/runtime/review-store"
export BUSCONFIG_MODEL_MODE=disabled
```

In the first terminal start the worker.

```bash
uv run --frozen busconfig worker
```

In the second terminal start the local server.

```bash
export BUSCONFIG_REVIEWER_TOKEN="$(sed -n 's/^BUSCONFIG_REVIEWER_TOKEN=//p' .env.access.local)"
uv run --frozen uvicorn busconfig.api.app:app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --ws none
```

Visit [Mica](http://127.0.0.1:8000/) in a local browser. Use the
value of `BUSCONFIG_REVIEWER_TOKEN` from the private file in the
password field. Never paste it into an address, screenshot or log.

## Review an order

1. Open **知识库**. Select all six files from
   `runtime/review-demo/upload-knowledge`. Choose **检查并导入**.
   Check five functions, 13 configuration revisions, the cited
   documents, rules, and the two alternative drivers. Provide a
   reason in **发布依据** and choose **发布此版本**. On subsequent
   runs use the verified release already listed.
2. Return to **订单工作台**. Open **新建订单**, create a fresh
   `TRIAL` order with your choice of synthetic name and select the
   released knowledge. Leave the optional signals blank for this case.
3. In **订单资料** choose `logic.xlsx` and `trim.xlsx` together
   from `runtime/review-demo/orders/review-tag`. Confirm the two role
   suggestions and enter the business revision `Mica-review-tag-R1`.
   Choose **导入并检查**. Check the mapped headers, version and
   completeness. Then choose **开始运行**. Follow the four stages,
   wait for **待审核**, and open **查看审核结果**.
4. The four signed exclusions need no configuration. The route tag
   still needs one. Open **站牌照明**, compare `logic · B4` and
   `trim · C4` with the two alternatives. The chalk socket rules out
   `INK.1`. The two remaining drivers are linear and switched.
   Choose `INK.2`, enter a reason, preview and confirm the change.
   **全单校验** forecasts the report. Check the saved decision before
   approval. A submission reporting **待恢复原件** requires the original
   bytes to be restored before retrying. Keep the tab and reason intact.
5. Open this decision in a second tab. In the first tab switch to
   `WAX.1`, enter a reason and check the before/after selections,
   affected functions and eligibility before confirming. A submission
   from the old tab is rejected with a stale version. Its reason
   remains visible. Choose **读取最新版本**.
6. In **全单审核** inspect the coverage, checks and hashes. Enter an
   approval reason and confirm the exact decision. Inspect the
   approval in **版本与导出**. Use a draft request for unfinished work
   or an approved request for the approved revision. Leave the worker
   running or run `busconfig worker --drain` in the same environment.
   In **版本与导出** use **刷新状态**, verify the decision and label
   under **文件详情**, then download the ready [workbook](../reference/export-columns.md).
   The download button becomes available once the page can check
   the receipt. Use loopback or HTTPS for the browser's hash check.
   If you see **下载未完成**, check the message at the top of the page. For an expired
   session use **在新标签页登录**, then retry with the same button. If the object
   is unavailable or its hash fails, ask the operator to restore the exact
   file. Verify the receipt before using any copy.
7. To see the historical distinction, return to the approved
   function, enter a reason, select **清空选择** and confirm the
   preview. The child has no selected alternative. Current approval
   is empty and **版本与导出** still identifies the older approval.
   If you kept the previous **版本与导出** tab open, try its old
   download button. The warning identifies a historical file and
   the browser receives no download. Choose **刷新状态**, check the
   **历史版本** label and decision ID, then download that original
   if needed. Its workbook keeps the approval recorded at creation.

For a separate missing-field example use a fresh order, the files
from `orders/review-missing` and `Mica-review-missing-R1`. Open
**补充或更正事实** for **站牌照明**, choose **Socket · 缺失**,
enter `slate`, a synthetic inspection basis and a reason. Save and
verify the new input generation and `INK.1`. Use only observed facts
when filling a field. The raw source remains unchanged.

Use **退出** to end the session. Stop both foreground processes
with Ctrl-C. Keep the database and store together for the next run.
See [database setup](../operations/database.md) for stopping the local database.

## Check recovery and historical views

- If the latest report omits a manual conclusion, **全单审核** shows
  **最新报告未能核对全部人工结论**. Inspect the evidence for each
  instance and requirement. Correct the underlying facts or obtain
  a reviewed knowledge change, then generate a fresh decision. A
  valid earlier signed report can still be exported as **历史批准**.
  If the signed report itself is affected, its receipt remains available
  for investigation. See [manual verification across versions](../reference/review-transitions.md#manual-evidence-across-validator-changes).
- If processing stops after a fact, demand or manual test was saved,
  open the order from the workbench. Under **已保存更正，等待校验**,
  inspect **查看已保存的内容** as the original reviewer. Choose
  **继续校验已保存的更正**. This also works from a fresh tab. A new
  workbook or knowledge binding supersedes an unfinished answer.
  A deliberate workbook or release change also starts a fresh review
  after a completed correction. The original facts may differ from the
  corrected facts in history. Recheck them before selecting or signing.
- Create a separate order for each case. For `E19`, use `logic.xlsx`
  and `pins.xlsx` with business revision `Mica-dispute-r1`. For `M38-r1`,
  use `trim.xlsx` and `submission.xlsx` with business revision `M38-r1`
  and external record version `TRIM-D4`. Inspect the issues in
  **订单资料**. Successful parsing can coexist with a source or
  selection conflict.
  For incomplete mapping, follow **核对资料**, expand **更新订单工作簿**,
  replace the affected role and check the new mapping before running.
- After an upgrade, a run marked `VERSION_MISMATCH` needs a fresh
  submission. If **核对工作簿** appears, replace the affected file
  under **更新订单工作簿** with a standard Excel workbook, then run
  the new generation. Renaming a template is insufficient. Check a
  previous approval in **版本与导出**. In the knowledge library a
  prior receipt still shows its reviewer and reason when the old
  source no longer passes. Check the warning and import corrected
  files separately. When **发布受阻** identifies a reused version,
  keep the existing record and issue a new version for changed content.
- If you see **此知识版本仅供追溯**, open **核对知识库**. Check the
  existing approval and its workbook first. With reusable documents,
  choose **更改知识库** and save the reviewed association. For the
  first import or when the old files need replacement, select all
  required workbooks, **替代知识库** and **换库原因** together. Include
  unchanged files you need. Inspect the new mapping and review prior
  corrections before running. If the list is empty, arrange a new
  reviewed release first.

- **已登记的原件** lists recorded source identities when an earlier
  order lacks a web receipt or its mapping cannot be read. Check document
  fingerprints. Restore damaged receipts from backup. A native order
  may already show its current release without a web receipt. After
  restoring originals, use **开始运行** only to request a new decision.
  Reassociating the same knowledge is unnecessary and returns a conflict.
  For an unbound order, associate a release and inspect the new mapping.
  If the decision says the alias or applicability policy changed,
  use the complete replacement procedure below. A prior approval
  remains readable. Review edits require the current interpretation.
  If an earlier run stops with `VERSION_MISMATCH`, inspect its stage
  and the current decision first. A new alias reviewer or ownership
  rule can invalidate a run even after planning. The existing approval
  remains attached until an actual update.
  If a partial update returns `UNSUPPORTED_ORDER_CONTEXT`, check the
  reader and reviewed aliases. To accept a new interpretation, open
  **更新订单工作簿**. Select every order workbook, including the original
  submission or parent where present. Under **更新范围** choose
  **以本次上传的文件替换全部资料**. Supply the business revision and reason,
  then choose **导入并检查**. Verify that all roles are present. A missing
  role would be dropped on replacement. Inspect the new generation and
  rerun the order. A prior signature stays in history. Review the new
  result before signing again. If the complete import fails, keep the
  prior generation and ask the operator to examine the original evidence.
- For **工作簿读取版本已更新**, follow **核对工作簿** and resubmit all
  order workbooks, including any original submission or parent. Keep
  their actual business revisions. Check the new mapping, run the order
  and review the new results. Previous approvals remain in history.
- If another validation supersedes an approved report, use
  **重新生成决策** to produce a new decision before seeking approval.
  Prior approvals and their pinned exports remain historical. If the
  whole-order validator or one of its components has changed, the
  original report may pass
  while the new approval is disabled. Ask an editor or reviewer to
  generate a fresh decision.
- Open a completed run, then change the decision in a second tab.
  Reload the run. **历史运行** identifies its older result even if
  the two decisions share an input generation. Earlier failed jobs
  also carry this label after a retry. Use **当前订单** for
  the live view. An excluded function shows its own source rows.
- Enter a reason and lose the login session before preview. Sign in
  again with the same identity in a separate tab. Return and use
  **恢复当前表单**. Confirm the retained input before resubmitting.
  The server still checks the original generation and decision.
- If a confirmed choice or approval loses its reply, leave the form
  unchanged and use **重试已确认的操作**. A busy response allows a
  later retry. After an intervening approval, read the order history
  to inspect the recorded decision and approver.

## Automated replay

With the [local browser prerequisite](../operations/environment.md#local-review-application-environment)
and the dedicated test database, the following uses separate random schemas,
temporary HTTP ports and fresh browser contexts. Each test creates its own
synthetic inputs. The optional screenshot variable should point to a fresh
private directory.

```bash
export BUSCONFIG_TEST_DATABASE_URL="$(sed -n 's/^BUSCONFIG_TEST_DATABASE_URL=//p' .env.dev.local)"
BUSCONFIG_UI_EVIDENCE_DIR="$PWD/runtime/browser-evidence" uv run --frozen pytest tests/browser -q -s
```

The [inspection notes](../examples/ui/README.md) link to captured application
screens. The [HTTP guide](../reference/api.md) lists exact payloads and failure codes.
