# Development · Mica v0.1

14 synthetic orders. The invariant and resource gate passed. Model assistance was disabled.

## Checked discovery

| Policy | Complete | Plan matches | Abstentions | Wrong acceptances | Violations |
| --- | --- | --- | --- | --- | --- |
| row | 12/14 | 5/6 | 13/13 | 0/13 | 0 |
| function | 13/14 | 6/6 | 13/13 | 0/13 | 0 |
| hybrid | 13/14 | 6/6 | 13/13 | 0/13 | 0 |

## Order outcomes

| Order | Family | row | function | hybrid |
| --- | --- | --- | --- | --- |
| [E01](E01.json) | shelf-dial | matched | matched | matched |
| [E19](E19.json) | shelf-dial | matched | matched | matched |
| [M32-r1](M32-r1.json) | shelf-dial | matched | matched | matched |
| [M33-r1](M33-r1.json) | route-tag | matched | matched | matched |
| [M34-r1](M34-r1.json) | route-tag | matched | matched | matched |
| [M35-r1](M35-r1.json) | paired-beacons | matched | matched | matched |
| [M36-r1](M36-r1.json) | paired-beacons | matched | matched | matched |
| [M37-r1](M37-r1.json) | paired-beacons | matched | matched | matched |
| [M38-r1](M38-r1.json) | route-tag | miss | miss | miss |
| [M39-r1](M39-r1.json) | route-tag | matched | matched | matched |
| [M40-r1](M40-r1.json) | stop-call | matched | matched | matched |
| [M41-r1](M41-r1.json) | stop-call | matched | matched | matched |
| [M42-r2](M42-r2.json) | stop-call | matched | matched | matched |
| [complete](complete.json) | shelf-dial | miss | matched | matched |

A match includes the addressed unresolved outcome where required.
A missing denominator has no rate. Human time and actual corrections were not observed.
The selection edit count in the summary is a lower bound on changes to the map.
See [counts and resources](summary.json) and [source and run pins](manifest.json).

## Fixed row pool

This comparison only measures a choice map. Neither replay can authorize review.

| Replay | Whole map | Wrong choices | Missed abstentions |
| --- | --- | --- | --- |
| score | 8/14 | 2/5 | 2/57 |
| checked | 12/14 | 0/6 | 0/57 |

6 checked searches were incomplete. The raw alternatives remain in each compressed observation.

## Separate controls

- No attributes, 3/14 orders matched.
- No rules, 11/14 orders matched.
- The same sources yielded 16 requirements with normalization and 0 without it.
- After removing coverage, 6/6 plans cleared the planner-only screen. 0/6 passed validation.

## Default decision

This development trial cannot choose a release policy.
- row gained 0 and lost 1 complete orders. Reasons include lower complete-order correctness, human review seconds and corrections unavailable.
- hybrid gained 0 and lost 0 complete orders. Reasons include human review seconds and corrections unavailable, no demonstrated gain.
