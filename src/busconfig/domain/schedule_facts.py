"""Current schedule evidence, before any library lookup or rule application.

The source ledger retains every cell. Here one subject is a physical row and
one scope is a set of rows making statements about the same branch. A
function-wide field is never manufactured by joining two different branches.
"""

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from itertools import combinations

from busconfig.domain.contracts import (
    CURRENT_SCHEDULE_READING,
    ResolvedFact,
    SourceAssertion,
    SourceClause,
    ValueState,
)
from busconfig.domain.order_sources import (
    MAX_LINK_GROUP,
    issue,
    order_id,
    placeholder,
    projected_assertion_ids,
    schedule_marker,
    schedule_problem,
)
from busconfig.domain.serialization import canonical_json

# Direction is always observed at the named controller. No reversal is inferred
# from a peer name. A feedback message is distinct from an event on the same bus.
_BRANCH = {
    "vehicle": ("Location", "qualification"),
    "pins": ("controller", "pin", "direction", "multiplex"),
    "switches": ("Location", "entry", "channel", "message_role"),
    "logic": ("prior", "event", "guard", "window_ms"),
}
_REQUIRED = {
    "vehicle": ("option_selected",),
    "pins": ("peer",),
    "switches": ("enabled",),
    "logic": ("action", "event"),
}
_NEGATION = (
    "禁止",
    "不得",
    "无需",
    "严禁",
    "不允许",
    "不应",
    "不执行",
    "不触发",
    "无须",
    "不予",
    "不用",
    "未安装",
    "未装配",
    "未启用",
)
_RESERVED = (
    "预留",
    "仅预留",
    "未安装",
    "未装配",
    "未接线",
    "未连接",
    "不接线",
    "未启用",
    "不安装",
    "不装配",
    "未装",
    "未装车",
    "不装",
    "未选",
    "未选装",
    "不选装",
    "无此配置",
    "未接",
    "不接",
    "空置",
    "悬空",
    "未用",
    "未分配",
)
_PROHIBITIONS = ("不", "无", "没有", "免", *_NEGATION)
_CLOSED_ACTION = re.compile(r"(?:提示|重复|显示|闪烁|启动|点亮|报警)")
# Only a single, closed question may be localized to an identified row.
# A neighboring display state is withheld with it, never parsed as a demand.
_DISPLAY = r"(?:指示灯|提示灯|图标|背光)"
_READOUT = rf"(?:(?:点亮|显示|保持){_DISPLAY}|{_DISPLAY}(?:常亮|闪烁|点亮))"
_ALTERNATIVE = (
    r"(?:提示|报警)还是静默|静默还是(?:提示|报警)"
    r"|(?:点亮|闪烁)还是熄灭|熄灭还是(?:点亮|闪烁)"
)
_ACTION_QUESTION = re.compile(
    rf"是否(?:需要)?{_CLOSED_ACTION.pattern}"
    rf"|(?:{_READOUT}[。.])?(?:(?:是否(?:需要)?|要不要|需不需要){_CLOSED_ACTION.pattern}"
    rf"|(?:需要)?{_CLOSED_ACTION.pattern}吗?|{_ALTERNATIVE})[?？](?:{_READOUT}[。.]?)?"
)
_SEPARATORS = re.compile(r"[，。；：,;:\s]+")
_INVERT = {"输入": "输出", "输出": "输入", "双向": "双向"}
_NEXT_PRESS = ("再次按下", "再按", "第二次按下")
_NEXT_CLAUSE = re.compile(rf"(?:{'|'.join(_NEXT_PRESS)})时?(.+)")
_TERMINAL = r"[ \t\u3000]*([\w-]+)[ \t\u3000]*[/／][ \t\u3000]*([\w-]+)[ \t\u3000]*"
_FIRST_ENDPOINT = re.compile(_TERMINAL, re.ASCII)
_ENDPOINT = re.compile(_TERMINAL)
# A missed-call indicator is a device name. A sign or audio warning
# can contain a prohibition addressed to the passenger.
_CALL_INDICATOR = re.compile(rf"未接来电(?:{_DISPLAY}|提醒器|提示器|显示屏)")
_CAPTION = r'(?:“\w+[！!。]?”|「\w+[！!。]?」|"\w+[！!。]?")'
_MESSAGE = re.compile(rf"(?:播放{_CAPTION}(?:提示音|语音)|显示{_CAPTION})")
_NC = re.compile(r"N[./／．]?C[.．]?", re.IGNORECASE | re.ASCII)
_NC_TOKEN = re.compile(r"(?<!\w)(?<!\w-)N[ \t]*(?:[./][ \t]*)?C(?!-?\w)", re.IGNORECASE)
_NAMED_CONTACT = re.compile(r"(?<![\w/-])[\w-]+/[\w-]+(?![\w/-])")


