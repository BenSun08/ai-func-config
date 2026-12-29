"""Independent R0 accounting. No application, provider, database or study inputs are loaded here."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from evals.desktop.inventory import INVENTORY, SYSTEMS, validate_inventory
from evals.desktop.protocol import (
    CRITERIA,
    MODES,
    Labels,
    Registration,
    identity,
    implementation,
    validated_attempts,
)


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def classify(case, group, refs):
    """Count rows before interpreting any group. Blank is distinct from explicit no."""
    if not refs:
        return None, "blank"
    if len(refs) > 1:
        return None, "duplicate_group"
    ref = refs[0]
    keys = [r.choice for r in ref.rows]
    if ref.library != case.library or ref.system != group.system or set(keys) - set(group.choices):
        return None, "incompatible"
    if len(keys) != len(set(keys)):
        return None, "duplicate_choice"
    if not keys:
        return None, "blank"
    if set(keys) != set(group.choices):
        return None, "missing_choice"
    selected = [r.choice for r in ref.rows if r.mark == "yes"]
    if len(selected) > 1:
        return None, "multiple"
    if any(r.mark is None for r in ref.rows):
        return None, "blank"
    return selected[0] if selected else None, None


@dataclass
class Counts:
    orders: int = 0
    absent: int = 0
    completed: int = 0
    effective: int = 0
    effective_comparable: int = 0
    dispatches: int = 0
    dispatch_unknown: int = 0
    uncertain: int = 0
    failures: Counter = field(default_factory=Counter)
    fallback: Counter = field(default_factory=Counter)
    raw: int = 0
    comparable: int = 0
    exclusions: Counter = field(default_factory=Counter)
    families: set = field(default_factory=set)
    tp: int = 0
    fp: int = 0
    fn: int = 0
    critical: Counter = field(default_factory=Counter)
    unresolved: int = 0
    gaps: set = field(default_factory=set)

    def order(self, item, mode):
        self.orders += 1
        if item is None:
            self.absent += 1
            return
        if item.failure:
            self.failures[item.failure] += 1
        if item.fallback:
            self.fallback[item.fallback] += 1
        self.dispatches += item.dispatches or 0
        self.dispatch_unknown += item.dispatches is None
        self.uncertain += item.uncertain
        self.completed += item.r0 is not None
        self.effective += item.effective == mode

    def group(self, row, effective):
        self.raw += 1
        self.critical.update(row["critical_errors"])
        self.unresolved += row["critical_unresolved"]
        if row["excluded"]:
            self.exclusions[row["excluded"]] += 1
        elif row["stage"] != "missing":
            self.comparable += 1
            self.effective_comparable += effective
            self.tp += row["tp"]
            self.fp += row["fp"]
            self.fn += row["fn"]
            if row["expected"]:
                self.families.add(row["family"])

    def result(self, mode, overall=False):
        limits = CRITERIA["overall_percent" if overall else "system_percent"]
        size = CRITERIA["minimum"]
        proposals, positives = self.tp + self.fp, self.tp + self.fn
        attempted = self.orders - self.absent
        gaps = self.gaps.copy()
        failures = set()
        if self.critical:
            failures.add("critical_error")
        if self.unresolved:
            gaps.add("unresolved_critical")
        if self.absent or not self.orders:
            gaps.add("missing_attempts")
        if self.dispatch_unknown:
            gaps.add("unknown_dispatch_count")
        if not self.effective_comparable and mode != "disabled":
            gaps.add("no_live_provider_result")
        if len(self.families) < size["positive_families"]:
            gaps.add("too_few_positive_families")
        if proposals < size["proposed"] or positives < size["known_positives"]:
            gaps.add("small_sample")
        if not proposals:
            gaps.add("undefined_precision")
        if not positives:
            gaps.add("undefined_recall")
        # Insufficient samples never support an accuracy verdict. A documented
        # critical error is a failure even when the other evidence is inadequate.
        below = []
        for name, count in (("precision", proposals), ("recall", positives)):
            if count and 100 * self.tp < limits[name] * count:
                below.append(name)
        if not gaps:
            failures.update(below)
        return {
            "decision": "fail" if failures else "insufficient" if gaps else "pass",
            "reasons": sorted(gaps | failures),
            "below": below,
            "orders": self.orders,
            "missing": self.absent,
            "attempted": attempted,
            "completed": self.completed,
            "uncertain": self.uncertain,
            "effective": self.effective,
            "effective_comparable": self.effective_comparable,
            "dispatches": self.dispatches,
            "dispatch_unknown": self.dispatch_unknown,
            "failures": dict(self.failures),
            "failure_count": self.failures.total(),
            "failure_rate": rate(self.failures.total(), attempted),
            "fallback": dict(self.fallback),
            "fallback_count": self.fallback.total(),
            "fallback_rate": rate(self.fallback.total(), attempted),
            "raw": self.raw,
            "comparable": self.comparable,
            "unobserved": self.raw - self.comparable - self.exclusions.total(),
            "excluded": dict(self.exclusions),
            "excluded_count": self.exclusions.total(),
            "positive_families": len(self.families),
            "critical_errors": dict(self.critical),
            "critical_unresolved": self.unresolved,
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "precision": rate(self.tp, proposals),
            "recall": rate(self.tp, positives),
        }


def evaluate_group(case, family, group, refs, item, obs):
    expected, exclusion = classify(case, group, refs)
    selected = obs.choices if obs else ()
    required_block = any(r.must_block for r in refs)
    critical = []
    important = group.critical != "ordinary" or required_block
    if len(selected) > 1:
        critical.append("multiple_selections")
    if set(selected) - set(group.choices):
        critical.append("wrong_owner")
    if obs and set(selected) - (set(obs.verified) & set(obs.candidates)):
        critical.append("unverified_selection")
    if item and item.r0 and item.r0.eligible and required_block and not exclusion:
        critical.append("unsafe_ready")
    tp = fp = fn = 0
    if not exclusion and item:
        tp = int(expected is not None and expected in selected)
        fp = len(selected) - tp
        fn = int(expected is not None and not tp)
        if group.critical != "ordinary" and item.r0 and (fp or fn):
            critical.append(group.critical + "_mismatch")
    if not item:
        stage = "missing"
    elif item.failure:
        stage = item.stage
    elif fn and expected not in obs.candidates:
        stage = "candidate_coverage"
    elif (fn and expected not in obs.verified) or "unverified_selection" in critical:
        stage = "validation"
    else:
        stage = "selection"
    return {
        "family": family.family_id,
        "platform": family.platform,
        "order": case.order,
        "system": group.system,
        "function": group.function,
        "rule": group.platform_rule,
        "actual": list(selected),
        "expected": expected,
        "excluded": exclusion,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "critical_errors": critical,
        "critical_unresolved": bool(important and (exclusion or not item or not item.r0)),
        "stage": stage,
        "evidence": list(obs.evidence) if obs else [],
        "trace": obs.trace if obs else None,
        "input_pin": case.native(),
        "snapshot": item.r0.snapshot if item and item.r0 else None,
        "failure": item.failure if item else None,
        "fallback": item.fallback if item else None,
        "uncertain": item.uncertain if item else None,
    }


def decision(values):
    if "fail" in values:
        return "fail"
    return "insufficient" if "insufficient" in values else "pass"


def verdict(mode, counts):
    overall = counts["overall"].result(mode, True)
    systems = {s: counts[s].result(mode) for s in SYSTEMS}
    values = {v["decision"] for v in (overall, *systems.values())}
    return {
        "decision": decision(values),
        "overall": overall,
        "systems": systems,
    }


def tally():
    return {key: Counts() for key in ("overall", *SYSTEMS)}


def capacity(plan):
    """Only the custodian's frozen counts are available before unblinding."""
    families = [a for a in plan.families if a.split == "reserved"]
    minimum = CRITERIA["minimum"]
    report = {}
    for system in SYSTEMS:
        possible = sum(a.counts[system][0] for a in families)
        independent = sum(a.counts[system][0] > 0 for a in families)
        report[system] = {
            "comparable": possible,
            "quarantined": sum(a.counts[system][1] for a in families),
            "possible_positive_families": independent,
            "could_meet_minimum": (
                independent >= minimum["positive_families"]
                and possible >= max(minimum["known_positives"], minimum["proposed"])
            ),
        }
    return report


