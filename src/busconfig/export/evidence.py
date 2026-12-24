"""Offline evidence index. Only records from this revision may satisfy a citation."""

from collections import defaultdict
from typing import NamedTuple

from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.export.proof import CheckIndex
from busconfig.export.snapshot import Snapshot
from busconfig.persistence.records import Conflict
from busconfig.review.issue_references import IssueReferences, RuleKey


def literal(value):
    """Use typed JSON. Excel must not coerce strings into numbers or dates."""
    return canonical_json(value).decode()


def lines(values):
    return "\n".join(dict.fromkeys(str(v) for v in values if v is not None)) or None


def location(locator, span=None):
    if locator.kind == "xlsx":
        address = locator.sheet + "!" + ",".join(locator.cells)
    else:
        address = locator.xml_path + "\nBlock " + str(locator.block_index)
        if locator.table_path:
            address += " · Tables " + literal(locator.table_path)
        if locator.cell is not None:
            address += " · Cell " + literal(locator.cell)
    span = span or locator.text_span
    return f"{address} [{span.start},{span.end})" if span else address


def operands(value):
    if value is None:
        return {}
    return dict(
        target=value.target,
        order_value=literal(value.order_value),
        candidate_value=literal(value.candidate_value),
        order_state=value.order_state,
        candidate_state=value.candidate_state,
        order_unit=value.order_unit,
        candidate_unit=value.candidate_unit,
    )


class Citation(NamedTuple):
    """A workbook record, scoped by its role without changing its saved identifier."""

    kind: str
    identity: str


# Most evidence sets store just the original IDs. When several rows share an
# ID, restrict them to the roles the referring record can actually cite.
_DEMAND = {"ASSERTION", "CLAUSE", "SOURCE", "MAPPING_POLICY", "HUMAN", "LINK", "FACT"}
_COMPARISON = {"ASSERTION", "FACT", "SOURCE", "LIBRARY_SOURCE", "HUMAN"}
_CITATIONS = {
    "DEMAND": _DEMAND,
    "LINK": {"SOURCE", "MAPPING_POLICY"},
    "CHECK": _COMPARISON,
    "EXCLUSION": {"ASSERTION", "LIBRARY_SOURCE"},
    "COVERAGE": _COMPARISON,
    "OBLIGATION": {"ASSERTION"},
    "DEPENDENCY": {"ASSERTION", "RULE_FACT", "RULE_SOURCE"},
    "DEFINITION": {"LIBRARY_SOURCE"},
    "ATTRIBUTE": {"LIBRARY_SOURCE"},
    "REJECTED_BRANCH": {"DEFINITION"},
    "ASSERTION": {"SOURCE"},
    "FACT": {"ASSERTION"},
    "REQUIREMENT": {"ASSERTION"},
    "CLAUSE": {"SOURCE", "ASSERTION"},
    "RULE": {"RULE_SOURCE"},
    "RULE_FACT": {"FACT"},
    "REVIEW": {"HUMAN"},
    "MISSING_REQUIRED_SELECTION": {"FUNCTION"},
    "DEMAND_UNDETERMINED": {"FUNCTION"},
    "MISSING_ASSESSMENT_CONTEXT": {"FUNCTION"},
    "INCOMPLETE_PREPARATION": {"FUNCTION"},
    "UNSTABLE_DEPENDENCY": {"FUNCTION"},
    "SELECTION_CLEARED": {"DEFINITION"},
    "AMBIGUOUS_CHOICE": {"DEFINITION"},
    "PREFERENCE_MISMATCH": {"DEFINITION"},
    "UNJUSTIFIED_SELECTION": {"DEFINITION"},
    "EXCLUDED_FUNCTION_SELECTED": {"DEFINITION"},
    "UNVERIFIED_ORDER_SCOPE": {"DOCUMENT"},
    "SOURCE_REPLAY_MISMATCH": {"DOCUMENT"},
    "ALLOCATION_FIELD_CONFLICT": _COMPARISON | {"CHECK", "CLAUSE", "REQUIREMENT", "COMPOSITION"},
    "COMPOSITION_FAILED": _COMPARISON | {"MAPPING_POLICY", "COMPOSITION"},
    "SOURCE_CONFLICT": _DEMAND,
}


