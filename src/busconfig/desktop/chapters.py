"""Compile the reviewed nine-system chapter profile from effective Word evidence."""

import re
from dataclasses import dataclass, field
from itertools import groupby

from busconfig.desktop import SYSTEMS
from busconfig.desktop.boundary import Fault
from busconfig.desktop.sheets import fits_cell
from busconfig.desktop.workbooks import TOKEN, source
from busconfig.domain.contracts import CandidateSource, SourceBlock
from busconfig.domain.invariants import source_block_id
from busconfig.domain.order_sources import schedule_marker
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.docx_parser import PARSER_VERSION, read_chapter_blocks
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.orders.templates import parse_clause

PROFILE = "chapters-v1"
# These numbers are part of the identity, independent of the document's display order.
_NAMESPACE = {
    "车身": "S1",
    "底盘": "S2",
    "电器": "S3",
    "热管理": "S4",
    "三电": "S5",
    "上下客": "S6",
    "饰件": "S7",
    "上退电": "S8",
    "通用": "S9",
}
_TITLE = re.compile(r"([0-9]+(?:\.[0-9]+)*)[ \t　]+(\S.*)")
_RELEASE = re.compile(r"功能库 ([A-Z0-9][A-Z0-9_-]{0,31})\.([A-Za-z0-9][A-Za-z0-9_-]{0,31})")


def _error(reason, *indexes):
    return Fault("WORD_" + reason + "".join(f"_B{i + 1}" for i in indexes))


@dataclass
class Section:
    index: int
    number: str
    name: str
    body: list[SourceBlock] = field(default_factory=list)
    children: list["Section"] = field(default_factory=list)


def _unique(seen, key, index):
    if key in seen:
        raise _error("DUPLICATE", seen[key], index)
    seen[key] = index


def _review_text(text, pos):
    # A lost heading style or a condition inside a table must never turn
    # a constraint into descriptive text. Keep source spelling for the audit.
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if (
            "适用条件" in line
            or "版本数" in line
            or re.search(r"(?:设置|\bSET\b)\s*[A-Za-z_][A-Za-z0-9_-]*\s*=", line)
            or re.match(r"[0-9]+(?:\.[0-9]+)+[ \t　]", line)
        ):
            raise _error("MISPLACED", pos)
        if schedule_marker(line) or any(
            word in line
            for word in (
                "见图",
                "如图",
                "附图",
                "已停用",
                "已失效",
                "已废止",
                "作废",
                "已取消",
                "待定",
                "？",
                "?",
            )
        ):
            raise _error("UNVERIFIED", pos)


def _outline(blocks):
    roots, stack, seen = [], [], {}
    for block in blocks[1:]:
        index = block.locator.block_index
        if block.formatting["kind"] != "heading":
            if not stack:
                raise _error("ORPHAN", index)
            stack[-1].body.append(block)
            continue
        depth = len(block.locator.heading_path)
        del stack[depth - 1 :]
        if not stack:
            system = block.raw_text
            if block.formatting["heading_level"] != 1 or system not in SYSTEMS:
                raise _error("SYSTEM", index)
            _unique(seen, system, index)
            node = Section(index, "", system)
            roots.append(node)
        else:
            match = _TITLE.fullmatch(block.raw_text)
            if not match or len(match[1]) > 128 or len(match[2]) > 2048:
                raise _error("TITLE", index)
            number, name = match.groups()
            _review_text(name, index)
            parent = stack[-1]
            _unique(seen, (stack[0].name, number), index)
            _unique(seen, (parent.index, name), index)
            if parent.number and number.rpartition(".")[0] != parent.number:
                raise _error("PARENT", parent.index, index)
            node = Section(index, number, name)
            parent.children.append(node)
        stack.append(node)
    if {s.name for s in roots} != set(SYSTEMS):
        raise Fault("INCOMPLETE_SYSTEMS")
    # A direct numbered child may omit a category only if that ancestor
    # is genuinely absent. Check after the complete outline, in either order.
    for root in roots:
        for child in root.children:
            prefix = child.number
            while "." in prefix:
                prefix = prefix.rpartition(".")[0]
                if (root.name, prefix) in seen:
                    raise _error("PARENT", seen[root.name, prefix], child.index)
    return roots