def _contact_note(value):
    """Find an ambiguous NC marker outside a controller/pin name."""

    def mask_endpoint(match):
        # N/C itself remains ambiguous. Hide other names before normalization
        # can introduce punctuation inside an identifier.
        return "NC" if _NC.fullmatch(unicodedata.normalize("NFKC", match[0])) else " "

    joined = "/".join(part.strip(" \t\u3000") for part in value.replace("／", "/").split("/"))
    note = _NAMED_CONTACT.sub(mask_endpoint, joined)
    return bool(_NC_TOKEN.search(unicodedata.normalize("NFKC", note)))


def event_key(value):
    """Only these explicit spellings refer to the same later press."""
    if not isinstance(value, str):
        return value
    token = "".join(value.split())
    if token in _NEXT_PRESS:
        return _NEXT_PRESS[0]
    return "首次按下" if token == "首次按下" else value


def _prohibits(body):
    return body in _NEGATION or any(
        body.startswith(word) and _CLOSED_ACTION.fullmatch(body[len(word) :])
        for word in _PROHIBITIONS
    )


_NATIVE_TEXT = {
    "qualification",
    "peer",
    "multiplex",
    "polarity",
    "entry",
    "Location",
    "prior",
    "event",
    "guard",
    "action",
    "reset",
    "exception",
}
_QUESTION = re.compile(r"是否|[?？]|(?:[吗呢]|与否)(?!\w)|要不要|需不需要|能否|可否")
# Historical qualifiers can be adjacent to the value with no punctuation.
_QUOTED = re.compile(
    r"旧版|上一?版|上个版本|原修订|基础订单|原订单|历史版本|改前|变更前|已删|已撤回"
    r"|历史(?:$|[：:,，。；;“「（(]|要求|记录|为)"
)
_PROHIBIT = re.compile(r"请勿|切勿|勿|不准|不许|不要|不可以|不可|禁用")
_PHYSICAL_NEGATIVE = re.compile(r"禁止|严禁|不得|不允许|不应|无需|无须|不用|不予|不必")
_PHYSICAL_BAN = re.compile(
    rf"(?:{_PHYSICAL_NEGATIVE.pattern}|未|不|无|没有)"
    r"(?:安装|装配|装车|选装|接线|连线|布线|接入|连接|接通|接|启用|使用|分配|配备)"
    r"|(?:已)?(?:断开|停用)|闲置|空脚"
)


def _unresolved_context(field, text):
    if field not in _NATIVE_TEXT or not isinstance(text, str):
        return False
    compact = "".join(text.split())
    return bool(_QUESTION.search(compact) or _QUOTED.search(compact))


def isolated_action_question(text, fields):
    """Recognize one question, with no other current qualifier in dispute."""
    if not isinstance(text, str) or not _ACTION_QUESTION.fullmatch(text):
        return False
    for key, value in fields.items():
        if value is None:
            return False
        if not isinstance(value, str):
            continue
        marker = schedule_marker(value)
        if key == "exception" and marker == ValueState.NOT_APPLICABLE:
            continue
        if marker or _wording(key, value, fields.get("event"), None, True):
            return False
    return True


def prohibition_target(field, value):
    """The prohibited operation in a single, unqualified instruction."""
    if field not in {"peer", "action"} or not isinstance(value, str):
        return None
    text = _PROHIBIT.sub("禁止", value.strip()).rstrip("。！!.")
    # No obligation to connect is not a ban. A prohibition on repeating
    # an action says nothing about the first event.
    verb = re.match(r"禁止|严禁|不得|不允许", text)
    if not verb:
        return None
    action = text[verb.end() :]
    if field == "peer":
        return action if action in {"接线", "连线", "布线", "接入", "连接", "接通"} else None
    return action if action != "重复" and _CLOSED_ACTION.fullmatch(action) else None


