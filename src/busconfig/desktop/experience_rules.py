"""Translate reviewed spreadsheet or UI rows into the shared, typed rule evaluator."""

import re
from datetime import date, timedelta
from itertools import product

from busconfig.desktop.boundary import Fault
from busconfig.desktop.workbooks import EXPERIENCE, EXTENDED_EXPERIENCE
from busconfig.domain.contracts import (
    CandidateAction,
    Demand,
    Dependency,
    Exclusion,
    Note,
    ResolvedFact,
    SelectionInput,
    ValueState,
    XlsxLocator,
)
from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.rule_contracts import (
    REVIEWED_PROFILE,
    Comparison,
    CompiledRule,
    FactSet,
    RuleSet,
    effect_functions,
)
from busconfig.knowledge.rules import evaluate_rules, known_rule_conflicts
from busconfig.knowledge.schedule_rules import (
    Derivation,
    ScheduleTrigger,
    Term,
    compile_conditions,
)
from busconfig.orders.templates import parse_clause
from busconfig.validation.schedule_rules import Reading, evaluate

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
PREDICATE = re.compile(r"(F-[A-Z0-9][A-Z0-9_-]*)\.([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*(\S+)")
TYPES = {"BOOLEAN": "BOOLEAN", "INTEGER": "INTEGER", "STRING_ID": "STRING"}


def normalize(rows):
    if not 1 <= len(rows) <= 500:
        raise Fault("ROW_COUNT")
    result = []
    extended = any("反例" in row for row in rows)
    columns = EXTENDED_EXPERIENCE if extended else EXPERIENCE
    for n, row in enumerate(rows, 3):
        if extended:
            row = {"反例": None} | row
        if set(row) != set(columns):
            raise Fault(f"EXPERIENCE_COLUMNS_{n}")
        fields = {}
        for c, key in enumerate(columns):
            text = row[key]
            if (text is None or not text.strip()) and c not in (6, 7, 8, 13, 14):
                raise Fault(f"REQUIRED_{chr(65 + c)}{n}")
            fields[key] = text if text and text.strip() else None
        result.append(fields)
    return result


def parse_date(value, cell):
    try:
        when = date.fromisoformat(value)
        if when.isoformat() != value:
            raise ValueError
        return when
    except (ValueError, TypeError) as exc:
        raise Fault("INVALID_DATE_" + cell) from exc


def action(row, n, owners, *, scoped):
    effect, target = row["作用"], row["目标功能"]
    choice, parent = row["目标版本"], row["前提版本"]
    if target not in owners.values():
        raise Fault(f"UNKNOWN_TARGET_F{n}")
    if scoped and not choice and not parent:
        if effect == "推导":
            return Derivation(type="DERIVE_FACT", function_id=target)
        if effect == "提示":
            return Note(type="EVIDENCE_HINT", text=row["依据"])
    if effect == "要求" and not choice and not parent:
        return Demand(type="REQUIRE_FUNCTION", function_id=target)
    if not choice or owners.get(choice) != target:
        raise Fault(f"UNKNOWN_REVISION_G{n}")
    if effect == "禁止" and not parent:
        return CandidateAction(type="FORBID_CONFIG", function_id=target, config_revision_id=choice)
    if effect not in ("依赖", "互斥"):
        raise Fault(f"UNSUPPORTED_EFFECT_E{n}")
    if parent not in owners or owners[parent] == target:
        raise Fault(f"INVALID_PARENT_H{n}")
    first = SelectionInput(function_id=owners[parent], config_revision_id=parent)
    if effect == "依赖":
        return Dependency(
            type="REQUIRE_DEPENDENCY", parent=first, function_id=target, allowed_configs=(choice,)
        )
    return Exclusion(
        type="EXCLUDE_PAIR",
        left=first,
        right=SelectionInput(function_id=target, config_revision_id=choice),
    )


