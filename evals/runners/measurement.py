"""Reconcile the Mica measurement inputs and verification records as plain data.

This module never invokes the matcher, planner or validator. The independent
scenario references determine correctness after the recorded evidence agrees.
"""

from collections import defaultdict

from evals.runners import local_evidence, native_evidence
from evals.runners.candidate_evidence import verify_candidates
from evals.runners.disposition import verify_disposition
from evals.runners.records import _check_digest, _identifier, _indexed, equal, key, require
from evals.runners.references import encode
from evals.runners.source_issues import unparsed_question


def preparation(receipt):
    verify_disposition(receipt)
    source = receipt["source"]
    prep, trace = source["preparation"], receipt["trace"]
    for field, wanted in (
        ("policy", trace["policy"]),
        ("row_limit", receipt["limit"]),
        ("limit", receipt["preparation_limit"]),
    ):
        equal(prep[field], wanted, "Different preparation settings")
    # The registered preparation limit exceeds this entire catalog.
    require(prep["limit"] >= len(source["knowledge"]["function_ids"]), "Partial preparation budget")
    equal(prep["pending_function_ids"], [], "Unvisited preparation frontier")
    inventory = prep["completeness"]
    complete = inventory["complete"]
    equal(inventory["supported_regions"], sorted(prep["packets"]), "Unknown prepared family")
    equal(inventory["mandatory_sections_found"], complete, "Missing mandatory preparation")
    equal(
        [inventory["mapped_columns"], inventory["unmapped_columns"]],
        [[], []],
        "Unexpected mappings",
    )
    problems = {i["code"] for i in source["report"]["issues"]}
    equal("INCOMPLETE_PREPARATION" in problems, not complete, "Wrong preparation disposition")
    if complete:
        require(not inventory["unsupported_regions"], "Unsupported preparation regions")
        require(not receipt["missing"], "Unreported fixed-pool gap")
    else:
        require(not receipt["search_complete"], "Completed search on incomplete inputs")
    unsupported = set(receipt["missing"])
    for item in prep["issues"]:
        if item["code"] == "MISSING_ASSESSMENT_CONTEXT":
            unsupported.update(item["evidence_ids"])
    equal(inventory["unsupported_regions"], sorted(unsupported), "Omitted preparation regions")


def _sources(library, definitions, citations):
    native = library["contents"]["library"]
    blocks = _indexed(native["source_blocks"], "block_id")
    entries = _indexed(native["configurations"], "config_revision_id")
    cited = _indexed(citations, "config_revision_id")
    equal(sorted(cited), sorted(definitions), "Incomplete candidate citations")
    for revision, definition in definitions.items():
        entry = entries[revision]
        citation = cited[revision]
        equal(citation["document"], native["document"], "Different definition document")
        for name in ("function_heading", "configuration_heading"):
            equal(citation[name], blocks[entry[name + "_id"]], "Wrong definition heading")
        equal(
            citation["body"], [blocks[i] for i in entry["body_block_ids"]], "Wrong definition body"
        )
        equal(
            citation.get("function_preamble", []),
            [blocks[i] for i in definition.get("parent_block_ids", [])],
            "Wrong parent definition",
        )