def _literal_content(field, value):
    """Recognize the whole value only. The assertion keeps its original text."""
    if field == "peer" and (terminal := _ENDPOINT.fullmatch(value)):
        name, pin = terminal.groups()
        return bool(_CALL_INDICATOR.fullmatch(name) and pin.isascii() and pin.isdecimal())
    if field == "action" and _MESSAGE.fullmatch(value):
        return not _unresolved_context(field, value)
    return False


def _wording(field, text, event, action, current):
    """Recognize closed negative forms. Never turn an opaque exception into a positive."""
    if current and _unresolved_context(field, text):
        return "UNCERTAIN"
    if field in {"qualification", "peer", "multiplex"} or (current and field == "entry"):
        words = _SEPARATORS.split(text.strip())
        if current:
            # Compare a normalized copy only. Keep native spellings and spans as evidence.
            text = unicodedata.normalize("NFKC", "".join(text.split())).rstrip("!")
            text = _PROHIBIT.sub("禁止", text)
            parts = _SEPARATORS.split(text)
            # NC is ambiguous as a standalone token, including in a note.
            # Keep endpoint names such as NC/001 and SYNC intact.
            if field == "peer" and any(_NC.fullmatch(part.rstrip("!.")) for part in parts):
                return "UNCERTAIN"
            if any(word in _RESERVED or _PHYSICAL_BAN.fullmatch(word) for word in parts):
                return "CONTRARY"
            if _PHYSICAL_NEGATIVE.search(text) or _PHYSICAL_BAN.search(text):
                return "UNCERTAIN"
        if any(word in _RESERVED for word in words):
            return "CONTRARY"
        # NC can mean a normally closed contact or an unconnected pin.
        if (field == "peer" and _NC.fullmatch("".join(text.split()))) or any(
            token in text.replace("非预留", "") for token in _RESERVED
        ):
            return "UNCERTAIN"
    if field not in {"action", "exception"}:
        return None
    body = _SEPARATORS.sub("", text)
    if current:
        body = _PROHIBIT.sub("禁止", body.replace("停用", "禁用")).rstrip("！!")
    later = _NEXT_CLAUSE.fullmatch(body)
    event = event_key(event)
    same_press = later and event == _NEXT_PRESS[0]
    if same_press:
        body = later[1]
    elif event and body.startswith(event):
        body = body[len(event) :].removeprefix("时")
    if field == "exception":
        if body in {"无", "无例外"}:
            return None
        prohibitions = {word + action for word in _PROHIBITIONS} if action else set()
        if body in prohibitions:
            return "CONTRARY"
        # A same-event ban must never be mistaken for a later exception.
        # A negative row can consistently prohibit repeating that action.
        if body == "不重复" and action and _prohibits(action):
            return None
        if (
            later
            and not same_press
            and (later[1] == "不重复" or (event == "首次按下" and later[1] in prohibitions))
        ):
            return None
        # The worker cannot exclude an unrecognized exception, even
        # when its text does not contain an explicit negative term.
        return "UNCERTAIN"
    elif _prohibits(body):
        return "CONTRARY"
    # A double negative or a prohibition with an opaque qualifier is
    # neither a verified prohibition nor affirmative evidence.
    if body in {"同上", "同前", "保持原样", "沿用旧版"} or any(
        word in body.replace("不间断", "")
        for word in (*_NEGATION, "不", "未", "没有", "无提示", "非提示", "免提示", "关闭提示")
    ):
        return "UNCERTAIN"
    return None


def _refs(cells):
    return {ref for a in cells for ref in (a.assertion_id, *a.source_block_ids)}


def _reading(a):
    # Explicit unknown and a blank are different observations. False != 0.
    value = event_key(a.value) if a.property == "event" else a.value
    return a.value_state, value, a.raw_text if value is None else None


def _signature(a):
    return canonical_json(_reading(a))


