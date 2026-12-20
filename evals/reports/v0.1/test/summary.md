# Test · Mica v0.1

6 synthetic orders. The invariant and resource gate passed. Model assistance was disabled.

## Checked discovery

| Policy | Complete | Plan matches | Abstentions | Wrong acceptances | Violations |
| --- | --- | --- | --- | --- | --- |
| function | 5/6 | 5/6 | 3/3 | 0/3 | 0 |

## Order outcomes

| Order | Family | function |
| --- | --- | --- |
| [kite-17](kite-17.json) | mica-kite | matched |
| [kite-62](kite-62.json) | mica-kite | miss |
| [lark-49](lark-49.json) | mica-lark | matched |
| [lark-93](lark-93.json) | mica-lark | matched |
| [willow-36](willow-36.json) | mica-willow | matched |
| [willow-81](willow-81.json) | mica-willow | matched |

A match includes the addressed unresolved outcome where required.
A missing denominator has no rate. Human time and actual corrections were not observed.
The selection edit count in the summary is a lower bound on changes to the map.
See [counts and resources](summary.json) and [source and run pins](manifest.json).

Only the previously chosen function policy was evaluated. Re-verifying this report does not repeat inference or matching.
