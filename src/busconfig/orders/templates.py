"""Versioned full-clause grammar for synthetic controlled order language."""

import json
import math
import re
from dataclasses import dataclass
from typing import Literal

from busconfig.domain.contracts import CompositionRequest, FactValue, OrderBehavior, Predicate
from busconfig.domain.order_sources import FUNCTION, schedule_marker
from busconfig.domain.serialization import parse_representable_decimal, reject_duplicate_json_keys

REGISTRY_VERSION = "order-language-v1"
TOKEN = r"[A-Za-z_][A-Za-z0-9_-]*"
VALUE = rf"(?:{TOKEN}|-?[0-9]{{1,18}}|真|假)"
DELAY = r"[0-9]{1,9}"
PREDICATE_TOKEN = re.compile(rf"\s*(全部|任一|非|{VALUE}|[=(),])")
EN = {"ALL": "ALL", "ANY": "ANY", "NOT": "NOT"}
ZH = {"全部": "ALL", "任一": "ANY", "非": "NOT"}


@dataclass(frozen=True)
class Match:
    template_id: str
    kind: Literal["DEMAND", "REFERENCE", "FACT", "BEHAVIOR", "CONTEXT"]
    key: str | None = None
    value: FactValue = None
    behavior: OrderBehavior | None = None
    composition: CompositionRequest | None = None
    fields: tuple[tuple[str, FactValue], ...] = ()


def _value(token):
    if token in {"TRUE", "FALSE", "真", "假"}:
        return token in {"TRUE", "真"}
    if token.lstrip("-").isdigit():
        return int(token)
    return token


def _predicate(text, operators, signals):
    tokens = []
    pos = 0
    while pos < len(text):
        match = PREDICATE_TOKEN.match(text, pos)
        if not match:
            raise ValueError("Unsupported condition token")
        tokens.append(match[1])
        pos = match.end()
    iterator = iter(tokens)
    token = next(iterator, None)

    def take(expected=None):
        nonlocal token
        current = token
        if current is None or (expected is not None and current != expected):
            raise ValueError("Incomplete predicate")
        token = next(iterator, None)
        return current

    def expression(depth):
        if depth > 12:
            raise ValueError("Predicate nesting exceeds v1 limit")
        head = take()
        if head not in operators:
            if head not in signals:
                raise ValueError("Unregistered signal")
            take("=")
            value = take()
            if not re.fullmatch(VALUE, value):
                raise ValueError("Unsupported value")
            return Predicate(operator="EQ", signal=head, value=_value(value))
        take("(")
        children = [expression(depth + 1)]
        while token == ",":
            take(",")
            children.append(expression(depth + 1))
        take(")")
        return Predicate(operator=operators[head], operands=tuple(children))

    predicate = expression(0)
    if token is not None:
        raise ValueError("Trailing predicate content")
    return predicate


_BEHAVIORS = (
    (
        re.compile(
            rf"WHEN (.+?) THEN SET ({TOKEN}) = ({VALUE})"
            r"(?: POLARITY (ACTIVE_HIGH|ACTIVE_LOW))?"
            rf"(?: AFTER ({DELAY}) (ms|s))?(?: RESET WHEN (.+))?"
        ),
        EN,
    ),
    (
        re.compile(
            rf"当 (.+?) 则 设置 ({TOKEN}) = ({VALUE})"
            r"(?: 极性 (高有效|低有效))?"
            rf"(?: 延迟 ({DELAY}) (毫秒|秒))?(?: 复位 当 (.+))?"
        ),
        ZH,
    ),
)


def _structured(text):
    def check(item, depth=0):
        if depth > 8 or item is None:
            raise ValueError("Unsupported operand nesting or missing value")
        if isinstance(item, str):
            item.encode("utf-8")
        if isinstance(item, float) and not math.isfinite(item):
            raise ValueError("Non-finite number")
        if isinstance(item, (dict, list)):
            for child in item.values() if isinstance(item, dict) else item:
                check(child, depth + 1)

    reject_duplicate_json_keys(text)
    value = json.loads(text, parse_float=parse_representable_decimal)
    if not isinstance(value, (list, dict)):
        raise ValueError("Expected structured property")
    check(value)
    json.dumps(value, ensure_ascii=False).encode("utf-8")
    return value


def single_demand(text, owner, reserved):
    """One direct positive demand followed only by simple local settings."""
    if not isinstance(text, str) or not text:
        return False
    first, *rest = text.splitlines()
    demand = parse_clause(first.rstrip(), frozenset())
    if not demand or demand.kind != "DEMAND" or demand.key != owner or demand.value is not True:
        return False
    seen = set(reserved)
    for line in rest:
        setting = parse_clause(line.rstrip(), frozenset())
        if (
            not setting
            or setting.template_id != "property-v1"
            or setting.key in seen
            or isinstance(setting.value, str)
            and schedule_marker(setting.value)
        ):
            return False
        seen.add(setting.key)
    return True


def parse_clause(text: str, signals: frozenset[str]) -> Match | None:
    """Parse only registered forms, with exact case and whole-clause matching."""
    if len(text) > 4096:
        return None
    for pattern in (rf"FUNCTION ({FUNCTION}) (REQUIRED|ABSENT)", rf"功能 ({FUNCTION}) (必需|缺席)"):
        if match := re.fullmatch(pattern, text):
            return Match("function-demand-v1", "DEMAND", match[1], match[2] in {"REQUIRED", "必需"})
    if match := re.fullmatch(r"(?:BASELINE|基线) ([A-Za-z0-9][A-Za-z0-9_.-]*)", text):
        return Match("baseline-v1", "REFERENCE", match[1])
    if match := re.fullmatch(rf"(?:SET|设置) ({TOKEN}) = ({VALUE})", text):
        return Match("property-v1", "FACT", match[1], _value(match[2]))
    if match := re.fullmatch(rf"(?:SET|设置) ({TOKEN}) = JSON (.+)", text):
        try:
            return Match("property-json-v1", "FACT", match[1], _structured(match[2]))
        except (RecursionError, ValueError):
            return None
    if match := re.fullmatch(
        rf"COMPOSE ({TOKEN}) CLAUSES ({TOKEN}(?:,{TOKEN})*) DOMAIN ({TOKEN}) INTERFACE ({TOKEN})",
        text,
    ):
        clauses = tuple(match[2].split(","))
        if len(clauses) != len(set(clauses)):
            return None
        return Match(
            "compose-v1",
            "BEHAVIOR",
            composition=CompositionRequest(
                pattern=match[1],
                clauses=clauses,
                operating_domain=match[3],
                interface_assumptions=match[4],
            ),
        )
    for pattern, operators in _BEHAVIORS:
        if (match := pattern.fullmatch(text)) and match[2] in signals:
            try:
                polarity, duration, unit, reset = match.groups()[3:]
                milliseconds = (
                    int(duration) * (1000 if unit in {"s", "秒"} else 1) if duration else None
                )
                behavior = OrderBehavior(
                    condition=_predicate(match[1], operators, signals),
                    output=match[2],
                    value=_value(match[3]),
                    delay_ms=milliseconds,
                    polarity={"高有效": "ACTIVE_HIGH", "低有效": "ACTIVE_LOW"}.get(
                        polarity, polarity
                    ),
                    reset=_predicate(reset, operators, signals) if reset else None,
                )
            except ValueError:
                return None
            return Match("behavior-v1", "BEHAVIOR", behavior=behavior)
    return None