def _predicate(row, n, paths, details):
    match = PREDICATE.fullmatch(row["触发证据"])
    if not match:
        raise Fault(f"UNSUPPORTED_PREDICATE_D{n}")
    owner, prop, literal = match.groups()
    clause = parse_clause(f"设置 {prop} = {literal}", frozenset())
    path = f"{owner}.{prop}"
    if (
        path not in paths
        or not clause
        or clause.kind != "FACT"
        or clause.value in ("UNKNOWN", "NOT_APPLICABLE")
        or not any(
            r["function"] == owner
            and canonical_hash(r["fields"].get(prop)) == canonical_hash(clause.value)
            for r in details["rows"]
        )
    ):
        raise Fault(f"UNREGISTERED_FACT_D{n}")
    return Comparison(op="eq", path=path, value=clause.value)


def _schedule_trigger(row, n, details):
    owner, sep, expression = row["触发证据"].partition(":")
    if not sep or owner not in details["types"]:
        raise Fault(f"UNREGISTERED_FACT_D{n}")
    if not row["例外"]:
        raise Fault(f"EXCEPTION_I{n}")
    if not row.get("反例"):
        raise Fault(f"COUNTEREXAMPLE_O{n}")
    try:
        return ScheduleTrigger(
            owner=owner,
            target=row["目标功能"],
            when=tuple(Term.read(text) for text in expression.split("&")),
            unless=None if row["例外"] == "无" else Term.read(row["例外"]),
            counterexample=Term.read(row["反例"]),
        )
    except ValueError as exc:
        raise Fault(f"INVALID_SCHEDULE_RULE_D{n}") from exc


def _counterexample(row, n, paths, details, condition):
    if not row.get("反例"):
        # Allow a multi-row legacy workbook to be filled in one row at a time.
        # The reviewed publication test rejects every missing example.
        return None
    try:
        other = _predicate({"触发证据": row["反例"]}, n, paths, details)
    except Fault as exc:
        raise Fault("INVALID_COUNTEREXAMPLE") from exc
    if other.path != condition.path or other.value == condition.value:
        raise Fault("INVALID_COUNTEREXAMPLE")
    return other


def _opposes(value, expected):
    # Treat an unspecified library field as unresolved. Preserve zero versus false.
    return value not in (None, "UNKNOWN") and (
        type(value) is not type(expected) or value != expected
    )


def _endpoints(action):
    if isinstance(action, Dependency):
        yield action.parent.config_revision_id, "PARENT_H"
        for key in action.allowed_configs:
            yield key, "TARGET_G"
    elif isinstance(action, Exclusion):
        yield action.left.config_revision_id, "PARENT_H"
        yield action.right.config_revision_id, "TARGET_G"


def _check_pair(rule, conditions, revisions, n):
    for config, code in _endpoints(rule.action):
        revision = revisions[config]
        fields = revision["fields"]
        if rule.schedule:
            if revision["function"] != rule.schedule.owner:
                continue
            compatible = conditions[rule.rule_revision_id].witness(fields) is not None
        else:
            owner, prop = rule.condition.path.rsplit(".", 1)
            if revision["function"] != owner:
                continue
            compatible = not _opposes(fields.get(prop), rule.condition.value)
        if not compatible:
            raise Fault(f"INCOMPATIBLE_{code}{n}")


