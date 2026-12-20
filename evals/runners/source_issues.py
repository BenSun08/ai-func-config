"""Verify the questions and residuals caused by the registered Mica originals."""

from evals.runners.disposition import _source_rejections
from evals.runners.records import equal
from evals.runners.references import CATALOG

_DECISIONS = {
    "MULTIPLE_CONFIGS_FOR_FUNCTION": "Resolve duplicate selections in the original decision rows.",
    "SUBMISSION_REVIEW_REQUIRED": "Review submitted choices independently before applying them.",
}
_DECLARATIONS = {
    "UNPARSED_REQUIREMENT",
    "BASELINE_MISSING",
    "UNMAPPED_REQUIREMENT",
    "CATALOG_UNKNOWN_REQUIREMENT",
}
_DISPUTES = {"AMBIGUOUS_JOIN", "SOURCE_CONFLICT", "LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE"}


def _unassigned(order, entities, owners, cells):
    """Keep one question per row with projected facts but no catalog owner."""
    if "link_policy" not in order["context"]:
        return
    by_subject = {}
    for clause in order["clauses"]:
        row = clause["subject_id"]
        if clause["statement_scope"] == "CURRENT_ORDER" and owners[entities[row]] not in CATALOG:
            by_subject.setdefault(row, []).append(clause)
    pending = {}
    for row, clauses in by_subject.items():
        owner = owners[entities[row]]
        if any(
            (c["requirement_id"] or c["kind"] == "DEMAND") and c["function_id"] in (owner, None)
            for c in clauses
        ):
            continue
        facts = [
            c
            for c in clauses
            if c["kind"] == "FACT"
            and (
                c["template_id"] in {"property-v1", "property-json-v1"}
                or (c["template_id"] or "").startswith("mica.")
            )
        ]
        if not facts:
            continue
        [label] = [
            c
            for c in clauses
            if cells[c["source_span"]["block_id"]]["property"] in {"Item", "Device", "Component"}
        ]
        target = label["clause_id"]
        refs = {target}
        for item in [label, *facts]:
            refs.update(item["assertion_ids"], [item["source_span"]["block_id"]])
        code = "CATALOG_UNKNOWN_REQUIREMENT" if owner else "UNMAPPED_REQUIREMENT"
        question = (
            f"Which reviewed function covers the current observations for {owner}?"
            if owner
            else "Which reviewed function covers these current observations?"
        )
        pending[facts[0]["clause_id"]] = (
            dict(clause_id=target, code=code, function_id=owner, requirement_id=None),
            (code, target, sorted(refs), question),
        )
    for c in order["clauses"]:
        if c["clause_id"] in pending:
            yield pending[c["clause_id"]]


def unparsed_question(clause):
    return f"Confirm the intended requirement or purpose of this clause: {clause['raw_text']}"


def _declarations(order, entities, cells, covered):
    # There is no baseline in the registered inputs. A reference still
    # needs its own evidence and must never supply current requirements.
    equal(order.get("linked_baselines", []), [], "Unexpected linked baseline")
    owners = {i["instance_id"]: i["function_id"] for i in order["instances"]}
    unmatched = {
        a["assertion_id"]
        for a in cells.values()
        if a["property"] == "Fitted"
        and a["statement_scope"] == "CURRENT_ORDER"
        and a["value_state"] == "KNOWN"
        and a["value"] is True
    } - covered
    issues = []
    residuals = []
    fitment = []
    for clause in order["clauses"]:
        cid = clause["clause_id"]
        owner = clause["function_id"] or owners[entities[clause["subject_id"]]]
        original = [cid, clause["source_span"]["block_id"]]
        refs = sorted({*original, *clause["assertion_ids"]})
        if baseline := clause["baseline_id"]:
            issues.append(
                (
                    "BASELINE_MISSING",
                    baseline,
                    refs,
                    f"Supply the exact pinned baseline revision {baseline}.",
                )
            )
        if clause["disposition"] == "UNRESOLVED":
            code = "UNPARSED_REQUIREMENT"
            refs = sorted(original)
            question = unparsed_question(clause)
        elif clause["requirement_id"] or clause["kind"] == "DEMAND":
            if owner in CATALOG:
                continue
            code = "CATALOG_UNKNOWN_REQUIREMENT" if owner else "UNMAPPED_REQUIREMENT"
            question = (
                f"Which reviewed catalog function covers the demand for {owner}?"
                if owner
                else "Which reviewed catalog function covers this requirement?"
            )
        elif clause["template_id"] == "native-field-v1" and unmatched.intersection(
            clause["assertion_ids"]
        ):
            code = (
                "CATALOG_UNKNOWN_REQUIREMENT"
                if owner and owner not in CATALOG
                else "UNMAPPED_REQUIREMENT"
            )
            question = "Confirm the fitted component's identity and reviewed schedule coverage."
        else:
            continue
        issues.append((code, cid, refs, question))
        residual = dict(
            clause_id=cid, function_id=owner, code=code, requirement_id=clause["requirement_id"]
        )
        if clause["template_id"] == "native-field-v1":
            fitment.append(residual)
        else:
            residuals.append(residual)
    for residual, issue in _unassigned(order, entities, owners, cells):
        residuals.append(residual)
        issues.append(issue)
    equal(order.get("residual_demands", []), residuals + fitment, "Wrong native residual demands")
    return issues


def _disputes(order, conflicts, ambiguous):
    fields = {f["fact_id"]: f["property"] for f in order["facts"]}
    for target, refs in conflicts.items():
        if target in fields:
            question = (
                f"Confirm the current value of {fields[target]} "
                "for this device; the sources disagree."
            )
        else:
            question = f"Is {target} required? Resolve conflicting current applicability evidence."
        yield "SOURCE_CONFLICT", target, sorted(refs), question
    for target, refs in ambiguous.items():
        yield (
            "AMBIGUOUS_JOIN",
            target,
            sorted(refs),
            "Which device, location, controller endpoint or signal does this row describe?",
        )


def verify_source_issues(source, entities, cells, covered, conflicts, ambiguous):
    """No new source question can appear during preparation, search or validation."""
    order = source["order"]
    disputes = list(_disputes(order, conflicts, ambiguous))
    expected = [(*item, _DECISIONS[item[0]]) for item in _source_rejections(order)]
    expected.extend(_declarations(order, entities, cells, covered))
    expected.extend(disputes)
    native = _DISPUTES | _DECLARATIONS | _DECISIONS.keys()
    for stage in ("order", "preparation", "plan", "report"):
        reported = [
            (i["code"], i["resolution_target"], i["evidence_ids"], i["message"])
            for i in source[stage]["issues"]
            if stage == "order" or i["code"] in native
        ]
        equal(
            sorted(row[:3] for row in reported if row[0] in _DISPUTES),
            sorted(row[:3] for row in disputes),
            f"Wrong native dispute in {stage} (fact conflict, applicability or join)",
        )
        equal(sorted(reported), sorted(expected), f"Wrong native source issue in {stage}")
