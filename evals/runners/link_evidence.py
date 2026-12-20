"""Bind measured Mica v1 joins to the two original rows, before scoring.

These four layouts have no native component, signal or location column.
Consequently a shared reviewed identity or the same labelled, fully
scoped current endpoint is the only possible positive observation.
"""

import re
from collections import defaultdict
from itertools import combinations

from evals.runners.records import _identifier, _indexed, equal, require

_ENDPOINT = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+(?:@[A-Za-z0-9_-]+)?")


def _origins(order, cells, by_row, layouts):
    registry = order["registry"]
    aliases = {
        (a["layout_profile"], a["label"]): a for a in registry["aliases"] if a["location"] is None
    }
    policies = {(p["layout_profile"], p["subject"]): p for p in registry["completeness_policies"]}
    for row, fields in by_row.items():
        [bid] = [fields[k] for k in ("Device", "Component", "Item") if k in fields]
        label = cells[bid]["value"]
        label = label if isinstance(label, str) and label.strip() else None
        identity = layouts[bid], label
        alias = aliases.get(identity)
        policy = policies.get(identity) if "Fitted" in fields else None
        owner = label if label and re.fullmatch(r"F-[A-Z0-9][A-Z0-9_-]*", label) else None
        refs = {bid} if cells[bid]["value_state"] == "KNOWN" else set()
        for record in (alias, policy):
            if record:
                refs.add(record["source_ref"])
                require(
                    owner in (None, record["function_id"]), "Conflicting registered row identity"
                )
                owner = record["function_id"]
        endpoint = None
        connection = fields.get("Current connection")
        if connection and cells[connection]["value_state"] == "KNOWN":
            refs.add(connection)
            value = cells[connection]["value"]
            if isinstance(value, str) and _ENDPOINT.fullmatch(value):
                endpoint = value
        yield row, (alias and alias["entity_id"], label, endpoint, owner, refs)


def _relation(a, b):
    entity, label, endpoint, owner, _ = a
    other, name, pin, function, _ = b
    if entity and other and entity != other:
        return "REJECTED", "DISTINCT_COMPONENT_SCOPE"
    if owner and function and owner != function:
        return "REJECTED", "DISTINCT_FUNCTION_SCOPE"
    if entity and entity == other:
        return "ACCEPTED", "REVIEWED_ALIAS"
    if endpoint and pin and endpoint != pin:
        return "REJECTED", "DISTINCT_ENDPOINT"
    if endpoint and endpoint == pin and label == name:
        return "ACCEPTED", "SCOPED_ENDPOINT"
    return "UNCERTAIN", "INSUFFICIENT_SCOPE"


def verify_links(order, cells, entities):
    by_key = defaultdict(list)
    profiles = {d["document_id"]: d["layout_profile"] for d in order["source_documents"]}
    layouts = {b["block_id"]: profiles[b["document_id"]] for b in order["source_blocks"]}
    by_row = defaultdict(dict)
    for bid, claim in cells.items():
        by_row[claim["subject_id"]][claim["property"]] = bid
    origins = dict(_origins(order, cells, by_row, layouts))
    # Every instance is owned by the accepted component, even if its row
    # never had a join candidate. A demand is not an alias for its row.
    owners = defaultdict(set)
    for row, subject in entities.items():
        owner = origins[row][3]
        if owner:
            owners[subject].add(owner)
    expected = []
    for subject in sorted(set(entities.values())):
        names = owners[subject]
        expected.append(
            dict(
                instance_id=subject,
                scope=subject,
                function_id=next(iter(names)) if len(names) == 1 else None,
            )
        )
    equal(order["instances"], expected, "Wrong native instance scope or owner")
    for row, origin in sorted(origins.items()):
        for field, value in enumerate(origin[:3]):
            if value:
                by_key[field, value].append(row)
    pairs = set()
    for rows in by_key.values():
        require(len(rows) <= 128, "Unregistered Mica link scope")
        pairs.update(combinations(rows, 2))
    links = _indexed(order["links"], "link_id")
    require(len(links) == len(pairs), "Missing or extraneous native join")
    ambiguous = defaultdict(set)
    for left, right in pairs:
        a, b = origins[left], origins[right]
        ref = _identifier("LINK", order["order_snapshot_id"], left, right)
        status, method = _relation(a, b)
        evidence = a[-1] | b[-1]
        equal(
            links.get(ref),
            dict(
                link_id=ref,
                source_entity_id=left,
                target_entity_id=right,
                relationship="SAME_ORDER_ENTITY",
                method=method,
                disposition=status,
                review_state="UNREVIEWED",
                evidence_ids=sorted(evidence),
            ),
            "Different current row proof for link",
        )
        if status == "UNCERTAIN":
            for row in (left, right):
                ambiguous[entities[row]].update(evidence, [ref])
    return by_row, layouts, ambiguous, origins
