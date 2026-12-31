"""Verify published predicates on current native rows, before any branch selection."""

from collections import defaultdict
from dataclasses import dataclass, replace

from busconfig.domain.contracts import CURRENT_SCHEDULE_READING, Demand, ResolvedFact, ValueState
from busconfig.domain.order_sources import CUSTOM_LINK_POLICY, order_id
from busconfig.domain.schedule_facts import event_key, prohibition_target
from busconfig.knowledge.schedule_rules import (
    UNITS,
    Derivation,
    compile_conditions,
    inactive,
    supported,
)
from busconfig.orders.templates import single_demand


@dataclass(frozen=True)
class Reading:
    scope: str
    values: dict
    assertions: tuple[str, ...] = ()
    disputed: bool = False
    opposed: bool = False


def _row(condition, role, reading):
    if reading.disputed:
        return "UNKNOWN"
    missing = False
    for path, requested in condition.when.items():
        if not path.startswith(role + "."):
            continue
        value = reading.values.get(path)
        if not supported(path, value):
            missing = True
        elif value != requested:
            return "FALSE"
    for path, excluded in condition.unless.items():
        if not path.startswith(role + "."):
            continue
        value = reading.values.get(path)
        if not supported(path, value):
            missing = True
        elif value == excluded:
            return "EXCEPTED"
    # An unavailable branch cannot become a witness by answering a
    # different field. A disputed branch was already withheld above.
    if reading.opposed or any(inactive(k, v) for k, v in reading.values.items()):
        return "FALSE"
    return "UNKNOWN" if missing else "TRUE"


def _fitment(rows):
    """An explicitly absent device cannot prove an endpoint on another sheet."""
    states = set()
    for row in rows:
        selected = row.values.get("vehicle.option_selected")
        count = row.values.get("vehicle.count")
        if row.disputed:
            states.add("UNKNOWN")
        elif row.opposed or selected is False or count == 0:
            states.add("FALSE")
        elif selected is True and supported("vehicle.count", count):
            states.add("TRUE")
        else:
            states.add("UNKNOWN")
    return next(iter(states)) if len(states) == 1 else "UNKNOWN"


def _single_sheet(roles, devices):
    """The owner's only evidence is the same non-vehicle sheet used by the trigger."""
    if len(roles) != 1 or roles[0] == "vehicle":
        return False
    [role] = roles
    return all(
        device.keys() == {role} and not any(r.disputed or r.opposed for r in device[role])
        for device in devices
    )


def _any(states):
    # A matching branch must itself supply all the evidence, including
    # exclusion of any exception. An absent device or role is unknown.
    return next((s for s in ("TRUE", "UNKNOWN", "EXCEPTED", "FALSE") if s in states), "UNKNOWN")


def _required_roles(condition, device):
    # Even when the predicate reads another sheet, a recorded physical
    # role needs an available branch on this device.
    roles = condition.roles
    roles.extend(role for role in ("pins", "switches") if role in device and role not in roles)
    return roles


def evaluate(condition, devices, *, excepted=None):
    """One row per role on the same device, with optional exception witnesses.

    Keep rows only when both their role and device were excluded by an
    exception. The caller checks the overall outcome before displaying them.
    """
    cases = {}
    for subject, device in devices.items():
        states, witnesses, exceptions = [], [], []
        if vehicle := device.get("vehicle"):
            states.append(_fitment(vehicle))
            if "vehicle" not in condition.roles:
                witnesses.extend(vehicle)
        for role in _required_roles(condition, device):
            by_value = defaultdict(list)
            for row in device.get(role, ()):
                by_value[_row(condition, role, row)].append(row)
            outcome = _any(by_value)
            states.append(outcome)
            if outcome == "EXCEPTED":
                exceptions.extend((role, row) for row in by_value[outcome])
            witnesses.extend(by_value[outcome] if outcome == "TRUE" else device.get(role, ()))
        state = next(s for s in ("FALSE", "EXCEPTED", "UNKNOWN", "TRUE") if s in states)
        if state == "EXCEPTED" and excepted is not None:
            excepted.extend(exceptions)
        cases[subject] = state, tuple(witnesses)
    return _any({s for s, _ in cases.values()}), cases