def packet(receipt, owner, packet, assignments, representatives):
    source = receipt["source"]
    order = source["order"]
    knowledge = source["knowledge"]
    context, options = packet["context"], packet["candidates"]
    _check_digest(options, "material_hash")
    equal(context["knowledge_snapshot_id"], knowledge["snapshot_id"], "Changed packet knowledge")
    equal(context["order_snapshot_id"], order["order_snapshot_id"], "Changed packet order")
    # Fresh, unreviewed Mica observations have no manual overrides, second
    # order, or independent signal bindings. Allocations are checked against
    # their full template in local_evidence.assignments.
    equal(context["schema_version"], order["schema_version"], "Different packet schema")
    equal(context["bindings"], [], "Unexpected packet bindings")
    for field in (
        "context",
        "registry",
        "clauses",
        "root_demands",
        "residual_demands",
        "demand_evidence",
        "linked_baselines",
        "source_issue_ids",
        "signal_ids",
        "behavior_domain",
        "reviewed_facts",
        "manual",
    ):
        require(field not in context, f"Unexpected packet {field}")
    family = {
        r["config_revision_id"]: r
        for r in knowledge["config_revisions"]
        if r["function_id"] == owner
    }
    retained = _indexed(options["candidates"], "config_revision_id")
    excluded = _indexed(
        [e["candidate"] for e in options.get("exclusions", [])], "config_revision_id"
    )
    equal(retained | excluded, family, "Packet differs from released definitions")
    ids = sorted(family)
    equal(
        options["search"],
        dict(
            searched_revision_ids=ids,
            unresolved_function_ids=[],
            nodes_visited=len(ids),
            complete=True,
            budget_exhausted=False,
            passes=[
                dict(method="KNOWN_FAMILY", limit=None, eligible_count=len(ids), revision_ids=ids)
            ],
        ),
        "Incomplete family search",
    )
    _sources(knowledge, family, options["sources"])
    citations = sorted(options["sources"], key=lambda s: s["config_revision_id"])
    equal(
        context["family_hash"], key([[family[i] for i in ids], citations]), "Different cited family"
    )
    equal(
        context["revision_hashes"],
        {i: key([knowledge["snapshot_id"], family[i], context.get("conditions", [])]) for i in ids},
        "Unbound family definition",
    )
    verify_candidates(packet, family, knowledge)
    delegated = _indexed(packet["assessments"], "config_revision_id")
    selected = source["plan"]["selections"].get(owner)
    require(not selected or selected in retained and selected in delegated, "Selected exclusion")
    checked = _indexed(source["preparation"]["assessments"][key(context)], "config_revision_id")
    for exclusion in options.get("exclusions", []):
        rev = exclusion["candidate"]["config_revision_id"]
        require(exclusion["comparisons"], "Missing reason for exclusion")
        for failure in exclusion["comparisons"]:
            require(
                failure["outcome"] == "FAIL" and failure["evidence_ids"], "Unsupported exclusion"
            )
            if rev in checked:
                require(
                    any(
                        c["outcome"] == "FAIL"
                        and c.get("decision_role", "REQUIRED_CONDITION") == "REQUIRED_CONDITION"
                        and c.get("operands", {}).get("target") == failure["target"]
                        and encode(c["operands"].get("candidate_value"))
                        == encode(failure["candidate_value"])
                        and encode(c["operands"].get("order_value"))
                        == encode(failure["order_value"])
                        and set(failure["evidence_ids"]) <= set(c["evidence_ids"])
                        for c in checked[rev]["checks"]
                    ),
                    "Excluded without the cited failure",
                )
    for field, name in (
        ("facts", "fact_id"),
        ("assertions", "assertion_id"),
        ("instances", "instance_id"),
        ("requirements", "requirement_id"),
        ("source_blocks", "block_id"),
        ("source_documents", "document_id"),
    ):
        originals = _indexed(order[field], name)
        for identifier, claim in _indexed(context.get(field, []), name).items():
            equal(claim, originals.get(identifier), "Different packet source")
    specs = _specifications(knowledge, family)
    equal(
        context.get("conditions", []),
        [specs[k] for k in sorted(specs)],
        "Changed comparison definitions",
    )
    for rev, assessment in checked.items():
        verify_fields(
            receipt, packet, family[rev], assessment, specs, assignments.get(owner), representatives
        )