def _paragraphs(body):
    # Join inline revision fragments in their original paragraph only.
    def path(b):
        return b.formatting.get("paragraph_path", b.locator.xml_path)

    # Count whole paragraphs before filtering revisions. Deleted fragments
    # inside either paragraph do not break adjacency, a separate paragraph does.
    for ordinal, (_, group) in enumerate(groupby(body, path)):
        blocks = [b for b in group if b.effective_status == "CURRENT"]
        if blocks:
            yield (
                "".join(b.raw_text for b in blocks),
                [b.locator.block_index for b in blocks],
                bool(blocks[0].locator.table_path),
                ordinal,
            )


def _functions(section):
    paragraphs = list(_paragraphs(section.body))
    if not section.children:
        raise _error("EMPTY", section.index)
    if not paragraphs:
        for child in section.children:
            yield from _functions(child)
        return
    count, positions, table, _ = paragraphs[0]
    expected = re.fullmatch(r"版本数 ([1-9][0-9]{0,3}|10000)", count)
    if not section.number or table or not expected:
        raise _error("PREAMBLE", section.index, positions[0])
    if int(expected[1]) != len(section.children):
        raise _error("COUNT", section.index, positions[0])
    shared = []
    for text, positions, table, _ in paragraphs[1:]:
        if table or not re.fullmatch(r"共用说明 \S.*", text):
            raise _error("PREAMBLE", section.index, positions[0])
        _review_text(text.removeprefix("共用说明 "), positions[0])
        shared.append(text)
    yield section, shared


def _contents(choice, shared):
    if choice.children:
        raise _error("NESTED_VERSION", choice.index, choice.children[0].index)
    description, conditions, values, refs = [], [], {}, {}
    marker, pending = None, None
    for text, positions, table, ordinal in _paragraphs(choice.body):
        pos = positions[0]
        if marker is None:
            if text == "适用条件" and not table:
                marker = pos
            elif text.strip():
                _review_text(text, pos)
                description.append(text)
            continue
        if table:
            raise _error("CONDITION", pos)
        if pending:
            prefix, first, previous = pending
            if previous + 1 != ordinal:
                raise _error("CONTINUATION", first[-1], pos)
            text, positions, pending = prefix + " " + text, first + positions, None
        elif re.fullmatch(r"(设置|SET) [A-Za-z_][A-Za-z0-9_-]* =", text):
            pending = text, positions, ordinal
            continue
        clause = parse_clause(text, frozenset())
        if not clause or clause.kind != "FACT" or type(clause.value) not in (str, int, bool):
            raise _error("CONDITION", pos)
        if (
            type(clause.value) is str
            and schedule_marker(clause.value)
            and clause.value not in {"UNKNOWN", "NOT_APPLICABLE"}
        ):
            raise _error("CONDITION", pos)
        key = clause.key
        if key in values:
            raise _error("REPEATED_CONDITION", refs[key][0], pos)
        conditions.append(text)
        values[key] = clause.value
        refs[key] = positions
    if not description or not conditions or pending:
        raise _error("INCOMPLETE_VERSION", choice.index)
    behavior = "\n".join([*shared, *description])
    condition = "\n".join(conditions)
    if max(len(behavior), len(condition)) > 2048:
        raise _error("TEXT_LIMIT", choice.index)
    return {
        "description": behavior,
        "condition": condition,
        "fields": values,
        "body_digest": canonical_hash([behavior, condition]),
        "condition_marker": marker,
        "evidence": refs,
    }