@dataclass(frozen=True)
class ScheduleRow:
    role: str
    subject: str
    scope: str
    cells: dict[str, SourceAssertion]
    settings: tuple[SourceAssertion, ...]
    demands: tuple[SourceClause, ...]
    current_reading: bool
    withheld: frozenset[str] = frozenset()
    reviewed: dict[str, ResolvedFact] = field(default_factory=dict)

    def value(self, name):
        if name in self.withheld:
            return None
        if name in self.reviewed:
            return self.reviewed[name].value
        a = self.cells.get(name)
        return a.value if a else None

    @property
    def context(self):
        return ("Item", "Component ID", *_BRANCH[self.role])

    def branch(self):
        """Only identified events, terminals and message roles can be disjoint."""
        names = {
            "logic": ("event", "window_ms"),
            "pins": ("controller", "pin"),
            "switches": ("message_role", "channel"),
        }.get(self.role)
        if names and all(self.value(key) is not None for key in names):
            return tuple(
                event_key(self.value(key)) if key == "event" else self.value(key) for key in names
            )
        return None

    def evidence(self, cells):
        cells = tuple(cells)
        refs = _refs(cells)
        if self.reviewed:
            keys = {cell.property for cell in cells}
            # Only wording that was actually read can depend on another
            # answer. An unanswered event does not depend on a filled action.
            if "exception" in keys and self.value("exception"):
                keys.update(("event", "action"))
            if "action" in keys and self.value("action"):
                keys.add("event")
            refs.update(self.reviewed[k].resolution_method for k in keys & self.reviewed.keys())
        return refs

    @property
    def missing_exception(self):
        # An explicit "not applicable" is distinct from an unanswered field.
        cell = self.cells.get("exception")
        return cell is None or (
            cell.value_state == ValueState.MISSING and "exception" not in self.reviewed
        )

    def with_uncertain_text_hidden(self, missing):
        # A legible cell can still have no established current value.
        if self.current_reading and missing:
            keys = frozenset(a.property for a in missing if a.value_state == ValueState.KNOWN)
            if keys:
                return replace(self, withheld=keys)
        return self

    def with_answers(self, answers):
        # An exception may need the answered action or event to identify
        # its branch. Re-read the original cells only on this reviewed row.
        row = replace(self, reviewed=answers, withheld=frozenset())
        _, missing = row.concerns()
        return row.with_uncertain_text_hidden(missing)

    def concerns(self, *, for_rule=False):
        """Return contrary and unknown evidence. Neither proves whole-group absence."""
        contrary, missing = [], []
        for key, cell in self.cells.items():
            value = self.value(key)
            if key in {"Item", "Component ID", "要求"}:
                continue
            if value is None:
                if (
                    key in self.withheld
                    or (self.current_reading and key == "exception" and self.missing_exception)
                    or key in _REQUIRED[self.role]
                    or placeholder(cell.raw_text)
                ):
                    missing.append(cell)
                continue
            if key in {"option_selected", "enabled"} and value is False:
                contrary.append(cell)
            elif key == "count" and value == 0:
                contrary.append(cell)
            elif type(value) is str:
                if key in _REQUIRED[self.role] and value.strip() == "无":
                    missing.append(cell)
                    continue
                if self.current_reading and _literal_content(key, value):
                    continue
                status = _wording(
                    key,
                    value,
                    self.value("event"),
                    self.value("action"),
                    for_rule or self.current_reading,
                )
                if status == "CONTRARY":
                    contrary.append(cell)
                elif status == "UNCERTAIN" or (
                    self.current_reading and key == "peer" and _contact_note(value)
                ):
                    missing.append(cell)
        return contrary, missing


def _opposite_directions(group, other, state):
    # Bound each citation even for a terminal shared by many devices.
    for direction, members in group.items():
        opposed = {ref for d, rows in other.items() if d != direction for ref in rows[0][1]}
        if opposed:
            for subject, refs in members:
                yield subject, state, refs | opposed