def cell_ledger(order, observed, addresses, version):
    blocks = _indexed(order["source_blocks"], "block_id")
    clauses = _indexed(order["clauses"], "clause_id")
    groups = defaultdict(list)
    for ident, c in clauses.items():
        span = c["source_span"]
        equal(
            ident,
            _identifier("CLAUSE", order["order_snapshot_id"], version, span),
            "Wrong native span",
        )
        groups[span["block_id"]].append(c)
    equal(sorted(groups), sorted(blocks), "Missing native clause inventory")
    for block, entries in groups.items():
        entries.sort(key=lambda c: c["source_span"]["text_span"]["start"])
        raw = blocks[block]["raw_text"]
        end = 0
        for c in entries:
            span = c["source_span"]["text_span"]
            left, right = span["start"], span["end"]
            require(
                type(left) is int
                and type(right) is int
                and end <= left <= right <= len(raw)
                and not raw[end:left].strip()
                and raw[left:right] == c["raw_text"],
                "Discontinuous source clauses",
            )
            end = right
        require(not raw[end:].strip(), "Missing last source clause")
        address = addresses[entries[0]["clause_id"]]
        equal(
            observed["coverage"][address],
            dict(
                id=block,
                text=key(raw),
                length=len(raw),
                spans=len(entries),
                clause_ids=key([c["clause_id"] for c in entries]),
                clause_hash=key(entries),
                last=key(entries[-1]["raw_text"]),
            ),
            "Wrong native coverage",
        )


def _disabled_clause(clause, enabled, native_by_cell, blocks):
    """In this release only the v1 Mica vocabulary is switched off."""
    block = enabled["source_span"]["block_id"]
    primary = native_by_cell.get(block)
    scalar = {
        "Reset on CLEAR",
        "Mechanism",
        "Switch model",
        "Preferred lens",
        "Socket",
        "Current connection",
    }
    if (
        primary
        and primary["property"] in scalar
        and enabled["disposition"] != "IRRELEVANT"
        and blocks[block]["effective_status"] == "CURRENT"
    ):
        # These columns still carry their original field in the base grammar.
        expected = ("FACT", "PARSED", "native-field-v1")
    elif (enabled["template_id"] or "").startswith("mica."):
        # A Mica-specific description or loom annotation has no base template.
        expected = ("CONTEXT", "UNRESOLVED", None)
    else:
        # Historical, blank and ordinary controlled clauses are shared.
        equal(clause, enabled, "Unrelated clause changed under normalization")
        return
    kind, state, template = expected
    equal(
        [
            clause["kind"],
            clause["disposition"],
            clause["template_id"],
            clause["requirement_id"],
            clause["assertion_ids"],
        ],
        [kind, state, template, None, [primary["assertion_id"]] if primary else []],
        "Unsubstantiated base interpretation",
    )


def _interpretation_issues(contents, raw):
    expected = {i["issue_id"]: i for receipt in raw for i in receipt["issues"]}
    actual = _indexed(contents["issues"], "issue_id")
    for clause in contents["clauses"]:
        if clause["disposition"] != "UNRESOLVED":
            continue
        scope = contents["order_snapshot_id"]
        cid = clause["clause_id"]
        refs = sorted([cid, clause["source_span"]["block_id"]])
        code = "UNPARSED_REQUIREMENT"
        identifier = _identifier(code, scope, cid, refs)
        require(identifier in actual, "Missing unparsed requirement")
        item = actual[identifier]
        equal(
            item,
            dict(
                issue_id=identifier,
                code=code,
                scope=scope,
                resolution_target=cid,
                evidence_ids=refs,
                severity="BLOCKING",
                message=unparsed_question(clause),
            ),
            "Changed unparsed target",
        )
        expected[identifier] = item
    equal(actual, expected, "Different interpretation issues")
    equal(
        contents["unresolved_items"],
        [k for k, item in actual.items() if item["severity"] == "BLOCKING"],
        "Missing unresolved interpretation",
    )