def _devices(index, reviewed, concerns):
    order = index.order
    devices = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    disputed = {a.function_id for a in order.root_demands if a.resolution == "CONFLICT"}
    for row in index.effective_schedule_rows.values():
        subject = index.subject(row.subject)
        owner = index.functions.get(subject)
        if not owner:
            continue
        opposed, missing = row.concerns(for_rule=True)
        concerns.update(a.assertion_id for a in (*opposed, *missing))
        values, refs = {}, set()
        for key, cell in row.cells.items():
            if key == "要求":
                continue
            refs.add(cell.assertion_id)
            path = f"{row.role}.{key}"
            if path in UNITS:
                block = index.blocks[cell.source_block_ids[0]]
                if UNITS[path] != block.formatting.get("unit"):
                    continue
            if key in row.withheld:
                continue
            if key in row.reviewed:
                reviewed[cell.assertion_id] = row.reviewed[key]
            if cell.value_state == ValueState.KNOWN or key in row.reviewed:
                value = row.value(key)
                values[path] = event_key(value) if path == "logic.event" else value
        blocked = (
            bool(missing)
            # Intake withholds the requirement assertion on unresolved rows.
            or "要求" not in row.cells
            or (row.role == "logic" and row.missing_exception)
            or owner in disputed
            or subject in index.uncertain
            or row.subject in index.uncertain
            or row.subject in index.disputed_rows
            or bool(refs & index.conflict_evidence)
            or bool(refs & index.unverified_evidence)
            or row.value("Item") != owner
            or not row.value("Component ID")
            or any(k not in row.cells for k in row.context)
        )
        devices[owner][subject][row.role].append(
            Reading(row.scope, values, tuple(sorted(refs)), blocked, bool(opposed))
        )
    return devices


def _prohibited_owner(index, rules):
    """A disputed demand is not a physical observation. Check the full conflict
    before using any of this owner's rows as counterevidence only.
    """
    order = index.order
    if (
        order.context.schedule.version != CURRENT_SCHEDULE_READING
        or order.context.review
        or order.residual_demands
        or len(order.issues) != 1
    ):
        return None
    [issue] = order.issues
    owner = issue.resolution_target
    if issue.code != "SOURCE_CONFLICT" or not any(
        a.function_id == owner and a.resolution == "CONFLICT" for a in order.root_demands
    ):
        return None
    # This proof can only withhold a single additive obligation. Never
    # release a ban, dependency or exclusion while its owner is disputed.
    hard = [
        r
        for r in rules.rules
        if r.priority_category == "HARD"
        and r.in_scope(order.context.rule_scope, order.context.rule_as_of)
    ]
    if (
        len(hard) != 1
        or not isinstance(hard[0].action, Demand)
        or not hard[0].schedule
        or hard[0].schedule.owner != owner
    ):
        return None
    source = index.schedule_facts
    allowed, bans = set(), []
    for row in source.rows.values():
        if index.functions.get(index.subject(row.subject)) != owner:
            continue
        opposed, missing = source.concerns[row.subject]
        if (
            missing
            or row.value("Item") != owner
            or any(k not in row.cells for k in row.context)
            or any(row.value(k) is None for k in row.context if k != "qualification")
            or (row.role == "logic" and row.missing_exception)
            or not single_demand(row.value("要求"), owner, source.reserved)
        ):
            return None
        bans.extend(opposed)
        allowed.update(row.evidence((*opposed, *row.settings)))
        for clause in row.demands:
            allowed.update((clause.clause_id, clause.source_span.block_id, *clause.assertion_ids))
    if (
        len(bans) != 1
        or not prohibition_target(bans[0].property, bans[0].value)
        or bans[0].assertion_id not in issue.evidence_ids
        or not allowed.issuperset(issue.evidence_ids)
    ):
        return None
    return owner


def _readable_operand(condition, path, row):
    value = row.values.get(path)
    if supported(path, value):
        return True
    # A ban on the very action being tested is counterevidence only.
    # It supplies neither another action nor an answer to an exception.
    return (
        path == "logic.action"
        and path in condition.when
        and row.opposed
        and prohibition_target("action", value) == condition.when[path]
    )


def _negative_outcome(condition, devices, excepted):
    """Recheck a disputed owner's complete rows solely to rule out a trigger."""
    opposed = False
    checked = {}
    for subject, device in devices.items():
        roles = _required_roles(condition, device)
        if not all(device.get(role) for role in roles):
            return "UNKNOWN"
        if any(row.opposed for role in roles for row in device[role]):
            opposed = True
        for path in condition.when.keys() | condition.unless.keys():
            if not all(_readable_operand(condition, path, r) for r in device[path.split(".")[0]]):
                return "UNKNOWN"
        checked[subject] = {
            role: [replace(r, disputed=False) for r in device[role]] for role in roles
        }
    if not opposed:
        return "UNKNOWN"
    # Use the same per-device alternatives and exception precedence as a
    # normal match. Never return a positive witness from a disputed owner.
    outcome, _ = evaluate(condition, checked, excepted=excepted)
    return outcome if outcome in {"FALSE", "EXCEPTED"} else "UNKNOWN"


