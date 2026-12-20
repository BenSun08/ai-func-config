# Mica 0.1.1 local delivery record

**IN PROGRESS** · Synthetic application, private Linux profile.
The clean source is the commit containing this version of the
runbook. For the first verification from that checkout use
`RELEASE_COMMIT=$(git rev-parse HEAD)`. The integrated record
will name the exact source and distinguish it from later review
evidence. No external distribution, tag or shared access is implied.

| Evidence | Status |
|---|---|
| [M0–M3 integration](progress.md#persistent-goal-ledger) | Verified locally. The [live comparison](../evals/reports/m2-comparison.md) showed no usable gain. |
| [Frozen v0.1 study](../evals/reports/release-v0.1.md) | Measured on the recorded version. Function discovery and model disabled retained. No further held-out runs. |
| [Deployment](examples/operations/deployment.json) and [worker interruption](examples/operations/worker-restart.json) | Unpublished development kits. |
| [Recovery exercise](progress.md#t162--recover-a-populated-installation-and-reproduce-the-signed-export) | Verified on a working tree. Repeat from clean source. |
| Clean checkout and [operator demonstration](runbook.md) | PLANNED. See [the four orders](demo.md#four-orders). |
| T16 review, integration, final independent review and main regression | PLANNED. See [review records](reviews/findings.md). |

Use the [test environment](environment.md#configure-the-full-test-suite)
for all checks. The prototype is single-user, requires native files
and supports bounded engineering checks. [Unsupported patterns and
remaining limitations](demo.md#limits-to-explain-at-handoff) apply.