def normalization(audit):
    native_evidence.parse_receipts(audit)
    order = audit["source"]["order"]
    arms = audit["normalization"]
    equal(sorted(arms), ["with", "without"], "Unexpected control population")
    raw = audit["native_receipts"]
    documents = _indexed([p["document"] for p in raw], "document_id")
    equal(documents, _indexed(order["source_documents"], "document_id"), "Wrong control documents")
    equal(
        _indexed([b for p in raw for b in p["source_blocks"]], "block_id"),
        _indexed(order["source_blocks"], "block_id"),
        "Wrong control cells",
    )
    original = _indexed([a for p in raw for a in p["assertions"]], "assertion_id")
    native_by_cell = {a["source_block_ids"][0]: a for a in original.values()}
    blocks = _indexed(order["source_blocks"], "block_id")
    for name, arm in arms.items():
        contents = arm["contents"]
        _interpretation_issues(contents, raw)
        equal(arm["native"], key(raw), "Control input changed")
        equal(contents["order_snapshot_id"], order["order_snapshot_id"], "Wrong control order")
        expected = dict(order["context"])
        if name == "without":
            expected.pop("language_profile", None)
        equal(contents["context"], expected, "Wrong control context")
        if name == "with":
            # The decision tables are checked separately by the loader.
            # Only native interpretation blockers belong to this control.
            original_issues = {
                i["issue_id"]: i
                for i in order["issues"]
                if i["issue_id"] in order.get("source_issue_ids", [])
                and i["code"] not in {"MULTIPLE_CONFIGS_FOR_FUNCTION", "SUBMISSION_REVIEW_REQUIRED"}
            }
            equal(
                _indexed(contents["issues"], "issue_id"),
                original_issues,
                "Different native interpretation blockers",
            )
            for field in ("assertions", "requirements", "clauses"):
                equal(contents[field], order[field], "Control differs from order interpretation")
        assertions = _indexed(contents["assertions"], "assertion_id")
        clauses = _indexed(contents["clauses"], "clause_id")
        requirements = _indexed(contents["requirements"], "requirement_id")
        for ref, native in original.items():
            equal(assertions.get(ref), native, "Missing source assertion")
        wanted = _indexed(order["clauses"], "clause_id")
        equal(sorted(clauses), sorted(wanted), "Lost control clauses")
        used = set(original)
        consumed = []
        for cid, clause in clauses.items():
            for field in ("raw_text", "source_span", "statement_scope", "subject_id"):
                equal(clause[field], wanted[cid][field], "Control changed a native span")
            if name == "without":
                _disabled_clause(clause, wanted[cid], native_by_cell, blocks)
            refs = clause["assertion_ids"]
            require(
                len(set(refs)) == len(refs) and set(refs) <= assertions.keys(),
                "Invalid control assertion",
            )
            for ref in refs:
                a = assertions[ref]
                require(
                    clause["source_span"]["block_id"] in a["source_block_ids"]
                    and a["subject_id"] == clause["subject_id"],
                    "Wrong control reference",
                )
            used.update(refs)
            rid = clause["requirement_id"]
            if rid:
                require(
                    rid in requirements and rid == _identifier("REQ", cid),
                    "Unbound control requirement",
                )
                equal(
                    sorted(requirements[rid]["source_assertion_ids"]),
                    sorted(refs),
                    "Different control assertions",
                )
                consumed.append(rid)
        if name == "without":
            for group, indexed, field in (
                ("requirements", requirements, "requirement_id"),
                ("assertions", assertions, "assertion_id"),
            ):
                originals = _indexed(order[group], field)
                for ref, item in indexed.items():
                    equal(item, originals.get(ref), "Rewritten base evidence")
        equal(sorted(used), sorted(assertions), "Extra control assertions")
        equal(sorted(consumed), sorted(requirements), "Wrong control requirements")


def _specifications(knowledge, family):
    # Conditions in the reviewed native definitions and explicitly configured
    # properties are the two sources of comparison semantics in this release.
    definitions = _indexed(knowledge["contents"]["attributes"]["definitions"], "attribute_code")
    specs = {}
    for revision in family.values():
        for s in revision.get("conditions", []):
            require(
                s["scope"] == "configuration" and s["applies_when"] is None,
                "Unsupported measurement scope",
            )
            equal(specs.setdefault(s["attribute_code"], s), s, "Inconsistent comparison definition")
        for path in revision["attributes"]:
            scope, _, name = path.partition("/")
            if name in definitions:
                definition = definitions[name]
                spec = {
                    k: definition[k]
                    for k in (
                        "attribute_code",
                        "value_type",
                        "comparison_operator",
                        "decision_role",
                        "unit",
                        "domain",
                    )
                }
                spec.update(scope=scope, applies_when=None, binding_fields=[])
                equal(specs.setdefault(name, spec), spec, "Inconsistent comparison definition")
    return specs


