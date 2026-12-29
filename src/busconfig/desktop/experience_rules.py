"""Translate reviewed spreadsheet or UI rows into the shared, typed rule evaluator."""

import re
from datetime import date, timedelta
from itertools import product

from busconfig.desktop.boundary import Fault
from busconfig.desktop.workbooks import EXPERIENCE
from busconfig.domain.contracts import (
    CandidateAction,
    Demand,
    Dependency,
    Exclusion,
    ResolvedFact,
    SelectionInput,
    ValueState,
    XlsxLocator,
)
from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.rule_contracts import (
    Comparison,
    CompiledRule,
    FactSet,
    RuleSet,
    effect_functions,
)
from busconfig.knowledge.rules import evaluate_rules, known_rule_conflicts
from busconfig.orders.templates import parse_clause

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
PREDICATE = re.compile(r"(F-[A-Z0-9][A-Z0-9_-]*)\.([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*(\S+)")
TYPES = {"BOOLEAN": "BOOLEAN", "INTEGER": "INTEGER", "STRING_ID": "STRING"}


def normalize(rows):
    if not 1 <= len(rows) <= 500:
        raise Fault("ROW_COUNT")
    result = []
    for n, row in enumerate(rows, 3):
        if set(row) != set(EXPERIENCE):
            raise Fault(f"EXPERIENCE_COLUMNS_{n}")
        fields = {}
        for c, key in enumerate(EXPERIENCE):
            text = row[key]
            if (text is None or not text.strip()) and c not in (6, 7, 8, 13):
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


def action(row, n, owners):
    effect, target = row["作用"], row["目标功能"]
    choice, parent = row["目标版本"], row["前提版本"]
    if target not in owners.values():
        raise Fault(f"UNKNOWN_TARGET_F{n}")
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


def compile_rows(rows, doc, details, reviewer):
    owners = {r["choice"]: r["function"] for r in details["rows"]}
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
        if row["证据缺失"] != "阻断":
            raise Fault(f"INVALID_MISSING_POLICY_J{n}")
        start = parse_date(row["生效日期"], f"M{n}")
        end = parse_date(row["截止日期"], f"N{n}") if row["截止日期"] else None
        if end and end < start:
            raise Fault(f"INVALID_DATE_N{n}")
        locator = XlsxLocator(sheet="经验", cells=tuple(f"{c}{n}" for c in "ABCDEFGHIJKLMN"))
        exceptions = tuple(row["例外"].split(",")) if row["例外"] else ()
        if len(exceptions) != len(set(exceptions)):
            raise Fault(f"EXCEPTION_I{n}")
        rules.append(
            CompiledRule(
                rule_id=ident,
                revision=version,
                rule_revision_id=revision,
                scope=row["范围"],
                effective_from=start,
                effective_through=end,
                condition=Comparison(op="eq", path=path, value=clause.value),
                action=action(row, n, owners),
                priority_category="HARD",
                exceptions=exceptions,
                source_ref=f"经验!A{n}:N{n}",
                basis=row["依据"],
                owner=row["作者"],
                review_state="CONFIRMED",
                reviewer=reviewer,
                locator=locator,
                source_block_id=source_block_id(doc, locator),
            )
        )
    try:
        return RuleSet(
            source=doc,
            fact_paths=paths,
            config_owners=owners,
            function_ids=tuple(sorted(set(owners.values()))),
            rules=tuple(rules),
        )
    except ValueError as exc:
        # Do not include any untrusted cell content in diagnostics.
        raise Fault("INVALID_RULE_SET") from exc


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
    # Omitting one path also exercises a non-firing exception. The evaluator
    # distinguishes a missing predicate from a contradictory hard obligation.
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


def interactions(rules):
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
            r for r in rules.rules if r.effective_from <= day <= (r.effective_through or date.max)
        ]
        for owners, group in groups(active):
            if len(group) < 2 or not any(isinstance(r.action, (Demand, Dependency)) for r in group):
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
            for operands in combinations(paths):
                for chosen in combinations(parents):
                    tested, feasible = assignment(
                        operands, group[0].scope, day, chosen, rules, owners, choices, tested
                    )
                    if feasible is None:
                        return tested, ["INTERACTION_LIMIT"]
                    if not feasible:
                        return tested, [f"DEPENDENCY_CONFLICT/{min(owners)}/{day}"]
    return tested, []


def exercise(rules):
    """Evaluate all rows with their exact library, versions and competing rules."""
    failures = [i.code for i in known_rule_conflicts(rules)]
    count, problems = interactions(rules)
    failures.extend(problems)
    cases = []
    for rule in rules.rules:
        key = rule.rule_revision_id
        chosen = {}
        if isinstance(rule.action, Dependency):
            ref = rule.action.parent
            chosen[ref.function_id] = ref.config_revision_id
        positive = rule.condition.value
        if isinstance(positive, bool):
            negative = not positive
        elif isinstance(positive, int):
            negative = positive + 1
        else:
            negative = positive + "-different"
        for case, value, expected in (
            ("positive", positive, "TRUE"),
            ("counterexample", negative, "FALSE"),
            ("missing", None, "UNKNOWN"),
            ("regression", positive, None),
        ):
            when = rule.effective_from
            if case == "regression":
                when = when - timedelta(days=1) if when > date.min else when
            if case == "regression" and when == rule.effective_from:
                result = assess({}, rule.scope + "-other", when, chosen, rules)
            else:
                result = witness(rule, value, when, chosen, rules)
            actual = next((r.outcome for r in result.outcomes if r.rule_revision_id == key), None)
            fired = any(
                e.rule_revision_id == key and e.action == rule.action for e in result.effects
            )
            passed = actual == expected and fired == (
                expected == "TRUE" and key not in result.excepted_rule_revision_ids
            )
            if case == "missing":
                passed &= any(
                    i.code == "UNKNOWN_REQUIRED_FIELD" and i.resolution_target == key
                    for i in result.issues
                )
            if case == "positive" and any(i.code == "DEPENDENCY_CONFLICT" for i in result.issues):
                passed = False
            if not passed:
                failures.append(f"{key}/{case}")
            cases.append(
                {"rule": key, "case": case, "passed": passed, "result": canonical_hash(result)}
            )
    return {"cases": cases, "interactions": count, "failures": failures, "passed": not failures}