class Evidence:
    """Assign short keys for the workbook only. Keep every original ID in the index."""

    def __init__(self, snapshot: Snapshot, *, version):
        self.data = snapshot.artifacts
        proof = self.data.evidence
        self.order = proof.order
        self.plan = proof.plan
        self.prep = proof.preparation
        self.knowledge = self.data.knowledge
        self.content = self.knowledge.contents
        self.version = version
        self.typed_rules = version not in {"workbook-v1", "workbook-v2", "workbook-v3"}
        self.citations = IssueReferences(self.order, self.knowledge)
        self.rules = self.citations.rules
        self.rows = []
        self.keys = {}
        self.kinds = defaultdict(set)
        self.functions = {i.instance_id: i.function_id for i in self.order.instances}
        self.owners = {c.config_revision_id: c.function_id for c in self.knowledge.config_revisions}
        self.definitions = {c.config_revision_id: c for c in self.content.library.configurations}
        self.blocks = {
            b.block_id: b for b in (*self.order.source_blocks, *self.content.library.source_blocks)
        }
        self.assertions = {a.assertion_id: a for a in self.order.assertions}
        self.assessed = {}
        self.excluded = {}
        self.rejected = defaultdict(dict)
        self.rejected_without_choice = defaultdict(list)
        self._comparisons(snapshot)
        self._order_rows()
        self._library_rows()
        self._policies()
        self._review()
        # Resolve references after all source and comparison rows exist.
        for row in self.rows:
            row["evidence_keys"] = self.references(row.pop("refs"), origin=row["entry_kind"])
        # These two summaries only assert membership. They are not individual
        # links and do not select a role for a shared identifier.
        for record in (self.data.decision.payload, self.data.report):
            if set(record.evidence_ids) - self.kinds.keys():
                raise Conflict("UNKNOWN_EVIDENCE")

    def add(self, kind, identity=None, refs=(), **fields):
        key = None
        if identity is not None:
            index = Citation(kind, identity)
            roles = self.kinds[identity]
            if (
                kind in roles
                or (roles and not self.typed_rules)
                or (self.version == "workbook-v4" and kind != "RULE" and roles - {"RULE"})
            ):
                raise Conflict("DUPLICATE_EVIDENCE")
            roles.add(kind)
            key = self.keys[index] = f"E-{len(self.keys) + 1:03d}"
        self.rows.append(
            dict(entry_kind=kind, record_id=identity, evidence_key=key, refs=refs, **fields)
        )

    def edge_references(self, edge):
        key = Citation(edge.origin, edge.rule_revision_id)
        if edge.origin == "COMPOSITION":
            refs = [Citation("COMPOSITION", ref) for ref in edge.evidence_ids]
        else:
            refs = list(edge.evidence_ids)
        return key, refs

    @staticmethod
    def _comparison_references(ids, template):
        """One saved spelling can cite both a template and its actual order assertion."""
        if not template:
            return ids
        key, assertions = template
        refs = []
        for ref in ids:
            if ref != key:
                refs.append(ref)
                continue
            refs.append(Citation("COMPOSITION", key))
            if key in assertions:
                refs.append(Citation("ASSERTION", key))
        return refs

    def coverage_references(self, claim):
        ids = claim.result.evidence_ids
        if claim.verification_method != "CONNECTED_TRACE":
            return ids
        owner = self.owners[claim.config_revision_id]
        allocation = self.checks.allocations.get((owner, claim.requirement_id))
        if not allocation:
            raise Conflict("CHECK_MISMATCH")
        return self._comparison_references(ids, allocation)

    def issue_references(self, issue):
        if not self.typed_rules:
            return issue.evidence_ids
        return self.citations.resolve(issue, legacy=self.version == "workbook-v4")

    def _citation(self, ref, origin):
        if isinstance(ref, Citation):
            return ref
        if isinstance(ref, RuleKey):
            return Citation("RULE", ref.revision)
        roles = self.kinds.get(ref)
        if not roles:
            raise Conflict("UNKNOWN_EVIDENCE")
        # Authoring documents supply manifest provenance. A matching spelling
        # cannot turn a demand, comparison or issue into a document citation.
        choices = roles - {"RULE", "KNOWLEDGE"} or roles - {"RULE"} or roles
        if len(choices) > 1:
            choices = choices.intersection(_CITATIONS.get(origin, ()))
        if len(choices) != 1:
            raise Conflict("UNKNOWN_EVIDENCE")
        return Citation(next(iter(choices)), ref)

    def references(self, ids, *, origin=None):
        try:
            keys = list(dict.fromkeys(self.keys[self._citation(ref, origin)] for ref in ids))
        except KeyError:
            raise Conflict("UNKNOWN_EVIDENCE") from None
        return lines(" ".join(keys[i : i + 4]) for i in range(0, len(keys), 4))

    def locators(self, ids):
        blocks = {}
        for key in ids:
            if isinstance(key, Citation):
                if key.kind != "ASSERTION":
                    continue
                key = key.identity
            if key in self.assertions:
                for block in self.assertions[key].source_block_ids:
                    blocks[block] = self.blocks[block]
            elif key in self.blocks:
                blocks[key] = self.blocks[key]
        return lines(location(b.locator) for b in blocks.values())

    def _comparisons(self, snapshot):
        for owner, packet in sorted(self.prep.packets.items()):
            for blocked in packet.candidates.exclusions:
                cid = blocked.candidate.config_revision_id
                self.excluded[cid] = blocked
                for item in blocked.comparisons:
                    self.add(
                        "EXCLUSION",
                        function_id=owner,
                        config_revision_id=cid,
                        outcome=item.outcome,
                        comparator=item.comparator,
                        scope="HARD_PREFILTER",
                        refs=item.evidence_ids,
                        source_locator=self.locators(item.evidence_ids),
                        **operands(item),
                    )
            for record in self.prep.assessments[packet.context.context_hash]:
                self.assessed[record.config_revision_id] = record
                for issue in record.issues:
                    self.add(
                        "CANDIDATE_ISSUE",
                        function_id=owner,
                        config_revision_id=record.config_revision_id,
                        target=issue.resolution_target,
                        outcome=issue.code,
                        reason=issue.message,
                        refs=issue.evidence_ids,
                        scope="CANDIDATE",
                        detail=issue.issue_id,
                    )
            for item in packet.candidates.open_comparisons:
                self.add(
                    "OPEN_COMPARISON",
                    function_id=owner,
                    config_revision_id=item.config_revision_id,
                    target=item.attribute,
                    subject_id=item.instance_id,
                    reason=item.reason,
                    scope="PREFILTER",
                )
        self.checks = CheckIndex(snapshot, self.assessed)
        for item in sorted(
            self.checks.rows.values(), key=lambda c: (c.config_revision_id, c.check_id)
        ):
            refs = self._comparison_references(
                item.evidence_ids, self.checks.templates.get(item.check_id)
            )
            self.add(
                "CHECK",
                item.check_id,
                refs,
                config_revision_id=item.config_revision_id,
                function_id=self.owners[item.config_revision_id],
                scope="VALIDATION" if item.check_id in self.checks.report_ids else "CANDIDATE",
                outcome=item.outcome,
                method=item.method,
                comparator=item.comparator,
                role=item.decision_role,
                applicable=item.applicable,
                subject_id=item.instance_id,
                requirement_id=lines(item.requirement_ids),
                source_locator=self.locators(refs),
                reason=item.reason,
                verification_scope=item.verification_scope,
                detail=literal(item.counterexample) if item.counterexample is not None else None,
                **operands(item.operands),
            )
        for n, branch in enumerate(self.plan.rejected_branches, 1):
            key = order_id("REJECTED-BRANCH", n, branch)
            members = [choice.config_revision_id for choice in branch.choices]
            for choice in branch.choices:
                if self.owners.get(choice.config_revision_id) != choice.function_id:
                    raise Conflict("UNKNOWN_EVIDENCE")
                self.rejected[choice.config_revision_id][key] = branch
            if not members:
                for fid in branch.affected_functions:
                    self.rejected_without_choice[fid].append(key)
            self.add(
                "REJECTED_BRANCH",
                key,
                members,
                scope="REJECTED_COMBINATION",
                target=lines(branch.affected_functions),
                candidate_value=literal(branch.choices),
                outcome="REJECTED",
                reason=lines(branch.reasons),
            )
        for edge in self.plan.dependency_edges:
            key, refs = self.edge_references(edge)
            self.add(
                "DEPENDENCY",
                refs=(*refs, key),
                function_id=edge.source_function_id,
                target=edge.target_function_id,
                method=edge.origin,
                reason=edge.rule_revision_id,
            )
        for item in self.prep.allocations:
            self.add(
                "OBLIGATION",
                refs=(
                    *item.source_assertion_ids,
                    Citation("COMPOSITION", item.template_revision_id),
                )
                if item.template_revision_id
                else item.source_assertion_ids,
                function_id=item.function_id,
                requirement_id=item.requirement_id,
                target=item.clause_id,
                method=item.template_revision_id,
                reason=item.contribution_role,
            )
        for claim in self.plan.coverage_claims:
            result = claim.result
            self.add(
                "COVERAGE",
                refs=self.coverage_references(claim),
                config_revision_id=claim.config_revision_id,
                function_id=self.owners[claim.config_revision_id],
                requirement_id=claim.requirement_id,
                method=claim.verification_method,
                outcome=result.outcome,
                verification_scope=result.verification_scope,
                comparator=result.verifier_version,
                reason=claim.covered_behavior,
                applicable=result.applicable,
                detail=lines(result.unknowns),
            )

    def _order_rows(self):
        order = self.order
        self.add("ORDER", order.order_snapshot_id, scope="PINNED", target=self.data.state.order_id)
        for doc in self.data.source.documents:
            self.add(
                "DOCUMENT",
                doc.document_id,
                document_id=doc.document_id,
                scope=doc.role,
                version=doc.business_revision,
                method=doc.parser_version,
                detail=doc.byte_hash,
            )
        for source in order.context.selection_sources:
            for n, item in enumerate(source.rows, 2):
                self.add(
                    "INPUT_SELECTION",
                    function_id=item.function_id,
                    config_revision_id=item.config_revision_id,
                    document_id=source.document.document_id,
                    scope=source.scope,
                    version=source.document.business_revision,
                    source_locator=f"{source.sheet}!A{n}:C{n}",
                    excerpt=source.parent_demand,
                    reason=source.parent_order,
                    detail=lines((source.parent_knowledge, *source.parent_rules)),
                )
        for evidence in order.demand_evidence:
            self.add(
                "DEMAND",
                function_id=evidence.function_id,
                target=evidence.policy_id,
                refs=evidence.evidence_ids,
                source_locator=self.locators(evidence.evidence_ids),
            )
        for link in order.links:
            self.add(
                "LINK",
                link.link_id,
                link.evidence_ids,
                target=link.relationship,
                outcome=link.disposition,
                method=link.method,
                subject_id=link.source_entity_id,
                detail=link.target_entity_id,
                review_state=link.review_state,
            )
        for subject in sorted(set(self.functions) | {a.subject_id for a in order.assertions}):
            self.add("SUBJECT", subject, function_id=self.functions.get(subject))
        for block in order.source_blocks:
            self.add(
                "SOURCE",
                block.block_id,
                document_id=block.document_id,
                source_locator=location(block.locator),
                excerpt=block.raw_text,
                scope=block.effective_status,
                detail=literal(block.locator),
            )
        for item in order.clauses:
            span = item.source_span
            block = self.blocks[span.block_id]
            self.add(
                "CLAUSE",
                item.clause_id,
                (span.block_id, *item.assertion_ids),
                document_id=block.document_id,
                source_locator=location(block.locator, span.text_span),
                excerpt=item.raw_text,
                scope=item.statement_scope,
                outcome=item.disposition,
                target=item.kind,
                reason=item.basis,
                subject_id=item.subject_id,
                function_id=item.function_id,
                requirement_id=item.requirement_id,
                method=item.template_id,
                version=item.baseline_id,
            )
        for item in order.assertions:
            self.add(
                "ASSERTION",
                item.assertion_id,
                item.source_block_ids,
                document_id=lines(self.blocks[k].document_id for k in item.source_block_ids),
                source_locator=self.locators(item.source_block_ids),
                target=item.property,
                function_id=self.functions.get(item.subject_id),
                subject_id=item.subject_id,
                excerpt=item.raw_text,
                scope=item.statement_scope,
                method=item.origin,
                order_value=literal(item.value),
                order_state=item.value_state,
                review_state=item.review_state,
            )
        for item in order.facts:
            self.add(
                "FACT",
                item.fact_id,
                item.assertion_ids,
                function_id=self.functions.get(item.subject_id),
                subject_id=item.subject_id,
                target=item.property,
                order_value=literal(item.value),
                order_state=item.value_state,
                source_locator=self.locators(item.assertion_ids),
                method=item.resolution_method,
                review_state=item.review_state,
            )
        for item in (*order.requirements, *self.plan.active_derived_requirements):
            self.add(
                "REQUIREMENT",
                item.requirement_id,
                item.source_assertion_ids,
                requirement_id=item.requirement_id,
                scope=item.scope,
                reason=item.condition,
                excerpt=item.action,
                outcome=item.extraction_status,
                source_locator=self.locators(item.source_assertion_ids),
                detail=literal(
                    item.model_dump(
                        mode="json", include={"timing", "behavior", "composition", "property_keys"}
                    )
                ),
            )
        for item in order.issues:
            self.add(
                "SOURCE_ISSUE",
                item.issue_id,
                item.evidence_ids,
                target=item.resolution_target,
                scope=item.scope,
                reason=item.message,
                outcome=item.code,
            )

    def _library_rows(self):
        docs = self.content.inputs
        for doc in (docs.library, docs.attributes, docs.experience, docs.compositions):
            self.add(
                "KNOWLEDGE",
                doc.document_id,
                document_id=doc.document_id,
                version=doc.business_revision,
                scope=doc.role,
                method=doc.parser_version,
                detail=doc.byte_hash,
            )
        owners = {}
        for fid in self.knowledge.function_ids:
            self.add("FUNCTION", fid, function_id=fid)
        for config in self.knowledge.config_revisions:
            cid = config.config_revision_id
            parsed = self.definitions[cid]
            self.add(
                "DEFINITION",
                cid,
                sorted(config.definition_ids),
                config_revision_id=cid,
                function_id=config.function_id,
                version=config.revision,
                excerpt=config.behavior,
                reason=config.applicability,
                document_id=docs.library.document_id,
                source_locator=self.locators((parsed.configuration_heading_id,)),
                detail=config.lifecycle,
            )
            owners[parsed.function_heading_id] = (config.function_id, None)
            for bid in (parsed.configuration_heading_id, *parsed.body_block_ids):
                owners[bid] = (config.function_id, cid)
        for block in self.content.library.source_blocks:
            fid, cid = owners.get(block.block_id, (None, None))
            self.add(
                "LIBRARY_SOURCE",
                block.block_id,
                config_revision_id=cid,
                function_id=fid,
                scope=block.effective_status,
                excerpt=block.raw_text,
                document_id=block.document_id,
                source_locator=location(block.locator),
                detail=lines(block.locator.heading_path),
            )
        for item in self.content.attributes.assertions:
            if item.config_revision_id in self.owners:
                self.add(
                    "ATTRIBUTE",
                    refs=item.evidence_ids,
                    config_revision_id=item.config_revision_id,
                    function_id=item.function_id,
                    target=item.attribute_code,
                    scope=item.scope,
                    candidate_value=literal(item.value),
                    candidate_state=item.value_state,
                    candidate_unit=item.unit,
                    actor=item.reviewer,
                    review_state=item.review_state,
                    document_id=docs.attributes.document_id,
                    source_locator=location(item.sheet_locator),
                )

    def _policies(self):
        registry = defaultdict(list)
        for item in (*self.order.registry.aliases, *self.order.registry.completeness_policies):
            registry[item.source_ref].append(item)
        for key, items in sorted(registry.items()):
            self.add(
                "MAPPING_POLICY",
                key,
                detail=literal(items),
                function_id=lines(i.function_id for i in items),
                actor=lines(i.reviewer for i in items),
                scope=lines(i.layout_profile for i in items),
            )
        for rule in self.content.rules.rules:
            self.add(
                "RULE_SOURCE",
                rule.source_block_id,
                scope=rule.scope,
                document_id=self.content.rules.source.document_id,
                source_locator=location(rule.locator),
                version=rule.revision,
                excerpt=rule.basis,
                target=rule.source_ref,
            )
            self.add(
                "RULE",
                rule.rule_revision_id,
                (rule.source_block_id,),
                target=rule.rule_id,
                order_value=literal(rule.condition),
                candidate_value=literal(rule.action),
                actor=rule.reviewer,
                scope=rule.scope,
                version=rule.revision,
                role=rule.priority_category,
                review_state=rule.review_state,
                detail=literal(
                    rule.model_dump(
                        mode="json", include={"effective_from", "effective_through", "exceptions"}
                    )
                ),
            )
        for item in self.content.compositions:
            self.add(
                "COMPOSITION",
                item.template_revision_id,
                document_id=self.content.inputs.compositions.document_id,
                version=item.revision,
                target=item.template_id,
                source_locator=item.source_ref,
                method=item.verification_method,
                reason=item.verification_basis,
                review_state=item.review_state,
                actor=item.reviewer,
                excerpt=item.requirement_pattern,
            )
        cited = {ref for row in self.rows for ref in row["refs"]}
        if self.typed_rules and self.version != "workbook-v4":
            # A supplementary report can have a partial summary. A complete
            # citation on either retained issue still stands on its own.
            for record in (
                self.data.report,
                *self.data.decision.payload.issues,
                *self.data.report.issues,
            ):
                cited.update(self.citations.report_operands(record.evidence_ids))
        else:
            cited.update(self.data.report.evidence_ids)
        for fact in self.order.facts:
            key = order_id("RULE-FACT", self.order.context.rule_scope, fact.fact_id)
            if key in cited:
                self.add(
                    "RULE_FACT",
                    key,
                    (fact.fact_id,),
                    scope=self.order.context.rule_scope,
                    order_value=literal(fact.value),
                    order_state=fact.value_state,
                    target=fact.property,
                )

    def _review(self):
        review = self.order.context.review
        if not review:
            return
        self.add(
            "REVIEW", canonical_hash(review), [r.request_hash for r in review.active_records()]
        )
        for item in review.active_records():
            self.add(
                "HUMAN",
                item.request_hash,
                function_id=item.function_id,
                config_revision_id=getattr(item, "config_revision_id", None),
                target=type(item).__name__,
                reason=item.reason,
                actor=item.reviewer,
                version=item.source_revision_id,
                detail=literal(
                    item.model_dump(
                        mode="json",
                        exclude={
                            "request_hash",
                            "reason",
                            "reviewer",
                            "function_id",
                            "source_revision_id",
                            "schema_version",
                        },
                    )
                ),
            )