def compile_rows(rows, doc, details, reviewer):
    revisions = {r["choice"]: r for r in details["rows"]}
    owners = {key: r["function"] for key, r in revisions.items()}
    paths = {
        f"{function}.{key}": TYPES[kind]
        for function, fields in details["types"].items()
        for key, kind in fields.items()
    }
    rules, seen = [], set()
    for n, row in enumerate(rows, 3):
        ident, version = row["编号"], row["版本"]
        revision = ident + "." + version
        if not ID.fullmatch(ident) or not ID.fullmatch(version) or revision in seen:
            raise Fault(f"RULE_ID_A{n}")
        seen.add(revision)
        if row["范围"] != details["scope"]:
            raise Fault(f"INVALID_SCOPE_C{n}")
        trigger = None
        priority = "HARD"
        if doc.layout_profile == REVIEWED_PROFILE and re.match(
            r"F-[A-Z0-9][A-Z0-9_-]*:", row["触发证据"]
        ):
            trigger = _schedule_trigger(row, n, details)
            path = f"check/{revision}"
            paths[path] = "BOOLEAN"
            condition = Comparison(op="eq", path=path, value=True)
            priority = {"推导": "DERIVATION", "提示": "HINT"}.get(row["作用"], "HARD")
        else:
            condition = _predicate(row, n, paths, details)
        if row["证据缺失"] != ("阻断" if priority == "HARD" else "待核"):
            raise Fault(f"INVALID_MISSING_POLICY_J{n}")
        start = parse_date(row["生效日期"], f"M{n}")
        end = parse_date(row["截止日期"], f"N{n}") if row["截止日期"] else None
        if end and end < start:
            raise Fault(f"INVALID_DATE_N{n}")
        columns = "ABCDEFGHIJKLMNO" if doc.layout_profile == REVIEWED_PROFILE else "ABCDEFGHIJKLMN"
        locator = XlsxLocator(sheet="经验", cells=tuple(f"{c}{n}" for c in columns))
        exceptions = tuple(row["例外"].split(",")) if row["例外"] and not trigger else ()
        if len(exceptions) != len(set(exceptions)):
            raise Fault(f"EXCEPTION_I{n}")
        effect = action(row, n, owners, scoped=trigger is not None)
        rules.append(
            CompiledRule(
                rule_id=ident,
                revision=version,
                rule_revision_id=revision,
                scope=row["范围"],
                effective_from=start,
                effective_through=end,
                condition=condition,
                schedule=trigger,
                counterexample=None
                if trigger
                else _counterexample(row, n, paths, details, condition),
                action=effect,
                priority_category=priority,
                exceptions=exceptions,
                source_ref=f"经验!A{n}:{columns[-1]}{n}",
                basis=row["依据"],
                owner=row["作者"],
                review_state="CONFIRMED",
                reviewer=reviewer,
                locator=locator,
                source_block_id=source_block_id(doc, locator),
            )
        )
    try:
        result = RuleSet(
            source=doc,
            fact_paths=paths,
            config_owners=owners,
            function_ids=tuple(sorted(set(owners.values()))),
            rules=tuple(rules),
        )
    except ValueError as exc:
        # Do not include any untrusted cell content in diagnostics.
        raise Fault("INVALID_RULE_SET") from exc
    if doc.layout_profile == REVIEWED_PROFILE:
        # Resolve even forward references before checking either fixed endpoint.
        conditions = compile_conditions(result.rules)
        for n, rule in enumerate(rules, 3):
            _check_pair(rule, conditions, revisions, n)
    return result


def assess(operands, scope, when, choices, rules):
    facts = tuple(
        ResolvedFact(
            fact_id=f"TEST-FACT-{i}",
            order_snapshot_id="EXPERIENCE-TEST",
            subject_id=scope,
            property=path,
            value_state=ValueState.KNOWN,
            value=value,
            assertion_ids=(f"TEST-ASSERTION-{i}",),
            resolution_method="CONTRACT",
            review_state="CONFIRMED",
        )
        for i, (path, value) in enumerate(sorted(operands.items()))
    )
    evidence = FactSet(order_snapshot_id="EXPERIENCE-TEST", scope=scope, as_of=when, facts=facts)
    return evaluate_rules(evidence, rules, choices)


def witness(rule, value, when, choices, rules):
    operands = {rule.condition.path: value} if value is not None else {}
    return assess(operands, rule.scope, when, choices, rules)


MAX_WITNESSES = 4096


def groups(active):
    """Only obligations connected by a function can restrict each other's domains."""
    components = []
    for rule in active:
        owners = effect_functions(rule.action)
        if isinstance(rule.action, Dependency):
            owners.add(rule.action.parent.function_id)
        group = [rule]
        others = []
        for keys, members in components:
            if owners & keys:
                owners.update(keys)
                group.extend(members)
            else:
                others.append((keys, members))
        components = [*others, (owners, group)]
    return components


def combinations(domains):
    # Omission represents missing evidence, distinct from a known non-match.
    keys = sorted(domains)
    for values in product(*[(None, *sorted(domains[key])) for key in keys]):
        yield {k: v for k, v in zip(keys, values, strict=True) if v is not None}


