# First live development measurement

The code at `2fd23e9a236a731c18171f0159fdb3f528e4fe70` ran the
[predeclared comparison](../../../docs/model-endpoint.md#development-comparison-protocol-v1)
on the independent targets frozen at `5798ccc`. The [manifest](manifest.json),
[case ledger](records.json) and [summary](summary.json) are the unchanged
output originally written to `evals/reports/m2`. This directory keeps the
first pass distinct from the subsequent development iteration. Use that
commit for exact protocol v1 replay.

The disabled control supplied the correct local labels on 3/3 comparable
orders and offered no interpretation or link. The scripted arm supplied
the 3/3 candidate labels, 1/1 extraction and 1/1 link. Both withheld
suggestions on all 4 expected unresolved cases. Both had zero wrong
advisory labels. These are mechanical controls.

Qwen supplied 0/3 correct candidate comparisons, 0/1 targeted extractions
and 0/1 targeted links. On E01 and complete the citations failed. M39-r1
lacked complete coverage. Fit, vague and forward had duplicate proposals.
All seven dispatched requests completed with parseable JSON. Six replies
failed semantic checks. The only admitted proposal pointed to the front
device on unlocated, which has no distinguishing clue. Both devices
remained unresolved. This is one wrong suggestion, and withholding on 3/4
expected unresolved cases. M35-r1 had no retained candidate and the tail
packet exceeded its window before dispatch. Its full and split requests
measured 5,010 and 4,365 input tokens against a 2,048-token total cap.
All three modes preserved 9/9 final decisions with 0/8 incorrect eligibility
and the single eligible positive case. No approval was written.

Qwen consumed 12,242 prompt and 1,130 completion tokens across seven calls.
All reported prompt counts matched. E01 was the largest dispatched input
at 3,022 tokens plus a reserve of 512. It used 220 output tokens and
21.549 s of measured attempt time. No dispatched request truncated and
there were no retries. The HTTP arm took 103.339 s with M1 processing
included, compared with 5.771 s disabled and 5.949 s scripted. The live
server and comparison command had maximum RSS of 868,147,200 and
80,310,272 bytes respectively under macOS `/usr/bin/time -l`. These are
process measurements for this run, not per-request allocations. No paid
service was used. Electricity and human review effort were not measured.

Keep inference disabled by default. The concrete next check is whether
a proposed preference among competing devices has any distinguishing
evidence. The v1 wire format preserved all evidence without testing that
additional property.
