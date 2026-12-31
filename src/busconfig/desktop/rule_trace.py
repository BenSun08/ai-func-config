"""Reconstruct the stages of reviewed experience on a pinned revision.

An impact check removes exactly one rule from an in-memory comparison.
Neither the hypothetical catalog nor the resulting draft may be published.
"""

from collections import defaultdict

from busconfig.desktop import experience
from busconfig.desktop.boundary import Fault
from busconfig.desktop.intake import needs_rebinding
from busconfig.desktop.library import catalog
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.rule_contracts import effect_functions
from busconfig.pipeline import run_pipeline
from busconfig.validation.constraints import OrderConstraints


def _in_scope(rule, context):
    return rule.in_scope(context.rule_scope, context.rule_as_of)


def _decisions(draft):
    return {
        a.function_id: {
            "demand": a.demand_state,
            "resolution": a.resolution,
            "choice": draft.plan.selections.get(a.function_id),
        }
        for a in draft.plan.assessments
    }


def _changes(before, after, targets=()):
    # A search can stop at a different explanation of the same
    # unselected group. Report this separately from a changed decision.
    differences = {k for k in before if before[k] != after[k]}
    changed = sorted(
        (
            k
            for k in differences
            if any(before[k][field] != after[k][field] for field in ("choice", "demand"))
        ),
        key=lambda k: (k not in targets, k),
    )
    return changed, len(differences) - len(changed)


def _incomplete(draft):
    if draft.decision.payload.parent_revision_id or draft.order.context.review:
        return "REVIEWED"
    issues = {i.code for i in draft.validation.issues}
    # A business conflict can be the effect being measured. A failed
    # independent reconstruction or a tied optimum cannot prove it.
    if not draft.preparation.completeness.complete or issues & {
        "INCOMPLETE_PREPARATION",
        "MISSING_ASSESSMENT_CONTEXT",
        "SOURCE_REPLAY_MISMATCH",
        "SNAPSHOT_MISMATCH",
        "ASSESSMENT_MISMATCH",
        "DEPENDENCY_REPLAY_MISMATCH",
        "COVERAGE_REPLAY_MISMATCH",
        "PREFERENCE_MISMATCH",
    }:
        return "INCOMPLETE"
    search = draft.plan.search
    if not search.complete or search.budget_exhausted or "SEARCH_LIMIT_REACHED" in issues:
        return "LIMIT"
    if (
        draft.plan.best_plan_count > 1
        or "AMBIGUOUS_CHOICE" in issues
        or any(a.resolution == "AMBIGUOUS_CHOICE" for a in draft.plan.assessments)
    ):
        return "AMBIGUOUS"
    return None