def assignment(operands, scope, day, chosen, rules, owners, choices, tested):
    """Try an entire branch, activating dependencies as more choices are fixed."""
    # Explicit iterators avoid recursion and materializing the Cartesian product.
    pending = [iter([chosen])]
    while pending:
        branch = next(pending[-1], None)
        if branch is None:
            pending.pop()
            continue
        if tested >= MAX_WITNESSES:
            return tested, None
        tested += 1
        result = assess(operands, scope, day, branch, rules)
        required = owners & {
            e.action.function_id
            for e in result.effects
            if isinstance(e.action, (Demand, Dependency))
        }
        conflicts = {
            i.resolution_target
            for i in result.issues
            if i.code == "DEPENDENCY_CONFLICT" and i.resolution_target in owners
        }
        if conflicts:
            if branch is chosen and not conflicts & required:
                # No active demand forces this prohibited hypothetical parent.
                return tested, True
            continue
        remaining = required - branch.keys()
        if not remaining:
            return tested, True
        owner = min(remaining, key=lambda f: (len(choices[f]), f))
        pending.append(extend(branch, owner, choices[owner]))
    return tested, False


def extend(branch, owner, choices):
    for choice in choices:
        yield branch | {owner: choice}


def _exception_values(rules, details):
    if rules.source.layout_profile != REVIEWED_PROFILE:
        return {}
    values = {r.condition.path: set() for r in rules.rules if r.exceptions}
    if values:
        for row in details["rows"]:
            for key, value in row["fields"].items():
                path = f"{row['function']}.{key}"
                if path in values and value not in ("UNKNOWN", "NOT_APPLICABLE"):
                    values[path].add(value)
    return values


def _nonmatches(path, triggers, registered, rules):
    """Cover known non-matches separately from a missing exception operand."""
    if path not in registered:  # v1 receipts did not test this case.
        return set()
    alternatives = registered[path] - triggers
    kind = rules.fact_paths[path]
    if alternatives or kind == "BOOLEAN":
        return alternatives
    # Equality triggers can exhaust the library without covering the order's
    # string or integer domain. One other typed value represents the rest.
    for i in range(len(triggers) + 1):
        value = i if kind == "INTEGER" else f"other_{i}"
        if value not in triggers:
            return {value}


def _positive_inputs(rule, rules, registered, revisions, when):
    """Prefer reviewed counterexamples that exclude all applicable exceptions."""
    inputs, excluded = {}, {}
    for other in rules.rules:
        if (
            rule.rule_revision_id in other.exceptions
            and other.effective_from <= when <= (other.effective_through or date.max)
            and other.counterexample
        ):
            path = other.condition.path
            inputs.setdefault(path, other.counterexample.value)
            excluded.setdefault(path, set()).add(other.condition.value)
    for path, triggers in excluded.items():
        if inputs[path] in triggers:
            alternatives = _nonmatches(path, triggers, registered, rules)
            if alternatives:
                inputs[path] = min(alternatives)
    # Do not invent an alternate fact for a pinned endpoint merely to
    # avoid an exception. The positive receipt may show a suppressed rule.
    for config, _ in _endpoints(rule.action):
        row = revisions[config]
        for prop, value in row["fields"].items():
            path = f"{row['function']}.{prop}"
            if path in inputs and value != "UNKNOWN":
                if value == "NOT_APPLICABLE":
                    inputs.pop(path)
                else:
                    inputs[path] = value
    return inputs | {rule.condition.path: rule.condition.value}


def _compatible(choices, operands, revisions, schedules):
    """Refute a hypothetical parent or alternative only on explicit disagreement."""
    if not revisions:
        return choices
    possible = choices.copy()
    for path, value in operands.items():
        if path in schedules:
            owner, allowed = schedules[path]
            if value is True and owner in possible:
                possible[owner] = [key for key in possible[owner] if key in allowed]
            continue
        owner, _, prop = path.rpartition(".")
        if owner in possible:
            possible[owner] = [
                key
                for key in possible[owner]
                if not _opposes(revisions[key]["fields"].get(prop), value)
            ]
    return possible


