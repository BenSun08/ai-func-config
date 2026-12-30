"""Reviewed same-device predicates. No arbitrary text, selectors or executable expressions."""

import re
from dataclasses import dataclass
from datetime import date
from graphlib import CycleError, TopologicalSorter
from typing import Literal, Self

from pydantic import Field, model_validator

from busconfig.domain.contracts import DomainModel, FunctionId

# These fields use the calibrated reader's types and units. Do not accept raw
# order, customer, device, pin or revision identifiers as reusable predicates.
VALUES = {
    "vehicle.option_selected": (True, False),
    "pins.direction": ("输入", "输出", "双向"),
    "pins.polarity": ("高", "低"),
    "pins.multiplex": ("独占", "复用", "常用", "维护", "检修", "预留", "仅预留"),
    "switches.entry": ("总线", "硬线"),
    "switches.message_role": ("事件", "反馈", "标识"),
    "switches.enabled": (True, False),
    "logic.prior": ("静止", "运行"),
    "logic.event": ("首次按下", "再次按下", "按下", "松开", "上升沿", "下降沿"),
    "logic.guard": ("门关闭", "门打开", "维护", "检修"),
    "logic.action": ("提示", "闪烁", "报警", "点亮", "显示"),
    "logic.reset": ("开门", "关门", "松开"),
}
UNITS = {"vehicle.count": "件", "logic.window_ms": "ms"}
_REFERENCE = re.compile(r"derived\.([A-Za-z0-9_-]{1,64}\.[A-Za-z0-9_-]{1,64})")


def supported(path, value):
    if path in UNITS:
        return type(value) is int and 0 <= value <= 2**31 - 1
    return any(type(value) is type(v) and value == v for v in VALUES.get(path, ()))


def inactive(path, value):
    return (
        (path in {"vehicle.option_selected", "switches.enabled"} and value is False)
        or (path == "vehicle.count" and value == 0)
        or (path == "pins.multiplex" and value in {"仅预留", "预留"})
    )


class Term(DomainModel):
    path: str
    value: bool | int | str

    @property
    def reference(self):
        match = _REFERENCE.fullmatch(self.path)
        return match[1] if match else None

    @model_validator(mode="after")
    def registered(self) -> Self:
        if not (self.reference and self.value is True) and not supported(self.path, self.value):
            raise ValueError("Unregistered schedule operand")
        return self

    @classmethod
    def read(cls, text):
        path, _, literal = text.partition("=")
        path, literal = path.strip(), literal.strip()
        value = {"TRUE": True, "FALSE": False}.get(literal, literal)
        if unit := UNITS.get(path):
            if not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})" + unit, literal):
                raise ValueError("Expected integer and unit")
            value = int(literal.removesuffix(unit))
        return cls(path=path, value=value)

    def active_alternative(self):
        values = (0, 1, 2) if self.path in UNITS else VALUES[self.path]
        for value in values:
            if value != self.value and not inactive(self.path, value):
                return value
        raise ValueError("Exception rules out every active witness")


class ScheduleTrigger(DomainModel):
    owner: FunctionId
    target: FunctionId
    when: tuple[Term, ...] = Field(min_length=1, max_length=16)
    unless: Term | None
    counterexample: Term

    @model_validator(mode="after")
    def unambiguous(self) -> Self:
        if len({t.path for t in self.when}) != len(self.when):
            raise ValueError("Duplicate schedule operand")
        if self.counterexample.reference or (self.unless and self.unless.reference):
            raise ValueError("Counterexamples and exceptions need a native field")
        return self

    @property
    def parents(self):
        return tuple(t.reference for t in self.when if t.reference)


class Derivation(DomainModel):
    type: Literal["DERIVE_FACT"]
    function_id: FunctionId


@dataclass(frozen=True)
class Condition:
    when: dict
    unless: dict
    parents: tuple[str, ...]

    def witness(self, fields):
        """Supply active operands consistent with one revision of the trigger owner."""
        # Testing any field on the branch also tests its availability.
        if "switches" in self.roles:
            enabled = fields.get("enabled")
            if enabled not in (None, "UNKNOWN") and enabled is not True:
                return None
        if "pins" in self.roles and inactive("pins.multiplex", fields.get("multiplex")):
            return None
        operands = self.when.copy()
        for path, value in self.when.items():
            known = fields.get(path.split(".")[1])
            if known not in (None, "UNKNOWN") and (
                type(value) is not type(known) or known != value
            ):
                return None
        for path, excluded in self.unless.items():
            value = fields.get(path.split(".")[1])
            if value in (None, "UNKNOWN"):
                value = Term(path=path, value=excluded).active_alternative()
            if not supported(path, value) or value == excluded or inactive(path, value):
                return None
            operands[path] = value
        return operands

    @property
    def roles(self):
        return sorted({k.split(".")[0] for k in self.when})


def _acyclic(edges):
    try:
        return tuple(TopologicalSorter(edges).static_order())
    except CycleError as exc:
        raise ValueError("Circular engineering rule") from exc


def compile_conditions(rules):
    """Flatten reviewed ancestors so a consumer cannot join different branches.

    A reference names one immutable revision, active throughout its consumer's
    window. Only positive, same-device conjunctions may be inherited.
    """
    selected = {r.rule_revision_id: r for r in rules if r.schedule}
    order = _acyclic({k: r.schedule.parents for k, r in selected.items()})
    compiled = {}
    for key in order:
        if key not in selected:
            raise ValueError("Missing derivation")
        rule = selected[key]
        trigger = rule.schedule
        when = {t.path: t.value for t in trigger.when if not t.reference}
        unless = {trigger.unless.path: trigger.unless.value} if trigger.unless else {}
        parents = set()
        for parent in trigger.parents:
            source = selected[parent]
            if (
                not isinstance(source.action, Derivation)
                or source.scope != rule.scope
                or source.schedule.owner != trigger.owner
                or source.effective_from > rule.effective_from
                or (source.effective_through or date.max) < (rule.effective_through or date.max)
            ):
                raise ValueError("Unverified parent scope or date")
            expansion = compiled[parent]
            parents.update((parent, *expansion.parents))
            for target, source_terms in ((when, expansion.when), (unless, expansion.unless)):
                for path, value in source_terms.items():
                    if target.setdefault(path, value) != value:
                        raise ValueError("Inconsistent derived condition")
        if not when or when.keys() & unless.keys() or len(parents) > 16:
            raise ValueError("Invalid schedule expansion")
        condition = Condition(when, unless, tuple(sorted(parents)))
        if any(k.split(".")[0] not in condition.roles for k in unless):
            raise ValueError("Exception must concern a tested role")
        negative = trigger.counterexample
        if negative.path not in when or when[negative.path] == negative.value:
            raise ValueError("Counterexample must change a tested field")
        for path, excluded in condition.unless.items():
            Term(path=path, value=excluded).active_alternative()
        if any(inactive(k, v) for k, v in when.items()):
            raise ValueError("An inactive branch cannot be a positive witness")
        # An option-list entry alone cannot establish fitment.
        if "vehicle" in condition.roles and not (
            when.get("vehicle.option_selected") is True and when.get("vehicle.count", 0) > 0
        ):
            raise ValueError("Verify selection and positive count together")
        compiled[key] = condition
    return compiled


def validate_program(rules, functions):
    for r in rules:
        t = r.schedule
        if not t:
            continue
        if t.owner not in functions or t.target not in functions or r.exceptions:
            raise ValueError("Only bound schedule owners and field exceptions are supported")
        if isinstance(r.action, Derivation) and t.owner != t.target:
            raise ValueError("A derivation cannot change device owner")
    compile_conditions(rules)