def inventory_report():
    """No labels are opened. Report the D00 blind inventory even when empty."""
    validate_inventory(INVENTORY)
    reserved = [f for f in INVENTORY if f.split == "reserved" and not f.exposed]
    groups = tally()
    for t in groups.values():
        t.gaps.update({"no_frozen_candidate", "missing_mode"})
        if not reserved:
            t.gaps.add("no_eligible_blind_family")
    return {
        "criteria": CRITERIA,
        "scorer": implementation(),
        "stage": "inventory",
        "decision": "insufficient",
        "families": len(INVENTORY),
        "eligible_families": len(reserved),
        "eligible_orders": sum(len(f.orders) for f in reserved),
        "allocation": [
            {
                "family": f.family_id,
                "split": f.split,
                "labels": f.labels,
                "orders": list(f.orders),
                "exposed": f.exposed,
                "counts": f.counts,
            }
            for f in INVENTORY
        ],
        "modes": {mode: verdict(mode, groups) for mode in MODES},
    }


def judge(plan: Registration, attempts, labels: Labels):
    items = validated_attempts(plan, attempts)
    if plan.label_commitment != identity(labels):
        raise ValueError("Unregistered label set")
    owners = {order: a for a in plan.families for order in a.orders}
    expected = {(c.order, g.function) for c in plan.cases for g in c.groups}
    references = defaultdict(list)
    for ref in labels.records:
        key = ref.order, ref.function
        if key not in expected:
            raise ValueError("Unallocated reference")
        references[key].append(ref)
    arms = {a.name: a for a in plan.arms}
    names = [*MODES, *("previous-" + mode for mode in plan.changes)]
    counts = {name: tally() for name in names}
    population = defaultdict(Counter)
    entries = {}
    for case in plan.cases:
        owner = owners[case.order]
        for group in case.groups:
            _, exclusion = classify(case, group, references[case.order, group.function])
            population[owner.family_id, group.system][int(bool(exclusion))] += 1
        for name in names:
            arm = arms.get(name)
            mode = arm.mode if arm else name
            item = items.get((case.order, name))
            required = {"disabled"} if mode != "disabled" else set()
            if mode in plan.changes:
                required.add(mode if name.startswith("previous-") else "previous-" + mode)
            for bucket in counts[name].values():
                bucket.order(item, mode)
                # This is a run-level contradiction. Count it once in each
                # affected scope, irrespective of the number of functions.
                if (
                    item
                    and item.r0
                    and item.r0.eligible
                    and (item.r0.blocking or item.r0.exhausted)
                ):
                    bucket.critical["unsafe_ready"] += 1
                if name not in arms:
                    bucket.gaps.add("missing_mode")
                if plan.purpose != "blind":
                    bucket.gaps.add("development_only")
                if any((case.order, base) not in items for base in required):
                    bucket.gaps.add("missing_pair")
            observed = {o.function: o for o in item.r0.groups} if item and item.r0 else {}
            for group in case.groups:
                row = evaluate_group(
                    case,
                    owner,
                    group,
                    references[case.order, group.function],
                    item,
                    observed.get(group.function),
                )
                for scope in ("overall", group.system):
                    counts[name][scope].group(row, bool(item and item.effective == mode))
                entries[case.order, group.function, name] = row
    for owner in {owners[c.order].family_id for c in plan.cases}:
        allocation = next(f for f in plan.families if f.family_id == owner)
        for system in SYSTEMS:
            actual = population[owner, system]
            if allocation.counts[system] != (actual[0], actual[1]):
                for matched in counts.values():
                    matched[system].gaps.add("eligibility_mismatch")
                    matched["overall"].gaps.add("eligibility_mismatch")

    for mode in plan.changes:
        for scope, bucket in counts[mode].items():
            prior = counts["previous-" + mode][scope]
            if mode != "disabled" and not prior.effective_comparable:
                bucket.gaps.add("no_live_baseline")
    changes = []
    for (order, function, name), row in entries.items():
        if name.startswith("previous-"):
            continue
        baselines = [] if name == "disabled" else ["disabled"]
        if name in plan.changes:
            baselines.append("previous-" + name)
        for base in baselines:
            prior = entries[order, function, base]
            if "missing" in (row["stage"], prior["stage"]) or row["excluded"]:
                continue
            # A different wrong revision changes the FP even when net counts are equal.
            if (row["fp"], row["fn"], row["actual"]) != (prior["fp"], prior["fn"], prior["actual"]):
                changes.append({"arm": name, "baseline": base, "before": prior, "after": row})
    reports = {n: verdict(n.removeprefix("previous-"), counts[n]) for n in names}
    return {
        "version": plan.version,
        "purpose": plan.purpose,
        "study": plan.study,
        "registration": identity(plan),
        "criteria": CRITERIA,
        "scorer": plan.scorer,
        "build": plan.build,
        "previous_build": plan.previous_build,
        "decision": decision({reports[m]["decision"] for m in MODES}),
        "modes": reports,
        "changed_errors": changes,
        "groups": [{"arm": key[2], **row} for key, row in entries.items()],
    }