def interactions(rules, registered, revisions, schedules):
    boundaries = {r.effective_from for r in rules.rules}
    boundaries.update(
        r.effective_through + timedelta(days=1)
        for r in rules.rules
        if r.effective_through and r.effective_through < date.max
    )
    choices = {}
    for key, owner in sorted(rules.config_owners.items()):
        choices.setdefault(owner, []).append(key)
    tested = 0
    checked = set()
    for day in sorted(boundaries):
        active = [
            r
            for r in rules.rules
            if r.priority_category == "HARD"
            and r.effective_from <= day <= (r.effective_through or date.max)
        ]
        for owners, group in groups(active):
            if not any(isinstance(r.action, (Demand, Dependency)) for r in group):
                continue
            if len(group) == 1:
                only = group[0]
                if not only.schedule or only.schedule.owner not in owners:
                    continue
            signature = frozenset(r.rule_revision_id for r in group)
            if signature in checked:
                continue
            checked.add(signature)
            paths, parents = {}, {}
            for rule in group:
                condition = rule.condition
                paths.setdefault(condition.path, set()).add(condition.value)
                if isinstance(rule.action, Dependency):
                    p = rule.action.parent
                    parents.setdefault(p.function_id, set()).add(p.config_revision_id)
            for path in {r.condition.path for r in group if r.exceptions}:
                alternatives = _nonmatches(path, paths[path], registered, rules)
                if path.rpartition(".")[0] in owners:
                    # Two non-matches can allow different target or parent revisions.
                    paths[path].update(alternatives)
                elif alternatives:
                    paths[path].add(min(alternatives))
            for operands in combinations(paths):
                possible = _compatible(choices, operands, revisions, schedules)
                for chosen in combinations(_compatible(parents, operands, revisions, schedules)):
                    tested, feasible = assignment(
                        operands, group[0].scope, day, chosen, rules, owners, possible, tested
                    )
                    if feasible is None:
                        return tested, ["INTERACTION_LIMIT"]
                    if not feasible:
                        return tested, [f"DEPENDENCY_CONFLICT/{min(owners)}/{day}"]
    return tested, []


def native_cases(rule, condition, positive):
    """Exercise the same per-row predicate as the runtime, including a supplied counterexample."""
    negative = rule.schedule.counterexample
    counter = positive | {negative.path: negative.value}
    missing = positive.copy()
    del missing[negative.path]
    cases = [
        ("positive", [positive], "TRUE"),
        ("counterexample", [counter], "FALSE"),
        ("missing", [missing], "UNKNOWN"),
        ("second_device", [counter, positive], "TRUE"),
    ]
    if len(condition.when) > 1:
        other = next(k for k in condition.when if k != negative.path)
        cases.append(("split_device", [counter, positive | {other: None}], "UNKNOWN"))
    for key, excluded in condition.unless.items():
        cases.extend(
            [
                ("exception/" + key, [positive | {key: excluded}], "EXCEPTED"),
                ("unknown_exception/" + key, [positive | {key: None}], "UNKNOWN"),
            ]
        )
    for case, examples, expected in cases:
        devices = {
            str(i): {
                role: [Reading(role, {k: v for k, v in values.items() if k.startswith(role + ".")})]
                for role in condition.roles
            }
            for i, values in enumerate(examples)
        }
        actual, _ = evaluate(condition, devices)
        value = None if actual == "UNKNOWN" else actual == "TRUE"
        yield case, value, expected, actual, examples
    yield "regression", True, None, None, []


def _schedule_cases(rules, conditions, revisions):
    schedules, examples_by_rule = {}, {}
    for rule in rules.rules:
        if not rule.schedule:
            continue
        key, owner = rule.rule_revision_id, rule.schedule.owner
        condition = conditions[key]
        # A true check stands for the expanded native conjunction, not an
        # independent boolean that could admit a contradictory version.
        witnesses = {
            config: example
            for config, row in revisions.items()
            if row["function"] == owner
            and (example := condition.witness(row["fields"])) is not None
        }
        schedules[rule.condition.path] = (owner, frozenset(witnesses))
        fixed = next((c for c, _ in _endpoints(rule.action) if c in witnesses), None)
        if not fixed and isinstance(rule.action, Demand) and rule.action.function_id == owner:
            fixed = min(witnesses, default=None)
        examples_by_rule[key] = witnesses[fixed] if fixed else condition.witness({})
    return schedules, examples_by_rule