def _quantity(spec, raw):
    """A field suffix fixes the unit for a scalar. A supplied unit wins."""
    if type(raw) is dict:
        if set(raw) == {"unit", "value"} and type(raw["unit"]) is str and raw["unit"].strip():
            return raw["value"], raw["unit"]
        return raw, None
    unit = spec.get("unit")
    explicit = unit and (unit == "1" or spec["attribute_code"].endswith("_" + unit))
    return raw, unit if explicit else None


def _comparison(spec, pair):
    """Check membership in the registered operand domains before comparing values."""
    op, kind = spec["comparison_operator"], spec["value_type"]
    actual, expected = pair["order_value"], pair["candidate_value"]
    if spec.get("unit") != pair.get("order_unit") or (
        kind in {"INTEGER", "DECIMAL"} and spec.get("unit") is None
    ):
        return None, "UNIT_UNRESOLVED"
    domain = spec.get("domain") or []
    if (op, kind) == ("ONE_OF", "ENUM"):
        choices = [actual] if type(actual) is str else actual
        if (
            type(choices) is not list
            or not choices
            or not all(type(x) is str and x in domain for x in [*choices, expected])
            or len(choices) != len(set(choices))
        ):
            return None, "INVALID_CHOICE_DOMAIN"
        return expected in choices, op
    if (op, kind) == ("SEQUENCE_EQUALS", "ORDERED_SEQUENCE"):
        for sequence in (actual, expected):
            if (
                type(sequence) is not list
                or not sequence
                or any(
                    type(x) not in (bool, int, float) and not (type(x) is str and x.strip())
                    for x in sequence
                )
            ):
                return None, "SEQUENCE_UNRESOLVED"
        return encode(actual) == encode(expected), op
    types = {
        "BOOLEAN": (bool,),
        "INTEGER": (int,),
        "DECIMAL": (int, float),
        "STRING_ID": (str,),
        "ENUM": (str,),
    }
    require(op == "EQ" and kind in types, "Unsupported measured comparator")
    if type(expected) not in types[kind]:
        return None, "CANDIDATE_TYPE"
    if type(actual) not in types[kind] or (
        type(actual) is str and (not actual.strip() or not expected.strip())
    ):
        return None, "ORDER_OR_CANDIDATE_TYPE"
    if kind == "ENUM" and (actual not in domain or expected not in domain):
        return None, "OUTSIDE_DECLARED_DOMAIN"
    return actual == expected, op


def _operands(subject, target, spec, definition, facts, assignment, uncertain, support):
    required, refs = (assignment.fields, assignment.evidence) if assignment else ({}, set())
    knowledge = definition["attributes"].get("configuration/" + target)
    evidence = set(knowledge["evidence_ids"]) if knowledge else set()
    fact = facts.get((subject, target))
    state, value = "MISSING", None
    if fact:
        evidence.update([fact["fact_id"], *fact["assertion_ids"]])
        if subject not in uncertain:
            state = fact["value_state"]
            if state == "KNOWN":
                if support.intersection(fact["assertion_ids"]):
                    value = fact["value"]
                else:
                    state = "MISSING"
    if target in required:
        evidence.update(refs)
        if not fact:
            state, value = "KNOWN", required[target]
        elif state == "KNOWN" and encode(value) != encode(required[target]):
            state, value = "CONFLICT", None
    right = knowledge["value"] if knowledge else None
    right_state = knowledge["value_state"] if knowledge else "MISSING"
    value, observed_unit = _quantity(spec, value)
    pair = dict(
        target=target,
        order_state=state,
        order_value=value,
        candidate_state=right_state,
        candidate_value=right,
    )
    if spec.get("unit"):
        pair["candidate_unit"] = spec["unit"]
    if observed_unit is not None:
        pair["order_unit"] = observed_unit
    outcome = "UNKNOWN"
    if not spec:
        reason = "NO_REVIEWED_DEFINITION"
    elif state != "KNOWN":
        reason = "ORDER_" + state
    elif right_state != "KNOWN":
        reason = "CANDIDATE_" + right_state
    else:
        require(
            knowledge["review_state"] == "CONFIRMED" and knowledge["evidence_ids"],
            "Unreviewed comparison",
        )
        result, reason = _comparison(spec, pair)
        if result is not None:
            outcome = "PASS" if result else "FAIL"
    return pair, sorted(evidence), outcome, reason