def _records(roots, scope, revision):
    rows = []
    for root in roots:
        prefix = f"{scope}-{_NAMESPACE[root.name]}-"
        for parent, shared in _functions(root):
            function = "F-" + prefix + parent.number.replace(".", "_")
            for child in parent.children:
                config = "C-" + prefix + child.number.replace(".", "_")
                choice = config + "." + revision
                if not TOKEN.fullmatch(choice) or len(rows) >= 10000:
                    raise _error("LIMIT", child.index)
                rows.append(
                    {
                        "row": child.index + 1,
                        "system": root.name,
                        "function": function,
                        "name": parent.name,
                        "local_function": parent.number,
                        "local_choice": child.number,
                        "configuration": config,
                        "choice": choice,
                        "choice_name": child.name,
                        "function_index": parent.index,
                        "first_version": parent.children[0].index,
                        "end": child.index + 1 + len(child.body),
                        **_contents(child, shared),
                    }
                )
    return rows


def read(path, key):
    document = source(path, "library", PROFILE, key).model_copy(
        update={"parser_version": PARSER_VERSION}
    )
    try:
        blocks, issues = read_chapter_blocks(document)
    except ArchiveGuardError as exc:
        raise Fault(exc.code) from exc
    if issues:
        refs = issues[0].evidence_ids
        raise _error("UNRESOLVED", *(b.locator.block_index for b in blocks if b.block_id in refs))
    if (
        not blocks
        or blocks[0].formatting != {"kind": "paragraph"}
        or not (match := _RELEASE.fullmatch(blocks[0].raw_text))
    ):
        raise _error("RELEASE", 0)
    # Withdrawn runs are absent from effective content but still need to
    # round-trip in the audit workbook. Reject unrepresentable cells now.
    for block in blocks:
        if not fits_cell(block.raw_text) or not fits_cell(" / ".join(block.locator.heading_path)):
            raise _error("TEXT_LIMIT", block.locator.block_index)
    scope, revision = match.groups()
    version = scope + "." + revision
    document = document.model_copy(
        update={"business_revision": version, "original_path": "library.docx"}
    )
    # Document revision participates in every source ID. Keep deleted fragments
    # in this audit inventory but never emit them as current candidate evidence.
    blocks = [
        b.model_copy(update={"block_id": source_block_id(document, b.locator)}) for b in blocks
    ]
    return {
        "document": document.model_dump(mode="json"),
        "version": version,
        "scope": scope,
        "profile": PROFILE,
        "blocks": [b.model_dump(mode="json") for b in blocks],
        "rows": _records(_outline(blocks), scope, revision),
    }


def candidate(document, blocks, row):
    def current(first, end):
        return tuple(b for b in blocks[first:end] if b.effective_status == "CURRENT")

    return CandidateSource(
        config_revision_id=row["choice"],
        document=document,
        function_heading=blocks[row["function_index"]],
        function_preamble=current(row["function_index"] + 1, row["first_version"]),
        configuration_heading=blocks[row["row"] - 1],
        body=current(row["row"], row["end"]),
    )


def check_release(store, details):
    """A published revision cannot acquire a different inventory or meaning."""

    def index(publication):
        return {r["choice"]: r for r in publication["rows"]}

    current = index(details)
    for (key,) in store.db.execute(
        "SELECT r.digest FROM releases r JOIN drafts d ON r.digest=d.digest WHERE d.kind='library'"
    ):
        prior = store.load(key)
        if prior.get("profile") != PROFILE or prior["version"] != details["version"]:
            continue
        old = index(prior)
        if current.keys() != old.keys():
            raise Fault("WORD_NEW_VERSION_REQUIRED")
        for key, item in current.items():
            before = old[key]
            if any(before[k] != item[k] for k in ("name", "choice_name", "body_digest")):
                raise _error("VERSION_CONFLICT", before["row"] - 1, item["row"] - 1)


def evidence(details, choice):
    """Include the effective and withdrawn blocks for one version and its parent."""
    if details.get("profile") != PROFILE:
        return []
    blocks = details["blocks"]
    if not choice:
        return blocks
    for row in details["rows"]:
        if row["choice"] == choice:
            return (
                blocks[row["function_index"] : row["first_version"]]
                + blocks[row["row"] - 1 : row["end"]]
            )
    return []
