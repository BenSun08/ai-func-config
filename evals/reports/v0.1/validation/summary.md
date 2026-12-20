# Validation · Mica v0.1

9 synthetic orders. The invariant and resource gate passed. Model assistance was disabled.

## Checked discovery

| Policy | Complete | Plan matches | Abstentions | Wrong acceptances | Violations |
| --- | --- | --- | --- | --- | --- |
| row | 3/9 | 3/7 | 5/6 | 0/6 | 0 |
| function | 3/9 | 3/7 | 5/6 | 0/6 | 0 |
| hybrid | 3/9 | 3/7 | 5/6 | 0/6 | 0 |

## Order outcomes

| Order | Family | row | function | hybrid |
| --- | --- | --- | --- | --- |
| [alder-32](alder-32.json) | mica-alder | miss | miss | miss |
| [alder-67](alder-67.json) | mica-alder | matched | matched | matched |
| [alder-84](alder-84.json) | mica-alder | miss | miss | miss |
| [flint-15](flint-15.json) | mica-flint | miss | miss | miss |
| [flint-39](flint-39.json) | mica-flint | miss | miss | miss |
| [flint-44](flint-44.json) | mica-flint | matched | matched | matched |
| [madder-18](madder-18.json) | mica-madder | miss | miss | miss |
| [madder-53](madder-53.json) | mica-madder | miss | miss | miss |
| [madder-72](madder-72.json) | mica-madder | matched | matched | matched |

A match includes the addressed unresolved outcome where required.
A missing denominator has no rate. Human time and actual corrections were not observed.
The selection edit count in the summary is a lower bound on changes to the map.
See [counts and resources](summary.json) and [source and run pins](manifest.json).

## Fixed row pool

This comparison only measures a choice map. Neither replay can authorize review.

| Replay | Whole map | Wrong choices | Missed abstentions |
| --- | --- | --- | --- |
| score | 2/9 | 5/12 | 5/8 |
| checked | 5/9 | 0/6 | 0/8 |

2 checked searches were incomplete. The raw alternatives remain in each compressed observation.

## Separate controls

- No attributes, 0/9 orders matched.
- No rules, 2/9 orders matched.
- The same sources yielded 18 requirements with normalization and 6 without it.
- After removing coverage, 3/3 plans cleared the planner-only screen. 0/3 passed validation.

## Default decision

Retain function discovery. Human effort is unknown for both alternatives.
- row gained 0 and lost 0 complete orders. Reasons include human review seconds and corrections unavailable, no demonstrated gain.
- hybrid gained 0 and lost 0 complete orders. Reasons include human review seconds and corrections unavailable, no demonstrated gain.