def verify_fields(receipt, packet, definition, assessment, specs, assignment, representatives):
    context = packet["context"]
    revision = definition["config_revision_id"]
    owner = definition["function_id"]
    scopes = {i["instance_id"] for i in context["instances"] if i["function_id"] == owner} or {None}
    facts = {(f["subject_id"], f["property"]): f for f in context["facts"]}
    uncertain = {i["resolution_target"] for i in context["issues"] if i["code"] == "AMBIGUOUS_JOIN"}
    targets = set(specs) | (set(assignment.fields) if assignment else set())
    targets.update(k.removeprefix("configuration/") for k in definition["attributes"])
    assertions = _indexed(context.get("assertions", []), "assertion_id")
    support = set()
    originals = _indexed(receipt["source"]["order"]["clauses"], "clause_id")
    for excerpt in context.get("excerpts", []):
        c = excerpt["clause"]
        equal(c, originals.get(c["clause_id"]), "Different comparison clause")
        if (
            excerpt["role"] == "SUPPORT"
            and c["statement_scope"] == "CURRENT_ORDER"
            and c["disposition"] == "PARSED"
        ):
            support.update(c["assertion_ids"])
        template = c["template_id"] or ""
        if template in {"property-v1", "property-json-v1"} or (
            c["kind"] in {"FACT", "BEHAVIOR"} and template.startswith("mica.")
        ):
            targets.update(assertions[ref]["property"] for ref in c["assertion_ids"])
    for r in context["requirements"]:
        if r.get("composition") and packet["obligations"]:
            targets.discard(r["composition"]["interface_property"])
    checks = _indexed(assessment["checks"], "check_id")
    local_evidence.verify(
        receipt["components"],
        context,
        definition,
        assignment,
        support,
        scopes,
        specs,
        targets,
        checks,
        representatives,
    )
    version = receipt["components"]["candidate"]
    expected = {
        _identifier("CHECK", version, revision, subject, key): (subject, key)
        for subject in scopes
        for key in targets
    }
    equal(
        sorted(c["check_id"] for c in checks.values() if c.get("method") == "EXACT_FIELD"),
        sorted(expected),
        "Different fields or instances checked",
    )
    for ref, (subject, target) in expected.items():
        c = checks[ref]
        spec = specs.get(target, {})
        op = spec.get("comparison_operator", "EQ")
        equal(
            [
                c["config_revision_id"],
                c.get("instance_id"),
                c["comparator"],
                c["applicable"],
                c.get("decision_role", "REQUIRED_CONDITION"),
            ],
            [
                revision,
                subject,
                version + "/" + op,
                True,
                spec.get("decision_role", "REQUIRED_CONDITION"),
            ],
            "Different comparison scope",
        )
        pair, refs, outcome, reason = _operands(
            subject, target, spec, definition, facts, assignment, uncertain, support
        )
        equal(c["operands"], pair, "Different source or definition operand")
        equal(c["evidence_ids"], refs, "Different field references")
        equal(
            [c["outcome"], c["reason"], c.get("counterexample")],
            [outcome, reason, pair if outcome == "FAIL" else None],
            "Unsupported field result",
        )
    equal(assessment["issues"], context["issues"], "Different assessment issues")
    blocked = any(i["severity"] == "BLOCKING" for i in context["issues"])
    incomplete = any(
        c["outcome"] == "UNKNOWN"
        and c.get("decision_role", "REQUIRED_CONDITION") == "REQUIRED_CONDITION"
        for c in checks.values()
    )
    equal(
        assessment["evidence_sufficient"],
        not (blocked or incomplete),
        "Wrong assessment completeness",
    )
