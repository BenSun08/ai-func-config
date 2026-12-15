"""Audit recorded clause-to-field witnesses against the pinned Mica release.

Use the recorded order and library to verify provenance, pass priorities
and the retrieval cutoff. These proofs supply no selection or grade.
"""

import re
from collections import defaultdict

from evals.runners.references import digest, encode

_STOP = set("function required set when then false true and the for".split())


def _terms(text, broad):
    words = set(re.findall(r"[^\W_]+(?:[-_.][^\W_]+)*", text.casefold()))
    if broad:
        words |= {part for token in words for part in re.split("[-_.]", token) if len(part) > 1}
    return words - _STOP


def _fields(contents, revision, hints, blocks):
    owner = revision["function_id"]
    labels = [
        name
        for name, profile in contents["profile"]["functions"].items()
        if profile["function_id"] == owner
    ]
    yield (
        "identity",
        " ".join([owner, revision["configuration_id"], revision["config_revision_id"], *labels]),
    )
    yield "behavior", revision["behavior"]
    yield "applicability", revision["applicability"]
    yield "function_preamble", " ".join(blocks[b] for b in revision.get("parent_block_ids", []))
    for field, item in revision["attributes"].items():
        code = field.rsplit("/", 1)[-1]
        value = str(item["value"]) if item["value_state"] == "KNOWN" else ""
        yield field, f"{code} {value} {hints.get(code, '')}"


def vocabulary(knowledge, broad):
    contents = knowledge["contents"]
    hints = {
        d["attribute_code"]: d["order_evidence_hints"]
        for d in contents["attributes"]["definitions"]
    }
    blocks = {b["block_id"]: b["raw_text"] for b in contents["library"]["source_blocks"]}
    return {
        revision["config_revision_id"]: {
            field: _terms(text, broad) for field, text in _fields(contents, revision, hints, blocks)
        }
        for revision in knowledge["config_revisions"]
    }


def witnesses(clauses, lineage, exact_owner, fallback, catalog, words, broad):
    found = defaultdict(list)
    for clause in clauses:
        if clause["disposition"] == "IRRELEVANT" or not clause["raw_text"].strip():
            continue
        terms = _terms(clause["raw_text"], broad)
        origin = "sha256:" + digest(
            encode([lineage, clause["statement_scope"], clause["raw_text"]])
        )
        for rev, fields in words.items():
            matches = {
                (token, field) for field, tokens in fields.items() for token in terms & tokens
            }
            if exact_owner == catalog[rev]["function_id"] and (
                (clause["function_id"] or fallback) == exact_owner
                or exact_owner.casefold() in terms
            ):
                matches.add((exact_owner, "exact_owner"))
            for token, field in matches:
                found[rev].append(
                    dict(
                        clause_id=clause["clause_id"],
                        lineage_id=origin,
                        token=token,
                        candidate_field=field,
                    )
                )
    return found


def identity_sources(order, rows, representatives, functions, assertions):
    """Bind identity to reviewed native labels in the same accepted component."""
    registry = order["registry"]
    profiles = {d["document_id"]: d["layout_profile"] for d in order["source_documents"]}
    profile = {b["block_id"]: profiles[b["document_id"]] for b in order["source_blocks"]}
    by_entity = defaultdict(set)
    for row, clauses in rows.items():
        entity = representatives.get(row, row)
        fields = {
            assertions[ref]["property"]: assertions[ref]["value"]
            for c in clauses
            if c["statement_scope"] == "CURRENT_ORDER" and c["template_id"] == "native-field-v1"
            for ref in c["assertion_ids"]
        }
        labels = {fields[k] for k in ("Item", "Device", "Component") if k in fields}
        layout = profile[clauses[0]["source_span"]["block_id"]]
        for item in registry["aliases"]:
            if (
                item["layout_profile"] == layout
                and item["function_id"] == functions.get(entity)
                and item["label"] in labels
                and item["location"] == fields.get("Location")
            ):
                by_entity[entity].add(item["source_ref"])
        for item in registry["completeness_policies"]:
            if (
                item["layout_profile"] == layout
                and item["function_id"] == functions.get(entity)
                and item["subject"] in labels
            ):
                by_entity[entity].add(item["source_ref"])
    return by_entity


