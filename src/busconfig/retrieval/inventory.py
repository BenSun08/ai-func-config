"""Release membership, field differences and unresolved order clauses, before selection."""

import re
from collections import deque
from typing import Literal
from unicodedata import normalize

from busconfig.domain.contracts import (
    ConfigRevisionId,
    Demand,
    DomainModel,
    FunctionId,
    ResidualDemand,
    SourceSpan,
    ValueState,
)
from busconfig.domain.order_sources import SCHEDULE_PARSER, SCHEDULE_UNITS
from busconfig.domain.serialization import canonical_json
from busconfig.orders.templates import TOKEN
from busconfig.retrieval.evidence import _conditions

CATALOG = "catalog-v1"
INDEX = "catalog-lexical-v1"
_HAN = re.compile(r"[\u3400-\u9fff]+")
_WORD = re.compile(r"\w[\w-]*(?:\.\w[\w-]*)*")
# Adjacent Chinese prose need not have a space before an identifier.
_IDENTIFIER = r"[^\W\u3400-\u9fff](?:[^\W\u3400-\u9fff]|-)*"
_PART = re.compile(rf"{_IDENTIFIER}(?:\.{_IDENTIFIER})*|\S")
_SPACES = re.compile(r"[^\S\r\n]+")
_SETTING = re.compile(rf"(?:(?<![A-Za-z0-9_-])(?i:SET) +|设置 *)({TOKEN}) *= *")
_BREAK = re.compile(r" ?(?:[\r\n。、;!?,]|\.(?=\s|$)|\Z)")
_QUOTES = {'"': '"', "'": "'", "“": "”", "‘": "’", "「": "」", "『": "』"}
_DEVICE_VALUES = frozenset(
    {"direction", "message_role", "option_selected", "enabled", *SCHEDULE_UNITS}
)


class Family(DomainModel):
    revision_ids: tuple[ConfigRevisionId, ...]
    required_fields: tuple[str, ...]
    varying_fields: tuple[str, ...]
    reach: Literal[
        "DEMAND", "EXCLUDED", "OBSERVED", "RULE", "HINT", "LEXICAL", "DEPENDENCY", "NO_CLUE"
    ]


class UnmatchedDemand(ResidualDemand):
    source_span: SourceSpan
    function_ids: tuple[FunctionId, ...]
    outcome: Literal["UNRESOLVED_MAPPING", "NO_MATCH_FOUND", "UNVERIFIED_SOURCE"]


def index_phrases(values, distinctive, postings):
    """Shared values preserve field boundaries but supply no cross-family leads."""
    starts = {}
    for value in values:
        if not _WORD.fullmatch(value) or _HAN.search(value):
            first = _PART.match(value)[0]
            starts.setdefault(first, []).append(value)
            if value in distinctive:
                postings[value].update(distinctive[value])
    return starts


def terms(text, stop_words, *, prose=False, phrases=None):
    """Index contiguous Chinese fragments alongside intact identifiers, units and negation."""
    text = normalize("NFKC", text).casefold()
    tokens = set(_WORD.findall(text))
    tokens.update(_WORD.findall(_HAN.sub(" ", text)))
    if phrases:
        # Keep punctuation and identifier boundaries. All parts must occur
        # together in the same clause to supply a lead or a cited match.
        text = _SPACES.sub(" ", text)
        parts = list(_PART.finditer(text))
        ends = {part.end() for part in parts}
        for part in parts:
            for value in phrases.get(part[0], ()):
                start = part.start()
                if start + len(value) in ends and text.startswith(value, start):
                    tokens.add(value)
    for run in _HAN.findall(text):
        tokens.add(run)
        # Short names are useful in headings. In longer body text a common
        # two-character verb alone says little about the device being driven.
        if not prose:
            tokens.update(run[i : i + 2] for i in range(len(run) - 1))
        tokens.update(run[i : i + 3] for i in range(len(run) - 2))
    return tokens - stop_words - {"功能", "必需", "设置"}


def value_key(revision, spec):
    # Different source IDs for the same typed value are not a version difference.
    if value := revision.attributes.get(spec.key):
        raw = value.value
        if spec.value_type == "DECIMAL" and type(raw) is float and raw.is_integer():
            raw = int(raw)
        elif spec.value_type in {"SET", "BINDING_LIST"} and isinstance(raw, tuple):
            raw = tuple(sorted(raw, key=canonical_json))
        return canonical_json((value.value_state, raw, value.review_state))
    return None


def _normalized(value):
    return _SPACES.sub(" ", normalize("NFKC", value).casefold().strip())


def literal(value):
    """Only an intact reviewed text value can identify a family without its field name."""
    if value.review_state == "CONFIRMED" and isinstance(value.value, str):
        token = _normalized(value.value)
        if len(token) > 1 and not token.isdecimal():
            return token
    return None


def _literal_end(text, start, phrases):
    """Preserve separators inside the longest complete reviewed value."""
    end = start
    first = _PART.match(text, start)
    if not first:
        return end
    for phrase in phrases.get(first[0].casefold(), ()):
        # Case folding can expand one character. Keep the source offset.
        stop, offset = start, 0
        while stop < len(text) and offset < len(phrase):
            part = text[stop].casefold()
            if not phrase.startswith(part, offset):
                break
            offset += len(part)
            stop += 1
        if offset == len(phrase) and _BREAK.match(text, stop):
            end = max(end, stop)
    return end