class RuleTrace:
    def __init__(self, store, header, draft):
        from busconfig.desktop import runs

        # Historical reads must reconstruct the generation that ran, even
        # after switching releases. This also rechecks the publication tests.
        context = runs.pinned(store, header["run"], historical=True)
        manifest, knowledge = context.manifest, context.knowledge
        key, rules = knowledge.experience, knowledge.rules
        if (
            canonical_hash(manifest) != header["manifest"]
            or manifest["library"] != header["library"]
            or manifest["budget"] != draft.plan.budget.model_dump(mode="json")
            or manifest["policy"] != draft.plan.discovery_policy
            or manifest["row_limit"] != draft.plan.row_limit
            or manifest["preparation_limit"] != draft.plan.preparation_limit
            or manifest["generation"] != draft.decision.payload.input_generation
            or canonical_hash(knowledge) != draft.plan.knowledge_hash
            or (not header["parent"] and manifest["linked"] != canonical_hash(draft.order))
        ):
            raise Fault("RUN_INPUTS_CHANGED")
        self.details, self.knowledge, self.draft = context.details, knowledge, draft
        self.manifest = manifest
        self.receipt = store.db.execute(
            "SELECT tested FROM drafts WHERE digest=?", (key,)
        ).fetchone()[0]
        self.rows_by_id = {row["编号"] + "." + row["版本"]: row for row in store.load(key)["rows"]}
        self.rules = {r.rule_revision_id: r for r in rules.rules}
        self.retrieved = defaultdict(list)
        for owner, packet in sorted(draft.preparation.packets.items()):
            for rule in packet.rules:
                self.retrieved[rule.rule_revision_id].append(owner)
        checked = [a for group in draft.preparation.assessments.values() for a in group]
        self.constraints = OrderConstraints(draft.order, knowledge, checked)
        branch = self.constraints.branch(draft.plan.selections)
        if (
            branch.edges != draft.plan.dependency_edges
            or branch.rules.derived_requirements != draft.plan.active_derived_requirements
        ):
            raise Fault("REPLAY_MISMATCH")
        self.final = branch.rules

    def _sources(self, key, refs):
        index = self.constraints.index
        projection = self.constraints.rule_context.schedule
        condition = projection.conditions.get(key) if projection else None
        blocks = {ref for ref in refs if ref in index.blocks}
        fields, concerns, exceptions = {}, set(), set()
        matched = projection.exception_evidence.get(key, ()) if projection else ()
        for ref in refs:
            if not (a := index.assertions.get(ref)):
                continue
            blocks.update(a.source_block_ids)
            if condition:
                for block in a.source_block_ids:
                    b = index.blocks[block]
                    path = f"{index.documents[b.document_id].role}.{a.property}"
                    if ref in projection.concerns:
                        concerns.add(block)
                    if (
                        path in condition.when
                        or path in condition.unless
                        or block in concerns
                        or ref in projection.reviewed
                    ):
                        reading = projection.reviewed.get(ref, a)
                        withheld = ref in index.withheld_wording
                        fields[block] = {
                            "field": path,
                            "value": None if withheld else reading.value,
                            "state": "UNRESOLVED" if withheld else reading.value_state.value,
                            "raw": a.raw_text,
                            "reviewed": ref in projection.reviewed,
                            "unit": b.formatting.get("unit"),
                        }
                        if ref in matched:
                            exceptions.add(block)
                            fields[block]["matched_exception"] = True

        def priority(ref):
            # A blocking cell on another sheet can explain a non-match
            # even when the engineer did not name it in the predicate.
            if ref in concerns:
                return -2, ref
            if ref in exceptions:
                return -1, ref
            item = fields.get(ref)
            if not item:
                return 2, ref
            attention = (
                item["state"] != "KNOWN" or item["reviewed"] or item["field"] in condition.unless
            )
            return 0 if attention else 1, ref

        for ref in sorted(blocks, key=priority):
            locator = index.blocks[ref].locator
            yield {"block": ref, "sheet": locator.sheet, "cell": locator.cells[0]} | fields.get(
                ref, {}
            )

    def _schedule(self, rule):
        if not rule.schedule:
            return {}
        key = rule.rule_revision_id
        projection = self.constraints.rule_context.schedule
        trigger = rule.schedule
        result = {
            "parents": list(trigger.parents),
            "owner": trigger.owner,
            "unless": self.rows_by_id[key]["例外"],
            "match": projection.outcomes.get(key) if projection else None,
            "hint": bool(projection and key in projection.hints.get(trigger.target, {})),
        }
        proof = self.draft.plan.pending_demand
        if proof and proof.rule_revision_id == key:
            result["retained"] = len(proof.common_choices)
            result["already_required"] = proof.already_required
            if proof.deferred:
                result["deferred"] = proof.deferred
        if not projection or rule.priority_category != "DERIVATION":
            return result
        facts = []
        for (revision, _), fact in projection.facts.items():
            if revision != key:
                continue
            assertions = self.constraints.index.assertions
            device = next(
                assertions[x].value
                for x in fact.assertion_ids
                if assertions[x].property == "Component ID"
            )
            facts.append(
                {
                    "device": device,
                    "fact": fact.fact_id,
                    "method": fact.resolution_method,
                    "assertions": len(fact.assertion_ids),
                }
            )
        return result | {"derived": facts[:8], "device_count": len(facts)}

    def rows(self):
        context = self.draft.order.context
        outcomes = {o.rule_revision_id: o for o in self.final.outcomes}
        applied = {e.rule_revision_id for e in self.final.effects}
        for key, rule in self.rules.items():
            outcome = outcomes.get(key)
            evidence = list(outcome.evidence_ids) if outcome else []
            sources = list(self._sources(key, evidence))
            row = self.rows_by_id[key]
            yield {
                "rule": key,
                "basis": rule.basis,
                "trigger": row["触发证据"],
                "effect": row["作用"],
                "target": row["目标功能"],
                "version": row["目标版本"],
                "receipt": self.receipt,
                "sources": sources[:8],
                "source_count": len(sources),
                "source": rule.source_ref,
                "author": rule.owner,
                "layer": rule.priority_category,
                "retrieved": self.retrieved[key],
                "in_scope": _in_scope(rule, context),
                "as_of": context.rule_as_of.isoformat(),
                "parent": row["前提版本"],
                "condition": outcome.outcome if outcome else None,
                "evidence": evidence[:64],
                "evidence_count": len(evidence),
                "excepted_by": sorted(
                    other for other in applied if key in self.rules[other].exceptions
                )
                if key in self.final.excepted_rule_revision_ids
                else [],
                "pending_exceptions": sorted(
                    other
                    for other, result in outcomes.items()
                    if result.outcome == "UNKNOWN" and key in self.rules[other].exceptions
                )
                if outcome and outcome.outcome == "TRUE" and key not in applied
                else [],
                "applied": key in applied,
                "impact": "UNMEASURED",
                **self._schedule(rule),
            }

    def _rejected(self, key):
        # This describes a recorded search branch. The report alone does not
        # certify the rejection or establish that a rule made a difference.
        for rejected in self.draft.plan.rejected_branches[:32]:
            choices = {c.function_id: c.config_revision_id for c in rejected.choices}
            branch = self.constraints.branch(choices)
            if any(e.rule_revision_id == key for e in branch.rules.effects):
                return list(rejected.reasons)
        return None

    def rerun(self, control):
        """Change only the rules for this R0. Neither plan can reach the store."""
        from busconfig.desktop.records import verify

        draft = self.draft
        verify(draft, self.knowledge)
        other = run_pipeline(
            draft.order,
            control,
            policy=draft.plan.discovery_policy,
            row_limit=draft.plan.row_limit,
            preparation_limit=draft.plan.preparation_limit,
            budget=draft.plan.budget,
            input_generation=draft.decision.payload.input_generation,
            decision_revision_id=draft.decision.decision_revision_id,
        )
        if (
            other.plan.order_content_hash != draft.plan.order_content_hash
            or other.plan.knowledge_hash != canonical_hash(control)
            or other.plan.discovery_policy != draft.plan.discovery_policy
            or other.plan.row_limit != draft.plan.row_limit
            or other.plan.preparation_limit != draft.plan.preparation_limit
            or other.plan.budget != draft.plan.budget
            or other.decision.payload.input_generation != draft.decision.payload.input_generation
            or other.decision.decision_revision_id != draft.decision.decision_revision_id
            or other.decision.payload.parent_revision_id
        ):
            raise Fault("REPLAY_MISMATCH")
        verify(other, control)
        return other

    def impact(self, key):
        if key not in self.rules:
            raise Fault("UNKNOWN_RULE")
        draft = self.draft
        result = {
            "rule": key,
            "revision": draft.decision.decision_revision_id,
            "impact": "UNVERIFIED",
        }
        if reason := _incomplete(draft):
            return result | {"reason": reason, "side": "ORIGINAL"}
        rest = tuple(r for ref, r in self.rules.items() if ref != key)
        consumers = sorted(
            r.rule_revision_id
            for r in rest
            if key in r.exceptions or (r.schedule and key in r.schedule.parents)
        )
        if consumers:
            return result | {"reason": "REFERENCED", "consumers": consumers}
        # The original release remains fixed. Use a distinct, non-published
        # identity for the diagnostic subset, retaining every other rule.
        reduced = self.knowledge.rules.model_copy(update={"rules": rest}) if rest else None
        control = catalog(
            self.knowledge.library,
            self.details,
            experience=canonical_hash(["without", self.knowledge.experience, key])
            if rest
            else None,
            rules=reduced,
        )
        other = self.rerun(control)
        if reason := _incomplete(other):
            return result | {"reason": reason, "side": "WITHOUT"}
        actual, alternative = _decisions(draft), _decisions(other)
        if actual.keys() != alternative.keys() or set(actual) != set(control.function_ids):
            return result | {"reason": "INCOMPLETE"}
        targets = effect_functions(self.rules[key].action)
        changed, diagnostics = _changes(actual, alternative, targets)
        rejected = self._rejected(key)
        witnessed = any(item.rule_revision_id == key for item in self.final.effects) or any(
            issue.code == "UNKNOWN_REQUIRED_FIELD" and issue.resolution_target == key
            for issue in self.final.issues
        )
        if changed and not witnessed and rejected is None:
            return result | {"reason": "UNWITNESSED"}
        return result | {
            "impact": "CHANGED" if changed else "UNCHANGED",
            "eligible": draft.validation.approval_eligible,
            "without_eligible": other.validation.approval_eligible,
            "rejected": rejected,
            "diagnostics_only": diagnostics,
            "changed": len(changed),
            "changes": [
                {
                    "function": k,
                    "target": k in targets,
                    "with": actual[k],
                    "without": alternative[k],
                }
                for k in changed[:20]
            ],
        }