def _wire_conflicts(rows):
    """Normalize a reciprocal literal endpoint to the controller's direction."""
    directions = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for row in rows:
        if row.role != "pins" or not row.value("direction"):
            continue
        controller, pin, peer = (row.value(k) for k in ("controller", "pin", "peer"))
        if (
            not controller
            or not pin
            or "multiplex" not in row.cells
            or row.value("direction") not in _INVERT
        ):
            continue
        terminal = controller, pin
        branch = row.value("multiplex")
        direction = row.value("direction")
        evidence = row.evidence(row.cells[k] for k in (*row.context, "peer") if k in row.cells)
        directions[terminal][branch][direction].append((row.subject, evidence))
        # A bare signal label or multiline description is not an endpoint.
        pattern = _ENDPOINT if row.current_reading else _FIRST_ENDPOINT
        if peer and (endpoint := pattern.fullmatch(peer)):
            far = endpoint.groups()
            directions[far][branch][_INVERT[direction]].append((row.subject, evidence))
    for branches in directions.values():
        for group in branches.values():
            if len(group) > 1:
                yield from _opposite_directions(group, group, "CONFLICT")
        # Two named multiplex modes can be independent. A blank mode
        # cannot prove isolation from any of the named modes.
        if None in branches and len(branches) > 1:
            unknown = branches[None]
            known = defaultdict(list)
            for mode, group in branches.items():
                if mode is not None:
                    for direction, members in group.items():
                        known[direction].extend(members)
            yield from _opposite_directions(unknown, known, "UNKNOWN")
            yield from _opposite_directions(known, unknown, "UNKNOWN")


def _overlap_evidence(rows):
    """Keep competing readings when no known qualifier separates their branches."""
    # The linker already limits identified devices to MAX_LINK_GROUP rows.
    for left, right in combinations(rows, 2):
        if left.role != right.role or left.scope == right.scope:
            continue  # Exact scopes are compared by scalar_claims and _resolve_facts.
        keys = _BRANCH[left.role]
        if any(_disagree(left, right, key) for key in keys):
            continue
        fields = (left.cells.keys() & right.cells.keys()) - {*left.context, "要求"}
        opposed = {key for key in fields if _disagree(left, right, key)}
        if opposed:
            for row in (left, right):
                yield from row.evidence(
                    row.cells[k] for k in (*row.context, *opposed) if k in row.cells
                )


def _disagree(left, right, key):
    a, b = left.value(key), right.value(key)
    if key == "event":
        a, b = event_key(a), event_key(b)
    return a is not None and b is not None and a != b


def _rows(order, current):
    roles = {d.document_id: d.role for d in order.source_documents}
    by_block = {b.block_id: roles[b.document_id] for b in order.source_blocks}
    derived = projected_assertion_ids(order)
    cells, settings, demands = defaultdict(dict), defaultdict(list), defaultdict(list)
    for a in current:
        if a.assertion_id in derived:
            settings[a.subject_id].append(a)
        else:
            cells[a.subject_id][a.property] = a
    for clause in order.clauses:
        if (
            clause.statement_scope == "CURRENT_ORDER"
            and clause.disposition == "PARSED"
            and (clause.kind == "DEMAND" or clause.requirement_id)
        ):
            demands[clause.subject_id].append(clause)
    sizes = Counter(
        fields["Component ID"].value for fields in cells.values() if "Component ID" in fields
    )
    for subject, fields in cells.items():
        role = by_block[next(iter(fields.values())).source_block_ids[0]]
        keys = ("Item", "Component ID", *_BRANCH[role])
        # Never align two rows through an absent identity or obscured qualifier.
        identity = (
            [_reading(fields[k]) for k in keys]
            if all(k in fields for k in keys)
            and all(fields[k].value for k in ("Item", "Component ID"))
            and sizes[fields["Component ID"].value] <= MAX_LINK_GROUP
            else subject
        )
        yield ScheduleRow(
            role,
            subject,
            order_id("SCOPE", order.order_snapshot_id, role, identity),
            fields,
            tuple(settings[subject]),
            tuple(demands[subject]),
            order.context.schedule.version == CURRENT_SCHEDULE_READING,
        )


