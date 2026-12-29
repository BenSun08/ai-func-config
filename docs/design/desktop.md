# Windows desktop target

Agreed product decisions for the first desktop release. The current Python
CLI and browser service are separate deliverables. Their PostgreSQL schema,
role checks, local-only model and export format describe the service. A passing
service test does not establish desktop support.

For implementation, use the [code assessment and phased tasks](desktop-implementation-plan.md)
and resume from the [current handoff](../status.md). For client qualification
use [the separate target checks](../status.md#desktop-next-action).
The [selection design](selection-core.md) extends D04–D10 and D13 with
native workbooks, Word libraries, evidence-backed proposals and matched
quality comparisons. See the [D14–D20 implementation plan](selection-implementation-plan.md) for tasks and regression selectors.

## Boundaries

- **Q1–6.** One engineer on Windows 10/11 x64 can complete a whole order offline.
  Keep platform operations behind interfaces for other operating systems and a
  future team service. Tauri 2 with WebView2 handles restricted windows and
  child lifetime. A long-lived Python process owns business logic and SQLite
  writes. Use versioned, bounded, batched requests over pipes without a local
  listening port. Process isolation and window permissions motivated this
  choice. Measure latency and memory on Windows before making performance claims.
- **Q7–8, Q12.** Support no model, intranet and external API modes. Start with
  replaceable OpenAI-compatible Chat Completions. Pin one connection per run,
  keep credentials outside project records and support model-free fallback.
  Never silently switch networks. No separate authorizer, signed policy import
  or per-order approval dialog. Send only the minimal redacted evidence allowed
  by the local project settings. Never send source files, human references or
  unredacted text. Log the mode and fallback without sensitive payloads.
- **Q16.** Supply an offline installer with the Python runtime and offline
  WebView2 resources. Manual upgrades take a recoverable backup before migration.
  Test interrupted upgrades, restore and worker restarts without duplicate
  decisions or automatic repeat billing.

## One order

1. **Q4, Q17.** Bind a published function library and four versioned inputs
   (车型配置、引脚定义、开关布局、逻辑表). Extract requirements independently of
   library candidates. Retrieve complete alternatives and applicable experience,
   preserve citations, then independently check exclusions, dependencies and
   single choice. Run selection and evaluation for all nine systems from day one
   (车身、底盘、电器、热管理、三电、上下客、饰件、上退电、通用).
2. **Q10, Q13.** Maintain versioned experience in the application. Excel supports
   batch import to draft and export. Record scope, triggering evidence, effect,
   exceptions, missing-evidence behavior and rationale. Avoid order-specific
   answers and mandatory hand-filled attribute sheets. A single engineer may
   publish after positive, counterexample, missing-evidence and regression tests.
3. **Q5, Q9, Q17.** Freeze the pre-review result R0. Rank conflicts, missing
   evidence and possible omissions by risk and impact. Record edits and reasons,
   show affected choices and revalidate the whole order. Self-confirmation is
   allowed. Unresolved hard conflicts and unverified necessary conditions block
   confirmation. Preserve the confirmed revision Rn independently.
4. **Q18, Q21–22.** Export two synchronized workbooks from Rn. The audit copy
   includes results with all candidates and selection flags, evidence, unresolved
   items, coverage and run history. Generate the delivery layout from the bound
   library or a matching blank template with original row order. Check completeness,
   duplicate keys and unmapped selections. Prefill D1 from order data, allow edits
   and retain the final title. Neither workbook requires a human answer sheet.
5. **Q23–24.** Compare R0 and Rn separately with the optional independent human
   reference H. Export differences separately. Exclude H and scores from delivery
   files and keep H outside selection, retrieval and prompts.

## Acceptance evidence still needed

| Boundary | Proof to collect |
| --- | --- |
| Windows host | Offline install, Unicode paths, IPC timeout and crash recovery, restart, backup and restore on both target versions |
| Runtime | Synthetic whole-order traces for all nine systems, one selection per function, cross-system dependencies, missing evidence and self-confirmation blocks |
| Model adapters | Mocked success, timeout, invalid responses, redaction and no network switching in each mode |
| Workbook delivery | Read back both files and reconcile to Rn, verify template order and D1, fail closed on incompatible mappings, confirm H cannot change R0 |
| Quality | Separate the capability checks above from the blind evaluation below |

**Q11, Q14–15, Q19–20, Q23–24.** Inventory labeled orders first. Split by
independent order family before sizing the holdout. Never reuse a family used
to derive experience as a blind example. Freeze common and platform-specific
critical errors before unblinding. One critical error blocks acceptance.

Only pre-review R0 counts for AI quality. For each mode separately report
micro precision TP/(TP+FP) ≥95% and recall TP/(TP+FN) ≥90% overall, with
≥90% and ≥80% respectively in **each** system. Wrong versions count as both
FP and FN. Abstention on a known positive is FN. Quarantine ambiguous groups
(blank, multiple selections, duplicate keys or incompatible versions) with
reasons. Show full diagnostics, comparable counts, exclusions and fallback
rates. Unresolved critical groups, unknown denominators or insufficient samples
cannot pass. Pair any experiment with its baseline on identical orders,
library, eligibility and scoring. Investigate each changed FP and FN.