def compare_release(store, key, revision=None):
    """Apply a tested draft to one historical R0 without rebinding or writing a revision."""
    from busconfig.desktop.library import validate_library

    state = store.state()
    if key != state["experience_draft"]:
        raise Fault("STALE_DRAFT")
    library = state["library"]
    details = validate_library(store, library)
    rules = experience.tested(store, key, details)
    return compare_tested(store, key, revision, details, rules)


def compare_tested(store, key, revision, details, rules):
    """Use only a verified release and project-local R0, never a reference answer."""
    from busconfig.desktop import records

    library = store.state()["library"]
    result = {"draft": key, "library": library, "impact": "UNVERIFIED"}
    if revision:
        header = records.summary(store, revision)
    else:
        header = next(records.baselines(store), None)
        if header is None:
            return result | {"reason": "NO_HISTORY"}
        revision = header["revision"]
        if not revision:
            raise Fault("INVALID_RUN")
    if header["library"] != library:
        raise Fault("WRONG_LIBRARY")
    original = records.load_draft(store, revision)
    context = original.order.context
    result.update(
        revision=revision,
        as_of=context.rule_as_of.isoformat(),
        rule_count=len(rules.rules),
        in_scope_count=sum(_in_scope(r, context) for r in rules.rules),
    )
    # Inconclusive history must still belong to a verified, completed run.
    trace = RuleTrace(store, header, original)
    # A retained, active rule cannot demonstrate coverage of a new or
    # edited row. Compare authored rows, ignoring their workbook positions.
    revised = {
        name
        for row in store.load(key)["rows"]
        if trace.rows_by_id.get(name := row["编号"] + "." + row["版本"]) != row
    }
    inactive = sorted(
        r.rule_revision_id
        for r in rules.rules
        if r.rule_revision_id in revised and not _in_scope(r, context)
    )
    result.update(
        previous=trace.knowledge.experience,
        manifest=header["manifest"],
        revised_count=len(revised),
        inactive_change_count=len(inactive),
    )
    if inactive:
        result["inactive_changes"] = inactive[:20]
    if reason := _incomplete(original):
        return result | {"side": "ORIGINAL", "reason": reason}
    if needs_rebinding(trace.manifest):
        return result | {"side": "ORIGINAL", "reason": "LEGACY"}
    candidate = catalog(library, details, experience=key, rules=rules)
    simulated = trace.rerun(candidate)
    if reason := _incomplete(simulated):
        return result | {"side": "DRAFT", "reason": reason}
    before, after = _decisions(original), _decisions(simulated)
    if before.keys() != after.keys() or set(before) != set(candidate.function_ids):
        return result | {"reason": "INCOMPLETE"}
    changed, diagnostics = _changes(before, after)
    lost = {k for k in changed if before[k]["choice"] and not after[k]["choice"]}
    gained = {k for k in changed if after[k]["choice"] and not before[k]["choice"]}
    changed.sort(key=lambda k: (k not in lost, k not in gained, k))
    revisions = {r.rule_revision_id for r in rules.rules}
    blockers = sorted(
        {
            i.resolution_target
            for i in simulated.validation.issues
            if i.code == "UNKNOWN_REQUIRED_FIELD" and i.resolution_target in revisions
        }
    )
    return result | {
        "impact": "CHANGED" if changed else "UNCHANGED",
        "eligible": original.validation.approval_eligible,
        "draft_eligible": simulated.validation.approval_eligible,
        "lost_eligibility": original.validation.approval_eligible
        and not simulated.validation.approval_eligible,
        "selected": len(original.plan.selections),
        "draft_selected": len(simulated.plan.selections),
        "lost": len(lost),
        "gained": len(gained),
        "missing": blockers[:20],
        "missing_count": len(blockers),
        "diagnostics_only": diagnostics,
        "changed": len(changed),
        "changes": [
            {"function": k, "original": before[k], "draft": after[k]} for k in changed[:20]
        ],
    }