def _exception_evidence(index, condition, excepted):
    # Use typed values from the same branches as the evaluator. An output
    # with an identical maintenance label cannot explain an input exception.
    for role, row in excepted:
        for ref in row.assertions:
            path = f"{role}.{index.assertions[ref].property}"
            if path in condition.unless and row.values.get(path) == condition.unless[path]:
                yield ref


class ScheduleProjection:
    """Rebuild derived facts and non-binding questions from the pinned order and release."""

    def __init__(self, index, rules):
        self.hints = defaultdict(dict)
        self.conditions = {}
        self.fitted = set()
        self.single_sheet = set()
        self.complete_roles = set()
        self.reviewed = {}
        self.concerns = set()
        self.exception_evidence = {}
        self.operands, self.parents, self.facts, self.outcomes = [], {}, {}, {}
        order = index.order
        context = order.context
        if (
            index.replay_issue
            or not context.schedule
            or context.link_policy != CUSTOM_LINK_POLICY
            or context.rule_as_of != context.schedule.as_of
        ):
            return
        devices = _devices(index, self.reviewed, self.concerns)
        prohibited = _prohibited_owner(index, rules)
        by_id = {r.rule_revision_id: r for r in rules.rules}
        self.conditions = compile_conditions(rules.rules)
        for key, condition in self.conditions.items():
            rule = by_id[key]
            if not rule.in_scope(context.rule_scope, context.rule_as_of):
                continue
            trigger = rule.schedule
            excepted = []
            outcome, cases = evaluate(condition, devices[trigger.owner], excepted=excepted)
            if outcome == "UNKNOWN" and trigger.owner == prohibited:
                outcome = _negative_outcome(condition, devices[trigger.owner], excepted)
            if outcome == "EXCEPTED":
                self.exception_evidence[key] = set(_exception_evidence(index, condition, excepted))
            self.outcomes[key] = outcome
            if outcome == "UNKNOWN" and cases:
                participants = devices[trigger.owner].values()
                if all(_fitment(d.get("vehicle", ())) == "TRUE" for d in participants):
                    self.fitted.add(key)
                elif _single_sheet(condition.roles, participants):
                    self.single_sheet.add(key)
                if all(set(condition.roles) <= d.keys() for d in participants):
                    self.complete_roles.add(key)
            sources, parents = set(), {by_id[p].source_block_id for p in condition.parents}
            for subject, (state, readings) in sorted(cases.items()):
                if outcome == "TRUE" and state != "TRUE":
                    continue
                evidence = {ref for reading in readings for ref in reading.assertions}
                answers = {
                    self.reviewed[ref].resolution_method for ref in evidence if ref in self.reviewed
                }
                parents.update(answers)
                if state == "TRUE":
                    for parent in condition.parents:
                        proof = self.facts[parent, subject]
                        parents.add(proof.fact_id)
                        # A parent can have additional witnesses rejected by
                        # this child's narrower predicate. Retain lineage by
                        # fact ID, and cite only this match's assertions.
                    if isinstance(rule.action, Derivation):
                        self.facts[key, subject] = ResolvedFact(
                            fact_id=order_id(
                                "DERIVED",
                                order.order_snapshot_id,
                                rule.source_block_id,
                                subject,
                                sorted(evidence),
                                *sorted(answers),
                            ),
                            order_snapshot_id=order.order_snapshot_id,
                            subject_id=subject,
                            property=f"derived.{key}",
                            value_state=ValueState.KNOWN,
                            value=True,
                            assertion_ids=tuple(sorted(evidence)),
                            resolution_method="SAME_DEVICE_MATCH_V1",
                            review_state="CONFIRMED",
                        )
                sources.update(evidence)
            if outcome == "TRUE" and rule.priority_category == "HINT":
                self.hints[trigger.target][key] = rule.action.text
            self.parents[key] = tuple(sorted(parents))
            # Unknown evidence does not generate a derived fact. The rule
            # evaluator receives a distinct, typed missing operand instead.
            known = outcome != "UNKNOWN"
            self.operands.append(
                ResolvedFact(
                    fact_id=order_id(
                        "SCHEDULE-CHECK",
                        order.order_snapshot_id,
                        rule.source_block_id,
                        outcome,
                        sorted(sources),
                        sorted(parents),
                    ),
                    order_snapshot_id=order.order_snapshot_id,
                    subject_id=context.rule_scope,
                    property=rule.condition.path,
                    value_state=ValueState.KNOWN if known else ValueState.MISSING,
                    value=(outcome == "TRUE") if known else None,
                    assertion_ids=tuple(sorted(sources)),
                    resolution_method="SAME_DEVICE_MATCH_V1",
                    review_state="CONFIRMED",
                )
            )
