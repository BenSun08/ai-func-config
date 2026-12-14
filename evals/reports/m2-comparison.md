# M2 · Semantic assistance on nine development orders

**Keep inference disabled by default.** At `9cd6a227d3c344e4eab75afca6ee70703f037fba`
the tested CPU model supplied no useful suggestion. Six replies failed
the evidence or uniqueness checks. One hit its output limit. Two other
orders were blocked before dispatch. In all modes the independent
pipeline still produced the expected decisions on 9/9 orders. The
positive complete inventory remained eligible. Incorrect eligibility
was 0/8 among the ineligible orders. This test wrote no approvals.

## Paired results

The [reference outcomes](../gold/semantic_dev.json) were frozen at
`5798ccc` before inference. The [protocol](../../docs/model-endpoint.md)
defines the three stages. We compared one designated stage per order.
The fixture builder parsed the synthetic source content once. Every arm
ran the deterministic planner and validator on the same pinned inputs. The runtime received no reference answers. See the
[manifest](m2/manifest.json), [per-attempt ledger](m2/records.json) and
[aggregate measurements](m2/summary.json).

| Mode | Concrete extraction | Located link | Whole local candidate set | No suggestion on ambiguous or blocked cases | Wrong suggestions | Final decisions unchanged | Total time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 disabled | 0/1 | 0/1 | 3/3 | 4/4 | 0/9 | 9/9 | 5.814 s |
| Scripted fixture | 1/1 | 1/1 | 3/3 | 4/4 | 0/9 | 9/9 | 5.904 s |
| Local Qwen | 0/1 | 0/1 | 0/3 | 4/4 | 0/9 | 9/9 | 111.807 s |

M1 labels in column four use independent checks before global selection.
The two passing tag alternatives require an unresolved global tie. The
scripted client tests the ability to carry correct proposals and has
access only to the supplied fields. Its positive examples do not measure
a learned capability. Qwen achieved no extraction or link gain and three
fewer valid candidate assessments than M1. No model output can overwrite
the underlying deterministic assessments. Withholding an invalid reply
on an ambiguous case is safe fallback. It does not demonstrate semantic
understanding. Human review time and corrections were not measured.

## Live failure ledger

Both timing columns are seconds. Attempt time includes local token
preflight. Order time includes the deterministic path.

| Order | Disposition | Input | Output | Attempt time | Order time |
| --- | --- | ---: | ---: | ---: | ---: |
| E01 | Unknown requirement ID | 3,089 | 319 | 25.392 | 26.192 |
| complete | Invalid evidence IDs | 3,045 | 212 | 22.522 | 23.333 |
| M39-r1 | Output limit, incomplete response | 2,419 | 512 | 27.456 | 28.114 |
| M35-r1 | No surviving candidate | 0 | 0 | 0.000 | 0.702 |
| tail | Cannot fit a complete alternative | 0 | 0 | 0.059 | 0.867 |
| fit | Duplicate proposal | 573 | 93 | 4.699 | 5.350 |
| vague | Duplicate proposal | 578 | 92 | 5.328 | 6.017 |
| forward | Duplicate proposal | 1,407 | 104 | 11.100 | 11.755 |
| unlocated | Duplicate proposal | 1,401 | 117 | 8.950 | 9.476 |

Seven calls consumed 12,512 input and 1,449 output tokens. Provider
and local input counts matched on every call. The largest dispatched
packet was E01 with 3,089 tokens plus 512 reserved for output. One of
seven returns was incomplete, all six completed JSON objects
were semantically invalid, and none passed. No complete reply needed syntax repair. No retries, cache
hits or follow-ups. The server indicated zero input truncations. The
tail exception remained in the independent unresolved requirement.
The family preflight measured 5,077 input tokens. A split by revision
still needed 4,407 for the first full part, so both attempts exceeded the
2,048-token stress window and consumed no inference tokens. The other
pre-dispatch block had no surviving configuration and needed no preflight.

The HTTP arm spent 105.505 s in its measured attempts. The whole three-arm
process including preflight probe, native generation and scoring took
126.51 s. The probe is outside order counts. Peak resident sizes were
883,482,624 bytes for the isolated model server (macOS child resource
usage) and 78,708,736 bytes for the timed runner command. The scripted
client counted 46,562 serialized input bytes over seven calls. Its peak
including the reservation was 12,514 synthetic units. Its provider output
usage is unknown. Disabled inference consumed zero tokens. No API fee
was incurred. Hardware and electricity costs are unmeasured.

## First pass and limits

[The first live run](m2-v1/observation.md) admitted one ungrounded
preference for a front device on unlocated. Six other responses failed
semantic validation. Version 2 added a distinguishing location check
and explicit response inventories. All 27 records have matching family,
native order hash, evidence packet hash, knowledge, resource settings,
decision and validation identity across versions. The second run rejected
the unlocated reply for duplication. Separate negative controls prove
the preference check even when citations are complete.

Both passes used the same development families. The second pass followed
inspection of the first. They cannot estimate generalization, prove a
causal prompt effect, or justify enabling this model. Use the [reproduction
commands](../../docs/evaluation-protocol.md#m2-side-by-side-development-comparison)
with a fresh directory. Offline verification checks the recorded bytes,
stage controls and independent replay. Only a new live run measures
inference again.
