# M1 paired smoke report

Development orders only. All comparisons ran locally with zero model calls.
The checked discovery runs complete known families. The separate fixed replay
shares the raw shortlist and cannot issue an approval.

| Case | Row | Function | Hybrid | Raw pool | Missing | Score-only | Checked replay |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E01 | Pass | Pass | Pass | LEVEL-A.1 | LEVEL-B.1, LEVEL-C.1, LEVEL-D.1 | LEVEL-A.1 | LEVEL-A.1 |
| E01.three-table | Pass | Pass | Pass | LEVEL-B.1, LEVEL-C.1, LEVEL-D.1 | LEVEL-A.1 | Abstain | Abstain |
| E04 | Pass | Pass | Pass | GLINT.1, SHADE.1 | None | Abstain | Abstain |
| E04.positive | Pass | Pass | Pass | GLINT.1, SHADE.1 | None | GLINT.1 | Abstain |

## Measured results

- Row matched 4/4 reference outcomes in 2.229 seconds across these orders.
- Function matched 4/4 reference outcomes in 2.120 seconds across these orders.
- Hybrid matched 4/4 reference outcomes in 2.133 seconds across these orders.
- Score-only replay proposed a wrong choice on 1/4 orders and missed 1/2 required abstentions.

The three-table shelf control loses its compatible revision at cutoff one.
Family completion restores it. The positive beacon variant gives GLINT.1 two
points even though it fails required reset behavior. SHADE.1 fails mechanism.
The two alternatives share a single function slot and cannot be combined.

The checked outcomes cover the reference scope. Undeclared functions elsewhere
in these narrow orders still need review before approval. Review time and
corrections were not measured. Retain function discovery as the default.
This smoke test supplies no held-out estimate or adoption decision.
