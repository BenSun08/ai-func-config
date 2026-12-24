"""Project one physical catalog row per revision and one row per open finding."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PureWindowsPath

from busconfig.domain.serialization import canonical_hash
from busconfig.export.evidence import Citation, Evidence, lines, literal, location
from busconfig.export.snapshot import Snapshot
from busconfig.knowledge.rule_contracts import effect_functions
from busconfig.persistence.exports import READ_VERSIONS, VERSION
from busconfig.persistence.records import Conflict
from busconfig.review.branch_history import rejected_dependencies


@dataclass(frozen=True)
class Report:
    snapshot: Snapshot
    results: list[dict]
    comparisons: list[dict]
    issues: list[dict]
    coverage: list[dict]
    manifest: list[dict]

    @property
    def tables(self):
        return self.results, self.comparisons, self.issues, self.coverage, self.manifest


def _status(item, selected, record, excluded):
    if selected:
        return "SELECTED"
    if item.demand_state == "NOT_REQUIRED":
        return "OUT_OF_SCOPE"
    if excluded or (record and any(c.proven_failure for c in record.checks)):
        return "FAILED_CHECK"
    if record is None:
        return "NOT_ASSESSED"
    return "NOT_CHOSEN" if record.eligible else "INCONCLUSIVE"


def _summary(status, checks, winner, questions, human, complete, joint_refs):
    required = [c for c in checks if c.decision_role == "REQUIRED_CONDITION"]
    if status == "SELECTED":
        basis = "审核员选定" if human else "决策选定"
        methods = lines(c.effective_method for c in required if c.independently_supported)
        return lines((basis, methods, None if complete else "独立验证依据不完整"))
    if status == "FAILED_CHECK":
        failures = lines(
            (c.operands.target if c.operands else c.reason or c.comparator)
            for c in required
            if c.proven_failure
        )
        if not failures and any(c.check_id in joint_refs for c in checks):
            return "预筛排除，联合条件待核对"
        return lines(("必要条件不符", failures))
    if status == "OUT_OF_SCOPE":
        return "本订单无需此功能"
    if status == "NOT_CHOSEN" and winner:
        return f"局部检查通过，{'审核员' if human else '本次决策'}选用 {winner}"
    return lines(
        (
            {
                "NOT_CHOSEN": "局部检查通过，仍待定案",
                "NOT_ASSESSED": "未完成评估",
                "INCONCLUSIVE": "尚无充分证据",
            }[status],
            lines(questions),
        )
    )


def _rejection(branch):
    # The conflict belongs to this specific combination. A member may
    # still be a valid winner with a different partner.
    choices = " + ".join(c.config_revision_id for c in branch.choices)
    affected = ", ".join(branch.affected_functions)
    return " · ".join(filter(None, ("组合被拒", choices, affected, ", ".join(branch.reasons))))


class Projection:
    def __init__(self, snapshot: Snapshot, *, version=VERSION):
        if version not in READ_VERSIONS:
            raise Conflict("VERSION_MISMATCH")
        self.version = version
        self.snapshot = snapshot
        self.ev = Evidence(snapshot, version=version)
        self.data = snapshot.artifacts
        self.payload = self.data.decision.payload
        self.plan = self.ev.plan
        self.order = self.ev.order
        self.selections = self.payload.selections
        self.states = {a.function_id: a for a in self.payload.assessments}
        if set(self.states) != set(self.ev.knowledge.function_ids):
            raise Conflict("ASSESSMENT_MISMATCH")
        self.review = defaultdict(list)
        if human := self.order.context.review:
            for item in human.active_records():
                self.review[item.function_id].append(item)
        self.issue_keys = defaultdict(list)
        self.issues_for = defaultdict(list)
        self.mapping = defaultdict(set)
        self.issue_refs = defaultdict(list)
        for residual in self.order.residual_demands:
            if residual.function_id in self.states:
                self.mapping[residual.clause_id].add(residual.function_id)
                if residual.requirement_id:
                    self.mapping[residual.requirement_id].add(residual.function_id)
        for instance in self.order.instances:
            if instance.function_id is not None:
                self.mapping[instance.instance_id].add(instance.function_id)
        for row in self.ev.rows:
            if row["record_id"] and row.get("function_id") in self.states:
                self.mapping[row["record_id"]].add(row["function_id"])
        for fid, packet in self.ev.prep.packets.items():
            for req in packet.context.requirements:
                self.mapping[req.requirement_id].add(fid)
        for req in self.order.requirements:
            self.mapping[req.requirement_id].update(self.mapping[req.scope])
        for item in self.ev.prep.allocations:
            self.mapping[item.requirement_id].add(item.function_id)
        for item in self.plan.active_derived_requirements:
            for rule in self.ev.content.rules.rules:
                if (
                    literal(rule.action) == item.action
                    and literal(rule.condition) == item.condition
                ):
                    self.mapping[item.requirement_id].add(rule.action.function_id)

    def build(self) -> Report:
        problems = list(self._issues())
        rows = list(self._results())
        coverage = list(self._coverage())
        metadata = list(self._manifest(len(problems), len(coverage)))
        return Report(self.snapshot, rows, self.ev.rows, problems, coverage, metadata)

    def _issue_scope(self, item, refs):
        """Keep rule targets and citations out of the ordinary subject lookup."""
        target = item.resolution_target
        sources = {ref for ref in refs if isinstance(ref, str)}
        if self.ev.typed_rules:
            if item.code == "MISSING_RULE_CONTEXT":
                return set(), sources
            rule = self.ev.rules.get(target)
            if (
                item.code == "UNKNOWN_REQUIRED_FIELD"
                and rule is not None
                and rule.source_block_id in sources
            ):
                # The planner also asks applicability questions with this
                # code. Only the rule question cites its knowledge row.
                return effect_functions(rule.action), sources
        owners = {target} if target in self.states else set(self.mapping[target])
        if not owners:
            for ref in sources:
                owners.update(self.mapping[ref])
                if ref in self.states:
                    owners.add(ref)
        return owners, sources | {target}

    def _issues(self):
        unique = {}
        messages = defaultdict(dict)
        history = {}
        if self.version != "workbook-v1":
            basis = {"workbook-v2": "id", "workbook-v3": "id_or_source"}.get(self.version, "source")
            history = rejected_dependencies(self.data.evidence, basis=basis)
        for origin, items in (
            ("DECISION", self.payload.issues),
            ("VALIDATION", self.data.report.issues),
        ):
            for item in items:
                previous = unique.setdefault(item.issue_id, item)
                # The issue identity binds the finding, not the wording
                # used by each independent producer to describe it.
                if previous.model_dump(exclude={"message"}) != item.model_dump(exclude={"message"}):
                    raise Conflict("ISSUE_MISMATCH")
                messages[item.issue_id][origin] = item.message
        for n, item in enumerate(
            sorted(unique.values(), key=lambda i: (i.severity, i.code, i.issue_id)), 1
        ):
            key = f"I-{n:03d}"
            descriptions = messages[item.issue_id]
            if len(set(descriptions.values())) > 1:
                detail = "\n".join(f"{origin} · {text}" for origin, text in descriptions.items())
                item = item.model_copy(update={"message": detail})
            if note := history.get(item.issue_id):
                item = item.model_copy(update={"message": lines((note, item.message))})
            refs = self.ev.issue_references(item)
            owners, subjects = self._issue_scope(item, refs)
            for source in subjects:
                self.issue_refs[source].append(key)
            configs = [
                c.config_revision_id
                for c in self.ev.knowledge.config_revisions
                if c.function_id in owners
            ]
            for fid in owners:
                self.issues_for[fid].append(item)
                self.issue_keys[fid].append(key)
            reqs = [
                r.requirement_id
                for r in (*self.order.requirements, *self.plan.active_derived_requirements)
                if r.requirement_id in subjects
            ]
            keys = self.ev.references(refs, origin=item.code)
            yield dict(
                severity=item.severity,
                code=item.code,
                message=item.message,
                resolution_target=item.resolution_target,
                evidence_keys=keys,
                link_count=len(keys.split()) if keys else 0,
                origin=lines(descriptions),
                issue_key=key,
                function_id=lines(sorted(owners)),
                config_revision_ids=lines(configs),
                requirement_id=lines(reqs),
                issue_id=item.issue_id,
                scope=item.scope,
            )

    def _demand(self, fid):
        state = self.states[fid]
        refs = []
        reasons = []
        for demand in self.order.demand_evidence:
            if demand.function_id == fid:
                refs.extend(demand.evidence_ids)
                reasons.append(demand.policy_id)
        for edge in self.plan.dependency_edges:
            if edge.target_function_id == fid:
                reasons.append(f"{edge.source_function_id} → {edge.rule_revision_id}")
                key, evidence = self.ev.edge_references(edge)
                refs.extend((key, *evidence))
        for req in (*self.order.requirements, *self.plan.active_derived_requirements):
            if fid in self.mapping[req.requirement_id]:
                refs.append(Citation("REQUIREMENT", req.requirement_id))
                if state.demand_state != "NOT_REQUIRED":
                    reasons.append(req.action)
        return lines(reasons) or lines(state.unresolved_questions), refs

    def _results(self):
        joint_refs = {
            ref
            for issue in self.payload.issues
            if issue.code == "ALLOCATION_FIELD_CONFLICT"
            for ref in issue.evidence_ids
        }
        for config in sorted(
            self.ev.knowledge.config_revisions,
            key=lambda c: (
                {"REQUIRED": 0, "UNDETERMINED": 1, "NOT_REQUIRED": 2}[
                    self.states[c.function_id].demand_state
                ],
                c.function_id,
                c.config_revision_id,
            ),
        ):
            fid, cid = config.function_id, config.config_revision_id
            assessment = self.states[fid]
            winner = self.selections.get(fid)
            selected = winner == cid
            record = self.ev.assessed.get(cid)
            status = _status(assessment, selected, record, cid in self.ev.excluded)
            state = "SELECTED" if selected else "NOT_SELECTED"
            if not winner and assessment.demand_state != "NOT_REQUIRED":
                state = "UNRESOLVED"
            local_checks = record.checks if record else ()
            validated = self.ev.checks.validated[cid]
            complete = self.ev.checks.complete(cid)
            checked = validated if selected else local_checks
            differences = lines(
                (c.operands.target if c.operands else c.reason or c.comparator) + " · " + c.outcome
                for c in checked
                if c.decision_role == "REQUIRED_CONDITION" and c.outcome in ("FAIL", "UNKNOWN")
            )
            grade = "REVIEW_REQUIRED"
            if status in ("FAILED_CHECK", "INCONCLUSIVE") or assessment.resolution in (
                "CONFLICT",
                "NO_MATCH_FOUND",
                "LIBRARY_GAP_CONFIRMED",
            ):
                grade = "INSUFFICIENT_OR_CONFLICTING"
            elif self.data.report.approval_eligible and (
                status == "OUT_OF_SCOPE" or selected and record and record.eligible and complete
            ):
                grade = "COMPLETE_SUPPORTED"
            definition = self.ev.definitions[cid]
            header = self.ev.blocks[definition.function_heading_id]
            review = self.review[fid]
            choice = next(
                (
                    c
                    for c in (
                        self.order.context.review.choices if self.order.context.review else ()
                    )
                    if c.function_id == fid
                ),
                None,
            )
            reason = _summary(
                status,
                checked,
                winner,
                assessment.unresolved_questions,
                choice,
                complete,
                joint_refs,
            )
            rejected = self.ev.rejected[cid]
            if rejected and not selected:
                detail = _rejection(next(iter(rejected.values())))
                more = (
                    f"另有 {len(rejected) - 1} 条组合记录，见比对证据"
                    if len(rejected) > 1
                    else None
                )
                reason = lines((reason, detail, more))
            demand, refs = self._demand(fid)
            yield dict(
                function_id=fid,
                config_revision_id=cid,
                selection_state=state,
                candidate_status=status,
                demand_state=assessment.demand_state,
                selected=selected,
                symbol="●" if selected else "?" if state == "UNRESOLVED" else "×",
                decision_summary=reason,
                evidence_grade=grade,
                issue_keys=lines(self.issue_keys[fid]),
                critical_differences=differences,
                missing_conflicts=lines(
                    i.message for i in self.issues_for[fid] if i.severity == "BLOCKING"
                ),
                demand_basis=demand,
                demand_keys=self.ev.references(refs, origin="DEMAND"),
                evidence_keys=self.ev.references(
                    [
                        Citation("DEFINITION", cid),
                        *(Citation("CHECK", c.check_id) for c in local_checks),
                        *(Citation("CHECK", c.check_id) for c in validated),
                        *(Citation("REJECTED_BRANCH", key) for key in rejected),
                        *(
                            Citation("REJECTED_BRANCH", key)
                            for key in self.ev.rejected_without_choice[fid]
                        ),
                    ]
                ),
                source_locator=location(
                    self.ev.blocks[definition.configuration_heading_id].locator
                ),
                review_state="REVIEWED_INPUT" if review else "NO_ACTIVE_REVIEW",
                reviewer=lines(r.reviewer for r in review),
                review_reason=lines(r.reason for r in review),
                resolution=assessment.resolution,
                function_heading=header.raw_text,
                configuration_id=config.configuration_id,
                revision=config.revision,
                issue_ids=lines(i.issue_id for i in self.issues_for[fid]),
                document_id=header.document_id,
            )

    def _verified(self, link):
        # A connected verdict has no separate applicability bit. Its proof is
        # the joint EVENT_TRACE row for this specific participant in the report.
        result = link.result
        if result.outcome != "PASS" or result.applicable is False or result.unknowns:
            return False
        if not self.ev.checks.complete(link.config_revision_id):
            return False
        if any(i.code == "COVERAGE_REPLAY_MISMATCH" for i in self.data.report.issues):
            return False
        checks = [
            c
            for c in self.ev.checks.validated[link.config_revision_id]
            if c.decision_role == "REQUIRED_CONDITION" and c.independently_supported
        ]
        if link.verification_method == "CONNECTED_TRACE":
            return any(
                c.method == "EVENT_TRACE"
                and c.outcome == "PASS"
                and c.applicable is True
                and link.requirement_id in c.requirement_ids
                and c.comparator == result.verifier_version
                and c.verification_scope == result.verification_scope
                and set(c.evidence_ids) == set(result.evidence_ids)
                for c in checks
            )
        if link.verification_method != "INDEPENDENT_LOCAL_CHECKS" or result.applicable is not True:
            return False
        local = self.ev.assessed.get(link.config_revision_id)
        return bool(local and local.eligible)

    def _coverage(self):
        claims = defaultdict(list)
        for item in self.plan.coverage_claims:
            claims[item.requirement_id].append(item)
        for kind, items in (
            ("ORIGINAL", self.order.requirements),
            ("DERIVED", self.plan.active_derived_requirements),
        ):
            for req in items:
                key = req.requirement_id
                links = claims[key]
                owners = self.mapping[key] | {self.ev.owners[c.config_revision_id] for c in links}
                winners = [self.selections[f] for f in sorted(owners) if f in self.selections]
                passed = {c.config_revision_id for c in links if self._verified(c)}
                if passed - set(winners):
                    raise Conflict("COVERAGE_MISMATCH")
                state = "UNKNOWN"
                if passed:
                    state = "VERIFIED" if len(owners) == len(passed) == len(links) else "PARTIAL"
                refs = [
                    *(Citation("ASSERTION", ref) for ref in req.source_assertion_ids),
                    *(Citation("CHECK", ref) for ref in self.ev.checks.by_obligation[key]),
                    *(r for c in links for r in self.ev.coverage_references(c)),
                ]
                yield dict(
                    entry_kind=kind,
                    requirement_id=key,
                    action=req.action,
                    condition=req.condition,
                    function_id=lines(sorted(owners)),
                    config_revision_ids=lines(winners),
                    covered_revisions=lines(sorted(passed)),
                    coverage_state=state,
                    method=lines(c.verification_method for c in links),
                    evidence_keys=self.ev.references(refs, origin="COVERAGE"),
                    scope=req.scope,
                    timing=req.timing,
                    extraction_status=req.extraction_status,
                    source_locator=self.ev.locators(req.source_assertion_ids),
                    issue_keys=lines(i for f in sorted(owners) for i in self.issue_keys[f]),
                )
        clauses = {c.clause_id: c for c in self.order.clauses}
        for residual in self.order.residual_demands:
            clause = clauses[residual.clause_id]
            span = clause.source_span
            yield dict(
                entry_kind="RESIDUAL",
                requirement_id=residual.requirement_id,
                action=clause.raw_text,
                function_id=residual.function_id,
                coverage_state="UNKNOWN",
                extraction_status=residual.code,
                issue_keys=lines(self.issue_refs[clause.clause_id]),
                scope=clause.statement_scope,
                evidence_keys=self.ev.references(
                    [Citation("CLAUSE", clause.clause_id), span.block_id, *clause.assertion_ids],
                    origin="CLAUSE",
                ),
                source_locator=location(self.ev.blocks[span.block_id].locator, span.text_span),
            )

    def _manifest(self, issues, obligations):
        data = self.data
        report = data.report
        event = data.event
        run = self.snapshot.run
        inputs = self.ev.content.inputs

        def record(section, key, value, description=None):
            return dict(section=section, key=key, value=value, description=description)

        yield record("Export", "label", self.snapshot.title, "导出类别 · 不随后续改选变化")
        yield record("Export", "scope", self.snapshot.request.scope, "生成时的版本范围")
        yield record("Export", "workbook_version", self.version)
        yield record("Order", "order_id", data.state.order_id)
        yield record("Order", "input_generation", self.payload.input_generation)
        yield record("Order", "order_snapshot_id", self.payload.order_snapshot_id)
        yield record("Order", "source_hash", canonical_hash(data.source))
        yield record("Decision", "decision_revision_id", data.decision.decision_revision_id)
        if self.payload.parent_revision_id:
            yield record("Decision", "parent_revision_id", self.payload.parent_revision_id)
        yield record("Decision", "payload_hash", data.decision.payload_hash)
        yield record("Decision", "actor", event.request.actor)
        yield record("Decision", "action", event.request.action)
        yield record("Decision", "reason", event.request.reason)
        yield record("Decision", "decision_time", event.occurred_at.astimezone(UTC).isoformat())
        yield record("Decision", "selected_count", len(self.selections))
        yield record(
            "Decision",
            "required_count",
            sum(a.demand_state == "REQUIRED" for a in self.states.values()),
        )
        yield record(
            "Decision",
            "unresolved_count",
            sum(
                a.demand_state != "NOT_REQUIRED" and a.function_id not in self.selections
                for a in self.states.values()
            ),
        )
        yield record("Decision", "issue_count", issues)
        yield record("Decision", "coverage_count", obligations)
        yield record("Validation", "report_id", report.report_id)
        yield record("Validation", "validation_hash", report.report_hash)
        yield record("Validation", "validator_version", report.validator_version)
        yield record(
            "Validation", "approval_eligible", report.approval_eligible, "仅表示该报告的校验结果"
        )
        if signed := self.snapshot.approval_event:
            receipt = data.approval
            yield record("Approval", "reviewer", receipt.reviewer)
            yield record(
                "Approval",
                "approved_at",
                datetime.fromisoformat(receipt.timestamp).astimezone(UTC).isoformat(),
            )
            yield record("Approval", "signed_payload_hash", receipt.payload_hash)
            yield record("Approval", "signed_validation_hash", receipt.validation_hash)
            yield record("Approval", "approval_reason", signed.request.reason)
        yield record("Knowledge", "knowledge_snapshot_id", self.payload.knowledge_snapshot_id)
        yield record("Knowledge", "knowledge_hash", self.ev.prep.knowledge_hash)
        yield record("Knowledge", "compiler_version", self.ev.content.compiler_version)
        context = self.order.context
        # Keep absence distinct from any legitimate scope identifier.
        if context.rule_as_of is None:
            yield record("Knowledge", "rule_scope", None, "未提供")
            yield record("Knowledge", "rule_as_of", None, "未提供")
        else:
            yield record("Knowledge", "rule_scope", context.rule_scope)
            yield record("Knowledge", "rule_as_of", context.rule_as_of.isoformat())
        yield record(
            "Knowledge", "rule_revisions", lines(self.ev.knowledge.rule_revision_ids) or "NONE"
        )
        yield record(
            "Knowledge",
            "composition_revisions",
            lines(self.ev.knowledge.composition_template_revision_ids) or "NONE",
        )
        yield record("Run", "discovery_policy", self.ev.prep.policy)
        yield record("Run", "preparation_hash", self.ev.prep.preparation_hash)
        yield record(
            "Run",
            "model_profile",
            run["model_pin"]
            if run and run["model_pin"]
            else ("DISABLED" if run else "NO_WORKFLOW_RECORD"),
            "本次工作流的模型、服务与提示词摘要。仅提供辅助意见。",
        )
        if run:
            yield record("Run", "run_id", run["id"])
            yield record("Run", "execution_version", run["version"])
            if run["model_error_code"]:
                yield record("Run", "model_error", run["model_error_code"])
        for number, doc in enumerate(
            (
                *data.source.documents,
                inputs.library,
                inputs.attributes,
                inputs.experience,
                inputs.compositions,
            ),
            1,
        ):
            section = f"Document {number:02d}"
            yield record(
                section, "original_filename", PureWindowsPath(doc.original_path).name, doc.role
            )
            for field in (
                "document_id",
                "byte_hash",
                "business_revision",
                "parser_version",
                "layout_profile",
            ):
                yield record(section, field, getattr(doc, field), doc.role)