def check_search(search, limit, broaden, unknown=None):
    """Account for inspected revisions, including the nonmatching broad suffix."""
    if not isinstance(search, dict) or not isinstance(search.get("passes"), list):
        raise ValueError("Missing search passes")
    passes = search["passes"]
    expected = [("LEXICAL", limit)]
    if broaden:
        expected.append(("BROAD", 100))
    if len(passes) != len(expected):
        raise ValueError("Wrong search width")
    for stage, (method, bound) in zip(passes, expected, strict=True):
        if not isinstance(stage, dict) or set(stage) != {
            "method",
            "limit",
            "eligible_count",
            "revision_ids",
        }:
            raise ValueError("Invalid search pass")
        count = stage["eligible_count"]
        ids = stage["revision_ids"]
        if (
            stage["method"] != method
            or type(stage["limit"]) is not int
            or stage["limit"] != bound
            or type(count) is not int
            or count < 0
            or not isinstance(ids, list)
            or not all(isinstance(i, str) for i in ids)
            or len(set(ids)) != len(ids)
            or len(ids) != min(bound, count)
        ):
            raise ValueError("Incorrect query limits or incomplete pass")
    visited = passes[-1]["revision_ids"]
    complete = len(visited) == passes[-1]["eligible_count"]
    expected_search = dict(
        complete=complete,
        budget_exhausted=not complete,
        searched_revision_ids=sorted(visited),
        unresolved_function_ids=[unknown] if unknown else [],
        nodes_visited=len(visited),
        passes=passes,
    )
    if encode(search) != encode(expected_search):
        raise ValueError("Changed search accounting or scope")
    return visited


def _priority(revision, tokens, exact_owner):
    # Exact owner and identifier evidence take precedence over term overlap.
    # Repeating one token across several fields cannot improve its position.
    return (
        revision["function_id"] != exact_owner,
        revision["config_revision_id"].casefold() not in tokens,
        revision["configuration_id"].casefold() not in tokens,
        -len(tokens),
        revision["config_revision_id"],
    )


def _prove_prefix(stage, priorities):
    if stage["eligible_count"] != len(priorities):
        raise ValueError("Wrong search population")
    # The Mica catalog has 13 members. Check each recorded position against
    # every eligible rival, including all revisions outside the recorded K.
    for position, revision in enumerate(stage["revision_ids"]):
        if revision not in priorities:
            raise ValueError("Unmatched lexical candidate")
        if sum(p < priorities[revision] for p in priorities.values()) != position:
            raise ValueError("Unsupported position in retrieval pass")


def matched_prefix(search, catalog, narrow, wide=None, exact_owner=None):
    """Check rank witnesses and return only inspected matches, never the search tail."""
    lexical = {r: (0, _priority(catalog[r], tokens, exact_owner)) for r, tokens in narrow.items()}
    _prove_prefix(search["passes"][0], lexical)
    if wide is None:
        return search["passes"][0]["revision_ids"]
    # Broad search preserves the entire lexical order, even beyond the first
    # cutoff. Only new compound-token matches follow, then the catalog tail.
    priorities = {
        r: (1, _priority(catalog[r], tokens, exact_owner))
        for r, tokens in wide.items()
        if r not in lexical
    }
    priorities.update(lexical)
    scope = {r: priorities.get(r, (2, i)) for i, r in enumerate(catalog)}
    _prove_prefix(search["passes"][1], scope)
    return [r for r in search["passes"][1]["revision_ids"] if r in priorities]


def exploration_text(owner, order, rows, owners, representatives, functions, uncertain):
    """An unknown function is explored once across its scoped current evidence."""
    refs = {
        ref
        for demand in order.get("demand_evidence", [])
        if demand["function_id"] == owner
        for ref in demand["evidence_ids"]
    }
    subjects = {k for k, v in functions.items() if v == owner}
    subjects.update(
        representatives.get(row, row)
        for row, clauses in rows.items()
        if owner in owners[row]
        or any(c["clause_id"] in refs or c["source_span"]["block_id"] in refs for c in clauses)
    )
    selected = {row for row in rows if representatives.get(row, row) in subjects}
    competing = set()
    for link in order["links"]:
        endpoints = {link["source_entity_id"], link["target_entity_id"]}
        if link["disposition"] == "UNCERTAIN" and selected & endpoints:
            competing.update(endpoints - selected)
    ignored = {
        b["block_id"]
        for b in order["source_blocks"]
        if b["effective_status"] in {"DELETED", "SUPERSEDED"}
    }
    text = [owner]
    for row in sorted(selected | competing):
        entity = representatives.get(row, row)
        for clause in rows.get(row, []):
            if (
                clause["statement_scope"] != "CURRENT_ORDER"
                or clause["source_span"]["block_id"] in ignored
            ):
                continue
            if clause["function_id"] not in (owner, None):
                continue
            subject = clause["function_id"] or functions.get(entity)
            if clause["requirement_id"] and (row in competing or subject != owner):
                continue
            if (
                clause["disposition"] == "IRRELEVANT"
                and row not in competing
                and entity not in uncertain
            ):
                continue
            text.append(clause["raw_text"])
    return " ".join(text)


def exploratory_terms(text, fields, broad):
    tokens = _terms(text, broad)
    return {
        revision: overlap
        for revision, vocabulary in fields.items()
        if (overlap := tokens.intersection(set().union(*vocabulary.values())))
    }
