"""Audit recorded clause-to-field witnesses against the pinned Mica release.

Only check provenance and the size of the lexical population. No ranking,
selection, contribution sign, or grade is computed here.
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
            if (
                exact_owner == catalog[rev]["function_id"]
                and (clause["function_id"] or fallback) == exact_owner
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