def exercise(rules, details):
    """Evaluate all rows with their exact library, versions and competing rules."""
    failures = [i.code for i in known_rule_conflicts(rules)]
    registered = _exception_values(rules, details)
    reviewed = rules.source.layout_profile == REVIEWED_PROFILE
    revisions = {r["choice"]: r for r in details["rows"]} if reviewed else {}
    conditions = compile_conditions(rules.rules)
    schedules, examples_by_rule = _schedule_cases(rules, conditions, revisions)
    count, problems = interactions(rules, registered, revisions, schedules)
    failures.extend(problems)
    cases = []
    for rule in rules.rules:
        key = rule.rule_revision_id
        chosen = {}
        if isinstance(rule.action, Dependency):
            ref = rule.action.parent
            chosen[ref.function_id] = ref.config_revision_id
        positive = rule.condition.value
        if reviewed:
            negative = rule.counterexample.value if rule.counterexample else None
        elif isinstance(positive, bool):
            negative = not positive
        elif isinstance(positive, int):
            negative = positive + 1
        else:
            negative = positive + "-different"
        trials = (
            native_cases(rule, conditions[key], examples_by_rule[key])
            if rule.schedule
            else (
                ("positive", positive, "TRUE", "TRUE", None),
                ("counterexample", negative, "FALSE", "FALSE", None),
                ("missing", None, "UNKNOWN", "UNKNOWN", None),
                ("regression", positive, None, None, None),
            )
        )
        for case, value, expected, observed, examples in trials:
            when = rule.effective_from
            if case == "regression":
                when = when - timedelta(days=1) if when > date.min else when
            inputs = {rule.condition.path: value}
            if case == "regression" and when == rule.effective_from:
                inputs = {}
                result = assess(inputs, rule.scope + "-other", when, chosen, rules)
            elif reviewed and case == "positive":
                inputs = _positive_inputs(rule, rules, registered, revisions, when)
                result = assess(inputs, rule.scope, when, chosen, rules)
            else:
                result = witness(rule, value, when, chosen, rules)
            actual = next((r.outcome for r in result.outcomes if r.rule_revision_id == key), None)
            fired = any(
                e.rule_revision_id == key and e.action == rule.action for e in result.effects
            )
            hard = rule.priority_category == "HARD"
            passed = observed == expected and actual == (
                "FALSE" if expected == "EXCEPTED" else expected
            )
            passed &= fired == (
                hard and expected == "TRUE" and key not in result.excepted_rule_revision_ids
            )
            if expected == "UNKNOWN":
                passed &= hard == any(
                    i.code == "UNKNOWN_REQUIRED_FIELD" and i.resolution_target == key
                    for i in result.issues
                )
            if (
                hard
                and case == "positive"
                and any(i.code == "DEPENDENCY_CONFLICT" for i in result.issues)
            ):
                passed = False
            if not passed:
                failures.append(f"{key}/{case}")
            receipt = {
                "rule": key,
                "case": case,
                "passed": passed,
                "result": canonical_hash(result),
            }
            if rule.schedule:
                receipt.update(inputs=examples, observed=observed, expected=expected)
            elif reviewed:
                receipt.update(inputs=[inputs], observed=actual, expected=expected)
            if reviewed and rule.priority_category == "HARD":
                applied = {e.rule_revision_id for e in result.effects}
                receipt.update(
                    applied=fired,
                    excepted_by=sorted(
                        r.rule_revision_id
                        for r in rules.rules
                        if key in r.exceptions and r.rule_revision_id in applied
                    )
                    if key in result.excepted_rule_revision_ids
                    else [],
                )
            cases.append(receipt)
    return {"cases": cases, "interactions": count, "failures": failures, "passed": not failures}
