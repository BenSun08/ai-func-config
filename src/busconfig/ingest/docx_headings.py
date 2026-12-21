"""Check a retained Word outline against the levels allowed by its reader."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from busconfig.domain.contracts import (
    CatalogConfiguration,
    DocxLayoutProfile,
    ParseResult,
    SourceBlock,
)

LEVELS = range(1, 10)


@dataclass
class _Heading:
    block: SourceBlock
    children: list["_Heading"] = field(default_factory=list)


def catalog_function_ids(profile: DocxLayoutProfile) -> tuple[str, ...]:
    ids = tuple(sorted(f.function_id for f in profile.functions.values()))
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate DOCX function identity in the library layout")
    return ids


def configuration_conflicts(entries: list[tuple[CatalogConfiguration, str]]):
    """Report every conflicting occurrence before filtering by release membership."""
    return _conflicts(entries, prior_v2=False)


def _conflicts(entries, *, prior_v2):
    def declares_active(entry):
        if prior_v2:
            return (entry.lifecycle or "").casefold() == "active"
        return entry.declares_active

    revisions = Counter(entry.config_revision_id for entry, _ in entries)
    versions = Counter((entry.configuration_id, entry.revision) for entry, _ in entries)
    owners = defaultdict(set)
    active = Counter()
    for entry, owner in entries:
        owners[entry.configuration_id].add(owner)
        if declares_active(entry):
            active[entry.configuration_id] += 1

    for index, (entry, _) in enumerate(entries):
        if revisions[entry.config_revision_id] > 1:
            yield index, f"Repeated revision ID {entry.config_revision_id}."
        elif versions[entry.configuration_id, entry.revision] > 1:
            yield (
                index,
                f"Repeated configuration {entry.configuration_id} revision {entry.revision}.",
            )
        elif len(owners[entry.configuration_id]) > 1:
            yield index, f"Configuration {entry.configuration_id} has conflicting function owners."
        elif declares_active(entry) and active[entry.configuration_id] > 1:
            yield index, f"Multiple active revisions of configuration {entry.configuration_id}."


def _outline(library, functions, units, profile):
    roots, stack = [], []
    titles, names = {}, {}
    config_titles = set()
    found = set()
    for block in library.source_blocks:
        if block.formatting.get("kind") != "heading":
            continue
        depth = len(block.locator.heading_path)
        if not 1 <= depth <= min(len(LEVELS), len(stack) + 1):
            raise ValueError("Invalid DOCX outline depth")
        del stack[depth - 1 :]
        key = block.block_id
        if unit := units.get(key):
            # Equal text on a previous, closed heading is not the same occurrence.
            parent = next(
                (h.block for h in stack if h.block.block_id == unit.function_heading_id), None
            )
            if parent is None:
                raise ValueError("DOCX configuration refers to a closed function heading")
            # Even when the caller has no layout, the complete report
            # cannot give one title two IDs or one ID two different titles.
            if (
                titles.setdefault(unit.function_id, parent.raw_text) != parent.raw_text
                or names.setdefault(parent.raw_text, unit.function_id) != unit.function_id
            ):
                raise ValueError("DOCX function titles disagree with their identifiers")
            # A layout maps each nonblank title under one function to a
            # single revision. Reusing that key would repeat that revision.
            title = (unit.function_id, block.raw_text)
            if not block.raw_text.strip() or title in config_titles:
                raise ValueError("Invalid or repeated DOCX configuration title")
            config_titles.add(title)
            if profile is not None:
                function = profile.functions.get(parent.raw_text)
                entry = function.configurations.get(block.raw_text) if function else None
                if (
                    entry is None
                    or function.function_id != unit.function_id
                    or entry.model_dump() != unit.model_dump(include=set(type(entry).model_fields))
                ):
                    raise ValueError("DOCX configuration differs from its pinned catalog heading")
            found.add(key)
        if key in functions:
            found.add(key)
        heading = _Heading(block)
        (stack[-1].children if stack else roots).append(heading)
        stack.append(heading)
    if found != functions | units.keys() or functions.intersection(units):
        raise ValueError("Missing or overlapping DOCX heading references")
    return roots


def _counts(nodes, allowed, function_level):
    """For each possible last level, bound the function count of this sibling list."""
    # A heading closes all open levels >= its own. Children must be deeper,
    # and the following sibling must have an equal or smaller level.
    # The last child is therefore the shallowest. Checking the first
    # alone would let a later child be level with its own parent.
    prefix = {LEVELS.stop: (0, 0)}
    for node in nodes:
        children = (
            _counts(node.children, allowed, function_level)
            if node.children
            else {LEVELS.stop: (0, 0)}
        )
        choices = {}
        for level in allowed(node.block):
            below = [pair for n, pair in children.items() if n > level]
            left = [pair for n, pair in prefix.items() if n >= level]
            if below and left:
                here = int(level == function_level)
                choices[level] = (
                    here + min(lo for lo, _ in below) + min(lo for lo, _ in left),
                    here + max(hi for _, hi in below) + max(hi for _, hi in left),
                )
        if not choices:
            return {}
        prefix = choices
    return prefix


def validate_heading_tree(
    library: ParseResult, profile: DocxLayoutProfile | None, *, prior_v2=False
):
    """Require one consistent assignment of native levels across the whole outline."""
    if profile and (profile.profile_id, profile.role, profile.effective_content_policy) != (
        library.document.layout_profile,
        library.document.role,
        library.effective_content_policy,
    ):
        raise ValueError("DOCX layout differs from the source receipt")
    if profile is not None:
        catalog_function_ids(profile)
    conflicts = _conflicts([(u, u.function_id) for u in library.configurations], prior_v2=prior_v2)
    if first := next(conflicts, None):
        raise ValueError(f"Invalid DOCX configuration. {first[1]}")
    functions = {u.function_heading_id for u in library.configurations}
    units = {u.configuration_heading_id: u for u in library.configurations}
    if not units or len(units) != len(library.configurations):
        raise ValueError("Missing or repeated DOCX configuration heading")
    roots = _outline(library, functions, units, profile)
    counts = library.completeness.docx_structure
    if counts and not (
        len(functions) <= counts.source_function_headings
        and counts.source_configuration_headings
        == counts.extracted_configuration_units
        == len(units)
    ):
        raise ValueError("Invalid DOCX heading counts")
    # A standalone legacy report did not retain the numeric heading styles.
    # Test at most 36 fixed pairs. A published snapshot always supplies one.
    levels = (
        [(profile.function_level, profile.configuration_level)]
        if profile
        else combinations(LEVELS, 2)
    )
    for function, configuration in levels:

        def allowed(block):
            if block.block_id in units:
                return (configuration,)
            mapped = bool(block.raw_text.strip()) and (
                profile is None or block.raw_text in profile.functions
            )
            if block.block_id in functions:
                return (function,) if mapped else ()
            # An unreferenced function may have zero configurations. An
            # unreferenced configuration would make the report incomplete.
            return [n for n in LEVELS if n != configuration and (n != function or mapped)]

        # The inequalities form an acyclic graph. Two assignments can each
        # reach their componentwise maximum one heading at a time, raising
        # larger neighbours first. Each move changes the count by at most one.
        bounds = _counts(roots, allowed, function)
        if any(
            counts is None or lo <= counts.source_function_headings <= hi
            for lo, hi in bounds.values()
        ):
            return
    raise ValueError("DOCX heading levels, boundaries and counts disagree")