class ScheduleFacts:
    """Rebuild on the same sealed assertions during linking, validation and audit."""

    def __init__(self, order, current=None):
        self.order = order
        if current is None:
            effective = {b.block_id for b in order.source_blocks if b.effective_status == "CURRENT"}
            current = [
                a
                for a in order.assertions
                if a.statement_scope == "CURRENT_ORDER"
                and a.review_state != "REJECTED"
                and effective.issuperset(a.source_block_ids)
            ]
        self.rows, self.concerns = {}, {}
        for row in _rows(order, current):
            self.concerns[row.subject] = row.concerns()
            _, missing = self.concerns[row.subject]
            self.rows[row.subject] = row.with_uncertain_text_hidden(missing)
        self.reserved = {b.formatting.get("header") for b in order.source_blocks}
        self.invalid = {
            a.assertion_id
            for r in self.rows.values()
            for a in r.settings
            if a.property in self.reserved
        }

    def scalar_claims(self, claims, canonical, issues):
        """Keep the old scalar contract only for branch-invariant fields."""
        scopes, applicable = defaultdict(set), defaultdict(set)
        groups = defaultdict(lambda: defaultdict(list))
        for row in self.rows.values():
            owner = canonical.get(row.subject, row.subject)
            scopes[owner, row.role].add(row.scope)
            opposed, missing = self.concerns[row.subject]
            # A closed prohibition on an identified branch has no SET
            # obligation. Missing or active siblings must still agree. Keep
            # all branches for literal fields such as direction and timing.
            if not (
                row.branch() and opposed and not missing and not row.demands and not row.settings
            ):
                applicable[owner, row.role].add(row.scope)
        for a in claims:
            row = self.rows[a.subject_id]
            if a.assertion_id in self.invalid or a.property in row.withheld:
                continue
            owner = canonical.get(row.subject, row.subject)
            groups[owner, row.role, a.property][row.scope].append(a)
        withheld = set()
        for (owner, role, key), branches in groups.items():
            # Equivalent event spellings share a branch, but a literal
            # scalar may only claim a value all its source cells supply.
            if (
                role == "logic"
                and key == "event"
                and len({canonical_json(a.value) for group in branches.values() for a in group}) > 1
            ):
                withheld.add((owner, key))
                continue
            if len(scopes[owner, role]) == 1:
                continue
            values = set()
            for group in branches.values():
                signatures = {_signature(a) for a in group if a.value_state != ValueState.MISSING}
                if len(signatures) > 1:
                    issues.append(
                        issue(
                            "SOURCE_CONFLICT",
                            self.order.order_snapshot_id,
                            owner,
                            _refs(group),
                            f"Resolve conflicting {key} values in the same {role} branch.",
                        )
                    )
                values.update(signatures or {None})
            required = scopes if key in self.reserved else applicable
            if len(values) != 1 or required[owner, role] != branches.keys():
                withheld.add((owner, key))
        return [
            a
            for (owner, _, key), branches in groups.items()
            if (owner, key) not in withheld
            for group in branches.values()
            for a in group
        ]

    def effective_rows(self, facts, functions):
        """Use validated clarifications on one device and branch, leaving raw cells intact."""
        review = self.order.context.review
        if not review or not review.facts:
            return self.rows
        rows = {a.assertion_id: r for r in self.rows.values() for a in r.cells.values()}
        by_id = {f.fact_id: f for f in facts}
        updates = defaultdict(dict)
        for answer in review.facts:
            refs = answer.assertion_ids
            if rows.keys().isdisjoint(refs):
                continue  # Projected SET values are not native schedule fields.
            fact = by_id[answer.fact_id]
            key = fact.property
            # apply_fact_answers has already checked the source fact and exact
            # assertion set. A scalar shared by different branches cannot
            # authorize a change to all their physical observations.
            if (
                fact.review_state != "CONFIRMED"
                or fact.resolution_method != answer.request_hash
                or functions.get(fact.subject_id) != answer.function_id
                or any(ref not in rows for ref in refs)
                or len({rows[ref].scope for ref in refs}) != 1
                or any(
                    rows[ref].cells[key].value_state == ValueState.NOT_APPLICABLE for ref in refs
                )
                or schedule_problem(key, fact.value)
                or (
                    self.order.context.schedule.version == CURRENT_SCHEDULE_READING
                    and _unresolved_context(key, fact.value)
                )
                or (isinstance(fact.value, str) and schedule_marker(fact.value))
            ):
                raise ValueError("Invalid schedule clarification")
            for ref in refs:
                updates[rows[ref].subject][key] = fact
        return {
            subject: row.with_answers(updates[subject]) if subject in updates else row
            for subject, row in self.rows.items()
        }

    def barriers(self, canonical, facts, functions):
        """Locate counterevidence on its own device, including across the four sources."""
        by_device = defaultdict(list)
        effective = self.effective_rows(facts, functions)
        for row in effective.values():
            by_device[canonical.get(row.subject, row.subject)].append(row)
        wires = defaultdict(set)
        for subject, state, refs in _wire_conflicts(effective.values()):
            wires[canonical.get(subject, subject), state].update(refs)
        for subject, rows in by_device.items():
            contrary, missing, positive, invalid = set(), set(), set(), set()
            declared = defaultdict(set)
            for row in rows:
                if row.settings or any(c.requirement_id for c in row.demands):
                    declared[row.role].add(row.branch())
                positive.update(_refs(row.settings))
                invalid.update(_refs(a for a in row.settings if a.assertion_id in self.invalid))
                for c in row.demands:
                    if c.requirement_id:
                        positive.update((c.clause_id, c.source_span.block_id, *c.assertion_ids))
            for row in rows:
                # A prohibition on another named branch does not negate a
                # declaration on the first. An installation or enable flag
                # on the only branch still applies across documents.
                opposed, unknown = row.concerns() if row.reviewed else self.concerns[row.subject]
                missing.update(row.evidence(unknown))
                active = declared[row.role]
                if active and None not in active and row.branch() and row.branch() not in active:
                    continue
                contrary.update(row.evidence(opposed))
            invalid.update(wires[subject, "CONFLICT"])
            missing.update(wires[subject, "UNKNOWN"])
            missing.update(_overlap_evidence(rows))
            if invalid or (contrary and positive):
                yield subject, "CONFLICT", invalid | contrary | positive | missing
            else:
                if contrary:
                    yield subject, "NEGATIVE", contrary
                if missing:
                    yield subject, "UNKNOWN", missing | positive

    def trace(self, owner=None):
        """Expose native value alternatives, including both sides of a disagreement."""
        groups = defaultdict(dict)
        context = defaultdict(set)
        units = {b.block_id: b.formatting.get("unit") for b in self.order.source_blocks}

        def add(row, key, state, value, spelling, refs, unit):
            if row.role == "logic" and key == "event":
                value = event_key(value)
            signature = canonical_json((state, value, spelling))
            entries = groups[row.scope, key]
            if signature not in entries:
                entries[signature] = {
                    "scope": row.scope,
                    "role": row.role,
                    "as_of": self.order.context.schedule.as_of.isoformat(),
                    "function": row.value("Item"),
                    "device": row.value("Component ID"),
                    "context": {
                        k: event_key(row.value(k)) if k == "event" else row.value(k)
                        for k in row.context
                    },
                    "property": key,
                    "value": value,
                    "unit": unit,
                    "state": state,
                    "raw": spelling,
                    "support": set(),
                }
            entries[signature]["support"].update(refs)

        for row in self.rows.values():
            if owner and row.value("Item") != owner:
                continue
            context[row.scope].update(_refs(row.cells[k] for k in row.context if k in row.cells))
            for a in (*row.cells.values(), *row.settings):
                if a.property == "要求" or a.assertion_id in self.invalid:
                    continue
                withheld = a.property in row.withheld
                add(
                    row,
                    a.property,
                    "UNRESOLVED" if withheld else a.value_state.value,
                    None if withheld else a.model_dump(mode="json")["value"],
                    a.raw_text if withheld or a.value is None else None,
                    _refs((a,)),
                    units[a.source_block_ids[0]],
                )
            for c in row.demands:
                add(
                    row,
                    "function.required",
                    "KNOWN",
                    c.requirement_id is not None,
                    None,
                    (c.clause_id, c.source_span.block_id, *c.assertion_ids),
                    None,
                )
        for (scope, _), entries in sorted(groups.items()):
            # Two conflicting clauses can share one source cell. It belongs
            # on both sides, even when their assertion IDs are different.
            observed = Counter(
                ref
                for item in entries.values()
                if item["state"] not in {"MISSING", "UNRESOLVED"}
                for ref in item["support"]
            )
            shared = {ref for ref, n in observed.items() if n > 1}
            for _, item in sorted(entries.items()):
                support = item["support"]
                yield item | {
                    "support": sorted(support),
                    "context_evidence": sorted(context[scope]),
                    "contrary": sorted((observed.keys() - support) | shared)
                    if item["state"] not in {"MISSING", "UNRESOLVED"}
                    else [],
                }