def _value_end(text, start, phrases):
    """Keep even multiline containers inside their setting without decoding them."""
    literal = _literal_end(text, start, phrases)
    depth = 0
    quote = None
    escaped = False
    for i in range(start, len(text)):
        char = text[i]
        if escaped:
            escaped = False
        elif quote:
            if char == quote:
                quote = None
            elif char == "\\":
                escaped = True
        elif char in _QUOTES and (char not in "'\"" or i == start or not text[i - 1].isalnum()):
            quote = _QUOTES[char]
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth = max(0, depth - 1)
        elif i >= literal and not depth and _BREAK.match(text, i):
            return i
    return len(text)


def leads(index, clause, catalog):
    """Keep an asserted value paired with its own field, even within a mixed cell."""
    meta = index.blocks[clause.source_span.block_id].formatting
    if meta.get("schedule") == SCHEDULE_PARSER and meta.get("header") in _DEVICE_VALUES:
        # Categories and quantities constrain this device. They cannot name a chapter.
        return set()
    if clause.kind == "CONTEXT" and clause.disposition == "UNRESOLVED":
        # An unread cell can contain several settings and a separate
        # request. Scope the lookup only. Never promote part of it to a fact.
        text = _SPACES.sub(" ", normalize("NFKC", clause.raw_text))
        found = set()
        start = 0
        while setting := _SETTING.search(text, start):
            found.update(catalog.tokens(text[start : setting.start()]))
            end = _value_end(text, setting.end(), catalog.phrases)
            value = _normalized(text[setting.end() : end])
            found.add((value, "configuration/" + setting[1]))
            start = end
        found.update(catalog.tokens(text[start:]))
        return found
    if clause.kind != "FACT" or clause.template_id == "native-field-v1":
        return catalog.tokens(clause.raw_text)
    if not clause.projects_values:
        return set()
    return {
        (_normalized(a.value), "configuration/" + a.property)
        for ref in clause.assertion_ids
        if (a := index.assertions[ref]).value_state == ValueState.KNOWN and isinstance(a.value, str)
    }


def register(catalog):
    """Record even a silent family. Its membership is independent of any order query."""
    groups = {}
    for owner in catalog.knowledge.function_ids:
        family = catalog.families[owner]
        specs = _conditions(family, catalog.knowledge, mica_endpoints=False)
        required = [s for s in specs if s.decision_role == "REQUIRED_CONDITION"]
        groups[owner] = Family(
            revision_ids=tuple(c.config_revision_id for c in family),
            required_fields=tuple(s.target for s in required),
            varying_fields=tuple(
                s.target for s in required if len({value_key(c, s) for c in family}) > 1
            ),
            reach="NO_CLUE",
        )
    return groups


def reach(groups, catalog, index, confirmed, tentative, outgoing):
    """Visit potential edges without treating them as active or assuming a winning version."""
    routes = dict.fromkeys(tentative, "LEXICAL")
    projection = index.schedule_projection(catalog.knowledge)
    if projection:
        routes.update(dict.fromkeys(projection.hints, "HINT"))
    routes.update(dict.fromkeys(confirmed, "OBSERVED"))
    for root in index.order.root_demands:
        if root.demand_state == "REQUIRED":
            routes[root.function_id] = "DEMAND"
        elif root.demand_state == "NOT_REQUIRED":
            routes[root.function_id] = "EXCLUDED"
    # A potential requirement must still be checked against an explicit
    # exclusion. A lexical mention of the excluded owner cannot do this.
    for rule in catalog.rules:
        if isinstance(rule.action, Demand) and rule.action.function_id not in confirmed:
            routes[rule.action.function_id] = "RULE"
    pending = deque(sorted(k for k, reason in routes.items() if reason != "EXCLUDED"))
    while pending:
        owner = pending.popleft()
        for edge in outgoing(catalog, owner, catalog.families[owner]):
            neighbor = edge.required_function_id
            if routes.get(neighbor) in {None, "EXCLUDED"}:
                routes[neighbor] = "DEPENDENCY"
                pending.append(neighbor)
    for owner, route in routes.items():
        groups[owner] = groups[owner].model_copy(update={"reach": route})


def unmatched(index, catalog):
    """A hit on a neighboring clause cannot explain a residual, even in the same cell."""
    for residual in sorted(index.order.residual_demands, key=lambda d: d.clause_id):
        clause = index.clauses[residual.clause_id]
        owners = set()
        searchable = current(index, clause)
        if searchable:
            terms = leads(index, clause, catalog)
            owners.update(
                catalog.revisions[ref].function_id
                for ref, _ in catalog.rank(clause.raw_text, (), cross_terms=terms)
            )
        yield UnmatchedDemand(
            **residual.model_dump(),
            source_span=clause.source_span,
            function_ids=tuple(sorted(owners)),
            outcome="UNRESOLVED_MAPPING"
            if owners
            else "NO_MATCH_FOUND"
            if searchable
            else "UNVERIFIED_SOURCE",
        )


def current(index, clause):
    if (
        clause.statement_scope != "CURRENT_ORDER"
        or clause.disposition == "IRRELEVANT"
        or not clause.raw_text.strip()
    ):
        return False
    block = index.blocks[clause.source_span.block_id]
    if block.effective_status == "CURRENT":
        return True
    # A visible literal can guide a search even when its grammar is unknown.
    # Never recover a partial assertion from it, or search a hidden/formula cell.
    meta = block.formatting
    return (
        block.effective_status == "UNRESOLVED"
        and meta.get("schedule") == SCHEDULE_PARSER
        and meta.get("header") == "要求"
        and meta.get("review") in {"unverified context", "conflicting demand"}
        and not any(meta.get(k) for k in ("row_hidden", "column_hidden", "images", "formula_cell"))
    )
