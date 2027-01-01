"""Enumerate released families, trace discovery, and prepare the dependency frontier."""

import re
from collections import defaultdict, deque
from typing import Annotated, Literal, Self, get_args

from pydantic import Field, model_validator

from busconfig.domain.contracts import (
    CandidateExclusion,
    CandidateSet,
    ConfigRevisionId,
    Dependency,
    Digest,
    DiscoveryPolicy,
    DomainModel,
    Function,
    FunctionId,
    HardIncompatibility,
    Identifier,
    KnowledgeSnapshot,
    KnowledgeSnapshotId,
    LinkedOrder,
    OpenComparison,
    OrderEvidenceContext,
    OrderSnapshotId,
    RuleRevision,
    SearchMetadata,
    SearchPass,
    SourceBlock,
    SourceClause,
    SourceDocument,
    ValueState,
    VersionedModel,
    family_digest,
)
from busconfig.domain.immutable import FrozenMap
from busconfig.domain.order_sources import V7_OR_LATER, V8_OR_LATER
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.rule_contracts import effect_functions
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot
from busconfig.knowledge.tabular import snapshot_rules
from busconfig.orders.replay import NativeEvidence
from busconfig.retrieval import inventory
from busconfig.retrieval.evidence import (
    OrderIndex,
    _build_order_evidence,
    _released_knowledge,
    comparison_scopes,
)
from busconfig.retrieval.material import LibrarySources

ROW_LIMIT = 20
BROAD_LIMIT = 100
COMPARATOR = "typed-exact-v1"
MATCH_EXAMPLES = 4
_STOP_WORDS = {"function", "required", "set", "when", "then", "false", "true", "and", "the", "for"}
_WORD = re.compile(r"[^\W_]+(?:[-_.][^\W_]+)*")
_WORD_PARTS = re.compile(r"[-_.]")


class ScoreContribution(DomainModel):
    attribute: str
    lineage_id: Digest
    assertion_id: Identifier
    sign: Literal[-1, 0, 1]
    reason: str


class RowMatch(DomainModel):
    clause_id: Identifier
    lineage_id: Digest
    candidate_field: str
    token: str


class RowHit(DomainModel):
    function_id: FunctionId
    config_revision_id: ConfigRevisionId
    rank: Annotated[int, Field(ge=1)]
    matches: tuple[RowMatch, ...]
    contributions: tuple[ScoreContribution, ...]
    matches_truncated: bool = Field(default=False, exclude_if=lambda v: not v)


class RowQuery(DomainModel):
    row_id: Identifier
    trigger: Literal["CURRENT_ROW", "RESIDUAL_DEMAND", "COMPETING_LINK", "UNRESOLVED_MAPPING"]
    document: SourceDocument
    clauses: tuple[SourceClause, ...]
    blocks: tuple[SourceBlock, ...]
    instance_id: Identifier | None
    competing_link_ids: tuple[Identifier, ...]
    disposition: Literal["HITS", "ZERO_HITS"]
    hits: tuple[RowHit, ...]
    matched_revision_count: Annotated[int, Field(ge=0)]
    search: SearchMetadata
    resolved_owner: FunctionId | None = Field(default=None, exclude_if=lambda v: v is None)
    identity_sources: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    matched_function_ids: tuple[FunctionId, ...] = Field(default=(), exclude_if=lambda v: not v)


class DiscoveryTrace(VersionedModel):
    order_snapshot_id: OrderSnapshotId
    order_content_hash: Digest
    knowledge_snapshot_id: KnowledgeSnapshotId
    policy: DiscoveryPolicy
    index_version: Literal["local-lexical-v1", "catalog-lexical-v1"] = "local-lexical-v1"
    scoring_version: Literal["typed-exact-v1", "typed-exact-v2"] = "typed-exact-v2"
    row_limit: Annotated[int, Field(ge=1)]
    queries: tuple[RowQuery, ...]
    inventory_function_ids: tuple[FunctionId, ...]
    residual_clause_ids: tuple[Identifier, ...]
    confirmed_function_ids: tuple[FunctionId, ...]
    tentative_function_ids: tuple[FunctionId, ...]
    raw_revision_ids: tuple[ConfigRevisionId, ...]
    expanded_revision_ids: tuple[ConfigRevisionId, ...]
    scores: FrozenMap[ConfigRevisionId, int]
    explorations: FrozenMap[FunctionId, SearchMetadata] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda v: not v
    )
    families: FrozenMap[FunctionId, inventory.Family] = Field(
        default_factory=lambda: FrozenMap({}), exclude_if=lambda v: not v
    )
    unmatched: tuple[inventory.UnmatchedDemand, ...] = Field(default=(), exclude_if=lambda v: not v)

    @property
    def complete(self) -> bool:
        return all(q.search.complete for q in self.queries) and all(
            search.complete for search in self.explorations.values()
        )


class FrontierEdge(DomainModel):
    parent_function_id: FunctionId
    parent_revision_id: ConfigRevisionId | None = None
    required_function_id: FunctionId
    allowed_revision_ids: tuple[ConfigRevisionId, ...] = ()
    provenance_id: Identifier


class RetrievalFrontier(VersionedModel):
    order_snapshot_id: OrderSnapshotId
    knowledge_snapshot_id: KnowledgeSnapshotId
    discovery_hash: Digest
    limit: Annotated[int, Field(ge=0)]
    candidate_sets: FrozenMap[FunctionId, CandidateSet]
    edges: tuple[FrontierEdge, ...]
    pending_function_ids: tuple[FunctionId, ...]
    missing_function_ids: tuple[FunctionId, ...]
    missing_knowledge_ids: tuple[Identifier, ...]
    tentative_revision_ids: tuple[ConfigRevisionId, ...]
    complete: bool
    budget_exhausted: bool

    @model_validator(mode="after")
    def budget_and_missing_nodes(self) -> Self:
        if self.complete and (
            self.budget_exhausted
            or self.pending_function_ids
            or self.missing_function_ids
            or self.missing_knowledge_ids
            or any(not result.search.complete for result in self.candidate_sets.values())
        ):
            raise ValueError("A frontier cannot be complete with missing or unsearched nodes")
        return self


def _tokens(text: str, *, broad: bool = False) -> set[str]:
    tokens = set(_WORD.findall(text.casefold()))
    if broad:
        tokens.update(
            part for token in tuple(tokens) for part in _WORD_PARTS.split(token) if len(part) > 1
        )
    return tokens - _STOP_WORDS


class CatalogIndex:
    """One field-aware lexical index shared by row and exploratory policies."""

    def __init__(self, knowledge: KnowledgeSnapshot, *, policy="function"):
        knowledge = _released_knowledge(knowledge)
        self.catalog_scan = policy == inventory.CATALOG
        self.knowledge = knowledge
        self.revisions = {c.config_revision_id: c for c in knowledge.config_revisions}
        self.families = defaultdict(list)
        self.postings = defaultdict(set)
        self.phrases = {}
        self.broad_postings = defaultdict(set)
        contents = knowledge.contents if isinstance(knowledge, CompiledKnowledgeSnapshot) else None
        self.definitions = {
            d.attribute_code: d
            for d in (contents.attributes.definitions if contents and contents.attributes else ())
        }
        self.sources = LibrarySources(knowledge)
        self.rule_set = snapshot_rules(knowledge)
        self.rules = self.rule_set.rules if self.rule_set else ()
        self.compositions = contents.compositions if contents else knowledge.composition_templates
        self.dependencies = defaultdict(list)
        for rule in self.rules:
            if isinstance(action := rule.action, Dependency):
                self.dependencies[action.parent.config_revision_id].append(
                    FrontierEdge(
                        parent_function_id=action.parent.function_id,
                        parent_revision_id=action.parent.config_revision_id,
                        required_function_id=action.function_id,
                        allowed_revision_ids=action.allowed_configs,
                        provenance_id=rule.rule_revision_id,
                    )
                )

        labels = defaultdict(list)
        values = defaultdict(set)
        if contents and contents.profile:
            for label, function in contents.profile.functions.items():
                labels[function.function_id].append(label)
        for config in knowledge.config_revisions:
            self.families[config.function_id].append(config)
            fields = {
                "identity": " ".join(
                    (
                        config.function_id,
                        config.configuration_id,
                        config.config_revision_id,
                        *labels[config.function_id],
                    )
                ),
                "behavior": config.behavior,
                "applicability": config.applicability,
            }
            if unit := self.sources.units.get(config.config_revision_id):
                fields["function_preamble"] = " ".join(
                    b.raw_text for b in self.sources.preambles[unit.function_heading_id]
                )
            if self.catalog_scan and (source := self.sources.source(config)):
                fields["function_heading"] = source.function_heading.raw_text
                fields["configuration_heading"] = source.configuration_heading.raw_text
                fields["function_preamble"] = " ".join(
                    b.raw_text
                    for b in source.function_preamble
                    if not re.fullmatch(r"版本数 [0-9]+", b.raw_text)
                )
            for key, value in config.attributes.items():
                if self.catalog_scan and (token := inventory.literal(value)):
                    values[token].add((config.config_revision_id, key))
                code = key.rsplit("/", 1)[-1]
                definition = self.definitions.get(code)
                fields[key] = " ".join(
                    (
                        code,
                        str(value.value) if value.value_state == ValueState.KNOWN else "",
                        definition.order_evidence_hints if definition else "",
                    )
                )
            for field, raw in fields.items():
                prose = field in {"behavior", "function_preamble", "applicability"}
                for token in self.tokens(raw, prose=prose):
                    # A naked count cannot link a device to an unrelated
                    # chapter number. Keep units, identifiers and typed checks.
                    if self.catalog_scan and token.isdecimal() and field != "identity":
                        continue
                    self.postings[token].add((config.config_revision_id, field))
                if not self.catalog_scan:
                    for token in _tokens(raw, broad=True):
                        self.broad_postings[token].add((config.config_revision_id, field))
        self.distinctive = {
            token: entries
            for token, entries in values.items()
            if len({self.revisions[ref].function_id for ref, _ in entries}) == 1
        }
        self.phrases = inventory.index_phrases(values, self.distinctive, self.postings)

    def tokens(self, text, *, broad=False, prose=False):
        if self.catalog_scan:
            return inventory.terms(text, _STOP_WORDS, prose=prose, phrases=self.phrases)
        return _tokens(text, broad=broad)

    def rank(self, text: str, exact_functions, *, broad: bool = False, cross_terms=None):
        by_revision = defaultdict(set)
        tokens = self.tokens(text, broad=broad)
        postings = self.broad_postings if broad else self.postings
        for token in tokens:
            for revision_id, field in postings.get(token, ()):
                if (
                    cross_terms is not None
                    and token not in cross_terms
                    and (token, field) not in cross_terms
                ):
                    continue
                # A shared field name or value on an assigned device is not a
                # cross-function lead. Preserve other identifiers and text hits.
                if (
                    self.catalog_scan
                    and self.revisions[revision_id].function_id not in exact_functions
                ):
                    if field.startswith("configuration/") and (
                        exact_functions
                        or (revision_id, field) not in self.distinctive.get(token, ())
                    ):
                        continue
                by_revision[revision_id].add((token, field))
        # Exact owner hints lead within the row shortlist. They never resolve an
        # uncertain row, and a known family is enumerated outside this ranking.
        for function_id in exact_functions:
            for revision in self.families.get(function_id, ()):
                by_revision[revision.config_revision_id].add((function_id, "exact_owner"))
        return sorted(
            by_revision.items(),
            key=lambda item: (
                self.revisions[item[0]].function_id not in exact_functions,
                item[0].casefold() not in tokens,
                self.revisions[item[0]].configuration_id.casefold() not in tokens,
                -len({token for token, _ in item[1]}),
                item[0],
            ),
        )

    def search(self, text, exact_functions, limit, *, broaden, cross_terms=None):
        narrow = self.rank(text, exact_functions, cross_terms=cross_terms)
        first = tuple(ref for ref, _ in narrow)
        passes = [
            SearchPass(
                method="LEXICAL", limit=limit, eligible_count=len(first), revision_ids=first[:limit]
            )
        ]
        ranked = narrow
        if broaden:
            by_id = dict(narrow)
            for ref, fields in self.rank(text, exact_functions, broad=True):
                by_id.setdefault(ref, set()).update(fields)
            ranked = list(by_id.items())
            scope = (*by_id, *(ref for ref in self.revisions if ref not in by_id))
            limit = BROAD_LIMIT
            passes.append(
                SearchPass(
                    method="BROAD",
                    limit=limit,
                    eligible_count=len(scope),
                    revision_ids=scope[:limit],
                )
            )
        final = passes[-1]
        complete = len(final.revision_ids) == final.eligible_count
        search = SearchMetadata(
            complete=complete,
            budget_exhausted=not complete,
            searched_revision_ids=tuple(sorted(final.revision_ids)),
            unresolved_function_ids=(),
            nodes_visited=len(final.revision_ids),
            passes=tuple(passes),
        )
        owners = (
            tuple(sorted({self.revisions[ref].function_id for ref, _ in ranked}))
            if self.catalog_scan
            else ()
        )
        return ranked[:limit], len(ranked), search, owners

    def related_rules(self, function_ids, active_hints=()) -> tuple[RuleRevision, ...]:
        rule_set = self.rule_set
        if not rule_set:
            return ()
        relevant = {
            r.rule_revision_id
            for r in self.rules
            if (
                not r.schedule
                or r.priority_category != "HINT"
                or r.rule_revision_id in active_hints
            )
            and (
                r.scope in function_ids
                or effect_functions(r.action) & function_ids
                or (r.schedule and r.schedule.target in function_ids)
                or (
                    isinstance(r.action, Dependency) and r.action.parent.function_id in function_ids
                )
            )
        }
        # Rules reference reviewed exceptions by revision ID. Supply those
        # definitions as well so the consumer can see the whole condition.
        by_id = {r.rule_revision_id: r for r in self.rules}
        pending = list(relevant)
        while pending:
            rule = by_id[pending.pop()]
            parents = rule.schedule.parents if rule.schedule else ()
            for revision in (*rule.exceptions, *parents):
                if revision not in relevant:
                    pending.append(revision)
                    relevant.add(revision)
        return tuple(
            RuleRevision(
                rule_revision_id=rule.rule_revision_id,
                revision=rule.revision,
                scope=rule.scope,
                predicate=rule.schedule.model_dump_json()
                if rule.schedule
                else rule.condition.model_dump_json()
                if rule.condition
                else "Informational",
                effect=rule.action.model_dump_json(),
                exceptions=rule.exceptions,
                evidence_ids=(rule.source_block_id,),
                review_state=rule.review_state,
                source_document=rule_set.source,
                source_locator=rule.locator,
                rule_id=rule.rule_id,
                effective_from=rule.effective_from,
                effective_through=rule.effective_through,
                priority_category=rule.priority_category,
                source_ref=rule.source_ref,
                basis=rule.basis,
                owner=rule.owner,
                reviewer=rule.reviewer,
            )
            for rule in (by_id[key] for key in sorted(relevant))
        )


def _comparison(definition, order_state, order_value, attribute) -> tuple[int, str]:
    if definition.decision_role == "DISPLAY_ONLY":
        return 0, "DISPLAY_ONLY"
    if order_state != ValueState.KNOWN:
        return 0, f"ORDER_{order_state}"
    if attribute is None:
        return 0, "CANDIDATE_MISSING"
    if attribute.value_state != ValueState.KNOWN:
        return 0, f"CANDIDATE_{attribute.value_state}"
    if attribute.review_state != "CONFIRMED":
        return 0, "CANDIDATE_UNREVIEWED"
    # The baseline compares exact scalar values with an explicit unitless
    # dictionary entry. Unit conversion and structured engineering checks are T08.
    types = {"BOOLEAN": bool, "INTEGER": int, "DECIMAL": float, "ENUM": str, "STRING_ID": str}
    scalar = types.get(definition.value_type)
    if (
        definition.comparison_operator != "EQ"
        or definition.unit is not None
        or scalar is None
        or type(order_value) is not scalar
        or type(attribute.value) is not scalar
        or (definition.domain is not None and order_value not in definition.domain)
    ):
        return 0, "UNSUPPORTED_COMPARISON"
    return (1, "TYPED_MATCH") if order_value == attribute.value else (-1, "TYPED_MISMATCH")


def _hard_incompatibilities(context, config, definitions, native):
    if any(i.code in {"LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE"} for i in context.issues):
        return ()
    uncertain = {
        endpoint
        for link in context.links
        if link.disposition == "UNCERTAIN"
        for endpoint in (link.source_entity_id, link.target_entity_id)
    }
    uncertain.update(
        issue.resolution_target
        for issue in context.issues
        if issue.code in {"AMBIGUOUS_JOIN", "SOURCE_CONFLICT", "LINK_SCOPE_LIMIT"}
    )
    scoped = {i.instance_id for i in context.instances if i.function_id == config.function_id}
    mismatches = []
    # A reviewed engineering claim belongs to independent candidate
    # validation. Only workbook dictionary fields are retrieval exclusions.
    local = {s.attribute_code for s in config.conditions if s.scope == "configuration"}
    for fact in context.facts:
        if fact.property in local:
            continue
        definition = definitions.get(fact.property)
        attribute = config.attributes.get(f"configuration/{fact.property}")
        if (
            definition is None
            or definition.decision_role != "REQUIRED_CONDITION"
            or fact.subject_id not in scoped
            or fact.subject_id in uncertain
            or not attribute
            or not attribute.evidence_ids
            or not set(attribute.evidence_ids) <= set(config.source_block_ids)
            or not any(native.supports_fact(ref, fact) for ref in fact.assertion_ids)
        ):
            continue
        sign, _ = _comparison(definition, fact.value_state, fact.value, attribute)
        if sign == -1:
            mismatches.append(
                HardIncompatibility(
                    target=fact.property,
                    comparator=COMPARATOR,
                    order_value=fact.value,
                    candidate_value=attribute.value,
                    evidence_ids=tuple(
                        sorted(set(fact.assertion_ids) | set(attribute.evidence_ids))
                    ),
                )
            )
    return tuple(mismatches)


def replay_exclusion(context: OrderEvidenceContext, excluded: CandidateExclusion) -> bool:
    """Rebuild the exact typed exclusion, including both sides of every citation."""
    definitions = {s.attribute_code: s for s in context.conditions if s.scope == "configuration"}
    expected = _hard_incompatibilities(
        context, excluded.candidate, definitions, NativeEvidence(context)
    )
    return bool(expected) and canonical_hash(expected) == canonical_hash(excluded.comparisons)


def _open_comparisons(context, config, family_fields, definitions):
    facts = {(fact.subject_id, fact.property): fact for fact in context.facts}
    limits = {i.code for i in context.issues if i.code in {"LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE"}}
    ambiguous = {i.resolution_target for i in context.issues if i.code == "AMBIGUOUS_JOIN"}
    for code in family_fields:
        attribute = config.attributes.get(f"configuration/{code}")
        for subject in comparison_scopes(context.instances, config.function_id):
            reasons = limits.copy()
            if subject in ambiguous:
                reasons.add("AMBIGUOUS_JOIN")
            if attribute is None:
                reasons.add("CANDIDATE_MISSING")
            if fact := facts.get((subject, code)):
                sign, reason = _comparison(
                    definitions[code], fact.value_state, fact.value, attribute
                )
                if sign == 0:
                    reasons.add(reason)
            else:
                reasons.add("ORDER_MISSING")
            for reason in sorted(reasons):
                yield OpenComparison(
                    config_revision_id=config.config_revision_id,
                    attribute=code,
                    reason=reason,
                    instance_id=subject,
                )


def retrieve_candidates(
    context: OrderEvidenceContext, knowledge: KnowledgeSnapshot
) -> CandidateSet:
    return _retrieve_candidates(context, CatalogIndex(knowledge))


def _retrieve_candidates(context: OrderEvidenceContext, index: CatalogIndex) -> CandidateSet:
    knowledge = index.knowledge
    if context.knowledge_snapshot_id != knowledge.snapshot_id:
        raise ValueError("Evidence context belongs to a different knowledge snapshot")
    function_id = context.function_id
    known = function_id in knowledge.function_ids
    if context.order_content_hash is None or known != (context.family_hash is not None):
        raise ValueError("Retrieval needs the pinned family and order projection")
    exclusions = []
    if known:
        family = index.families.get(function_id, ())
        sources = tuple(s for c in family if (s := index.sources.source(c)))
        if family_digest(family, sources) != context.family_hash:
            raise ValueError("Evidence context differs from the pinned family")
        searched = tuple(c.config_revision_id for c in family)
        search = SearchMetadata(
            complete=True,
            budget_exhausted=False,
            searched_revision_ids=searched,
            unresolved_function_ids=(),
            nodes_visited=len(searched),
            passes=(
                SearchPass(
                    method="KNOWN_FAMILY",
                    limit=None,
                    eligible_count=len(searched),
                    revision_ids=searched,
                ),
            ),
        )
        retained = []
        native = NativeEvidence(context)
        for revision in family:
            if comparisons := _hard_incompatibilities(context, revision, index.definitions, native):
                exclusions.append(CandidateExclusion(candidate=revision, comparisons=comparisons))
            else:
                retained.append(revision)
        accounted = family
    else:
        # A lexical hit supplies a lead, never a valid mapping. Broaden once
        # across the released snapshot, including revisions with no token hits.
        text = " ".join(
            (
                function_id,
                *(
                    e.clause.raw_text
                    for e in context.excerpts
                    if e.clause.statement_scope == "CURRENT_ORDER" and e.role != "REFERENCE"
                ),
            )
        )
        ranked, _, search, _ = index.search(text, (), ROW_LIMIT, broaden=True)
        search = search.model_copy(update={"unresolved_function_ids": (function_id,)})
        retained = [index.revisions[ref] for ref, _ in ranked]
        accounted = retained
        sources = tuple(s for c in accounted if (s := index.sources.source(c)))
    owners = {c.function_id for c in accounted} | {function_id}
    family_fields = {
        owner: tuple(
            sorted(
                {
                    code
                    for c in index.families.get(owner, ())
                    for key in c.attributes
                    if key.startswith("configuration/")
                    and (code := key.removeprefix("configuration/")) in index.definitions
                    and index.definitions[code].decision_role == "REQUIRED_CONDITION"
                }
            )
        )
        for owner in owners
    }
    return CandidateSet(
        candidates=tuple(retained),
        context_hash=context.context_hash,
        outcome="KNOWN_FAMILY"
        if known and retained
        else "UNRESOLVED_MAPPING"
        if retained
        else "NO_MATCH_FOUND",
        exclusions=tuple(exclusions),
        sources=sources,
        rules=index.related_rules(owners, context.review_hints),
        composition_templates=tuple(
            t for t in index.compositions if owners.intersection(t.participants)
        ),
        open_comparisons=tuple(
            item
            for c in retained
            for item in _open_comparisons(
                context, c, family_fields[c.function_id], index.definitions
            )
        ),
        search=search,
    )


def _row_contributions(order, catalog, clauses, revision):
    contributions = []
    observations = (
        (clause, order.assertions[ref])
        for clause in clauses
        if clause.statement_scope == "CURRENT_ORDER"
        for ref in clause.assertion_ids
    )
    for clause, assertion in observations:
        definition = catalog.definitions.get(assertion.property)
        if definition is None:
            continue
        subject = order.subject(assertion.subject_id)
        fact = order.facts.get((subject, assertion.property))
        if fact and fact.value_state == ValueState.CONFLICT:
            state, value = ValueState.CONFLICT, None
        else:
            state, value = assertion.value_state, assertion.value
        attribute = revision.attributes.get(f"configuration/{assertion.property}")
        sign, reason = _comparison(definition, state, value, attribute)
        if subject in order.uncertain:
            sign, reason = 0, "AMBIGUOUS_JOIN"
        elif clause.subject_id in order.unassigned_rows or order.owners.get(clause.subject_id) != {
            revision.function_id
        }:
            sign, reason = 0, "OUT_OF_SCOPE"
        lineage = canonical_hash(
            (order.lineages[clause.subject_id], assertion.property, state, value)
        )
        contributions.append(
            ScoreContribution(
                attribute=definition.attribute_code,
                lineage_id=lineage,
                assertion_id=assertion.assertion_id,
                sign=sign,
                reason=reason,
            )
        )
    return tuple(contributions)


def _match_examples(order, fields, current, terms, lineages, native):
    """Limit repeated display evidence only. The order already holds the intact clauses."""
    if native:
        fields = sorted(
            fields,
            key=lambda pair: (
                pair[1] != "exact_owner",
                pair[1] != "identity",
                -len(pair[0]),
                pair,
            ),
        )
    else:
        fields = sorted(fields)
    examples = []
    truncated = False
    for c in current:
        owner = c.function_id or order.functions.get(order.subject(order.row_ids[c.clause_id]))
        for token, field in fields:
            if (
                token.casefold() not in terms[c.clause_id]
                and (token, field) not in terms[c.clause_id]
                and not (field == "exact_owner" and owner == token)
            ):
                continue
            if native and len(examples) == MATCH_EXAMPLES:
                return tuple(examples), True
            if native and len(token) > 128:
                truncated = True
                continue
            examples.append(
                RowMatch(
                    clause_id=c.clause_id,
                    lineage_id=lineages[c.clause_id],
                    candidate_field=field,
                    token=token,
                )
            )
    return tuple(examples), truncated


def _trace_rows(order: OrderIndex, catalog: CatalogIndex, policy, limit):
    residuals = {d.clause_id for d in order.order.residual_demands}
    competing = defaultdict(list)
    for link in order.order.links:
        if link.disposition == "UNCERTAIN":
            for subject in (link.source_entity_id, link.target_entity_id):
                competing[subject].append(link.link_id)
    for row_id, row in sorted(order.rows.items()):
        current = [
            c
            for c in row
            if c.statement_scope == "CURRENT_ORDER"
            and c.disposition != "IRRELEVANT"
            and c.raw_text.strip()
            and (not catalog.catalog_scan or inventory.current(order, c))
        ]
        unresolved = [c for c in row if c.clause_id in residuals and c.statement_scope is None]
        if not (current or unresolved):
            continue
        declared = order.owners.get(row_id, set())
        owners = declared & set(catalog.knowledge.function_ids)
        # Removing an unknown ID cannot resolve a disagreement over ownership.
        if len(declared) > 1 and order.order.context.link_policy in V8_OR_LATER:
            owners = set()
        if policy == "row":
            trigger = "CURRENT_ROW"
        elif any(c.clause_id in residuals for c in row):
            trigger = "RESIDUAL_DEMAND"
        elif competing[row_id]:
            trigger = "COMPETING_LINK"
        elif not owners or row_id in order.disputed_rows:
            trigger = "UNRESOLVED_MAPPING"
        elif catalog.catalog_scan:
            trigger = "CURRENT_ROW"
        else:
            continue
        clauses = tuple(
            sorted(row, key=lambda c: (c.source_span.block_id, c.source_span.text_span.start))
        )
        blocks = tuple(order.blocks[ref] for ref in sorted({c.source_span.block_id for c in row}))
        # Unscoped observations get a disposition but cannot contribute current evidence.
        exact_owners = (
            owners
            if (
                not competing[row_id]
                and row_id not in order.disputed_rows
                and row_id not in order.unassigned_rows
                and len(owners) == 1
                and order.subject(row_id) not in order.uncertain
                and not (
                    catalog.catalog_scan
                    and any(
                        order.blocks[c.source_span.block_id].effective_status != "CURRENT"
                        for c in current
                    )
                )
            )
            else set()
        )
        broaden = policy == "hybrid" and not exact_owners
        # Use the same scoped terms for ranking and for each displayed match.
        if catalog.catalog_scan:
            terms = {c.clause_id: inventory.leads(order, c, catalog) for c in current}
            cross_terms = set().union(*terms.values())
        else:
            terms = {c.clause_id: catalog.tokens(c.raw_text, broad=broaden) for c in current}
            cross_terms = None
        ranked, matched_count, search, matched_owners = catalog.search(
            " ".join(c.raw_text for c in current),
            exact_owners,
            limit,
            broaden=broaden,
            cross_terms=cross_terms,
        )
        lineages = {c.clause_id: order.lineage(c) for c in current}
        hits = []
        for rank, (revision_id, fields) in enumerate(ranked, 1):
            revision = catalog.revisions[revision_id]
            matches, truncated = _match_examples(
                order, fields, current, terms, lineages, catalog.catalog_scan
            )
            hits.append(
                RowHit(
                    config_revision_id=revision_id,
                    function_id=revision.function_id,
                    rank=rank,
                    matches=matches,
                    matches_truncated=truncated,
                    contributions=_row_contributions(order, catalog, clauses, revision),
                )
            )
        yield RowQuery(
            row_id=row_id,
            trigger=trigger,
            instance_id=order.subject(row_id) if row[0].subject_id else None,
            competing_link_ids=tuple(sorted(competing[row_id])),
            identity_sources=tuple(sorted(order.identity_sources[order.subject(row_id)])),
            resolved_owner=next(iter(exact_owners), None)
            if not any(c.clause_id in residuals for c in row)
            else None,
            document=order.documents[blocks[0].document_id],
            clauses=clauses,
            blocks=blocks,
            disposition="HITS" if hits else "ZERO_HITS",
            hits=tuple(hits),
            matched_revision_count=matched_count,
            matched_function_ids=matched_owners,
            search=search,
        )


def discover_candidates(
    order: LinkedOrder,
    knowledge: KnowledgeSnapshot,
    *,
    policy: DiscoveryPolicy = "function",
    row_limit: int = ROW_LIMIT,
) -> DiscoveryTrace:
    """Return raw row leads and expanded families while preserving unresolved mappings."""
    if (
        policy not in get_args(DiscoveryPolicy)
        or type(row_limit) is not int
        or row_limit < 1
        or policy == "hybrid"
        and row_limit > BROAD_LIMIT
    ):
        raise ValueError("Invalid discovery policy or row limit")
    index = OrderIndex(order)
    catalog = CatalogIndex(knowledge, policy=policy)
    return _discover(index, catalog, policy, row_limit)


def score_row_hits(queries: tuple[RowQuery, ...]) -> dict[ConfigRevisionId, int]:
    """Replay typed observations without depending on encounter order or multiplicity."""
    revisions = defaultdict(lambda: defaultdict(set))
    for query in queries:
        for hit in query.hits:
            observations = revisions[hit.config_revision_id]
            for item in hit.contributions:
                # A zero supplies no signed observation. Opposite signs cancel
                # rather than allowing the last copy to decide.
                observations[item.lineage_id].add(item.sign)
    return {
        key: sum(sum(signs) for signs in observations.values())
        for key, observations in sorted(revisions.items())
    }


def _discover(index, catalog, policy, row_limit):
    order, knowledge = index.order, catalog.knowledge
    index.require_catalog(knowledge)
    families = inventory.register(catalog) if catalog.catalog_scan else {}
    excluded = {a.function_id for a in order.root_demands if a.demand_state == "NOT_REQUIRED"}
    required = {a.function_id for a in order.root_demands if a.demand_state == "REQUIRED"}
    observed = {owner for owners in index.owners.values() for owner in owners if len(owners) == 1}
    if order.context and order.context.link_policy in V7_OR_LATER:
        # A conflicting FUNCTION clause cannot erase the native device
        # from preparation. Keep the row itself unresolved for scoring.
        for row, owners in index.owners.items():
            native = index.functions.get(index.subject(row))
            if native in owners:
                observed.add(native)
    if index.disputed_rows:
        # Prepare the conflicting catalog families without accepting any
        # assignment or moving a requirement to a different function.
        disputed_blocks = {
            c.source_span.block_id for row in index.disputed_rows for c in index.rows[row]
        }
        observed.update(
            i.resolution_target
            for i in order.issues
            if i.code == "SOURCE_CONFLICT" and not disputed_blocks.isdisjoint(i.evidence_ids)
        )
    confirmed = ((required | observed) - excluded) & set(knowledge.function_ids)
    queries = tuple(_trace_rows(index, catalog, policy, row_limit)) if policy != "function" else ()
    scores = score_row_hits(queries)
    raw_ids = set(scores)
    tentative = set()
    explorations = {}
    exploratory_ids = set()
    if policy in {"function", "hybrid"}:
        # Aggregate each unknown function once. Anonymous residuals remain in the
        # inventory and get a separate row query only under row/hybrid discovery.
        unknown = {d.function_id for d in order.residual_demands if d.function_id}
        for owner in sorted(unknown - set(knowledge.function_ids)):
            context = _build_order_evidence(index, Function(function_id=owner), knowledge)
            leads = _retrieve_candidates(context, catalog)
            explorations[owner] = leads.search
            for revision in leads.candidates:
                exploratory_ids.add(revision.config_revision_id)
                if revision.function_id not in confirmed:
                    tentative.add(revision.function_id)
    for query in queries:
        for hit in query.hits:
            if hit.function_id not in confirmed:
                tentative.add(hit.function_id)
        tentative.update(set(query.matched_function_ids) - confirmed)
    unmatched = ()
    if catalog.catalog_scan:
        unmatched = tuple(inventory.unmatched(index, catalog))
        for gap in unmatched:
            tentative.update(set(gap.function_ids) - confirmed)
        tentative.difference_update(excluded)
        inventory.reach(families, catalog, index, confirmed, tentative, _outgoing_edges)
        expanded = {
            ref
            for family in families.values()
            if family.reach not in {"NO_CLUE", "EXCLUDED"}
            for ref in family.revision_ids
        }
    else:
        expanded = (
            raw_ids
            | exploratory_ids
            | {c.config_revision_id for owner in confirmed for c in catalog.families[owner]}
        )
    return DiscoveryTrace(
        order_snapshot_id=order.order_snapshot_id,
        order_content_hash=index.order_hash,
        knowledge_snapshot_id=knowledge.snapshot_id,
        policy=policy,
        index_version=inventory.INDEX if catalog.catalog_scan else "local-lexical-v1",
        families=families,
        unmatched=unmatched,
        row_limit=row_limit,
        queries=queries,
        inventory_function_ids=knowledge.function_ids,
        residual_clause_ids=tuple(sorted(d.clause_id for d in order.residual_demands)),
        confirmed_function_ids=tuple(sorted(confirmed)),
        tentative_function_ids=tuple(sorted(tentative)),
        raw_revision_ids=tuple(sorted(raw_ids)),
        expanded_revision_ids=tuple(sorted(expanded)),
        scores=scores,
        explorations=explorations,
    )


def _outgoing_edges(catalog, function_id, revisions):
    yield from (
        edge
        for revision in revisions
        for edge in catalog.dependencies.get(revision.config_revision_id, ())
    )
    for template in catalog.compositions:
        if function_id not in template.participants:
            continue
        for participant in template.participants:
            if participant != function_id:
                yield FrontierEdge(
                    parent_function_id=function_id,
                    required_function_id=participant,
                    provenance_id=template.template_revision_id,
                )


def expand_frontier(
    order: LinkedOrder,
    knowledge: KnowledgeSnapshot,
    discovery: DiscoveryTrace,
    *,
    limit: int = 500,
    additional_roots: tuple[str, ...] = (),
) -> RetrievalFrontier:
    """Expand potential branch dependencies without evaluating or selecting a branch."""
    if type(limit) is not int or limit < 0:
        raise ValueError("Invalid frontier limit")
    index = OrderIndex(order)
    if (
        discovery.order_snapshot_id,
        discovery.order_content_hash,
        discovery.knowledge_snapshot_id,
    ) != (
        order.order_snapshot_id,
        index.order_hash,
        knowledge.snapshot_id,
    ):
        raise ValueError("Discovery trace belongs to a different order or knowledge snapshot")
    catalog = CatalogIndex(knowledge, policy=discovery.policy)
    expected = _discover(index, catalog, discovery.policy, discovery.row_limit)
    if canonical_hash(discovery) != canonical_hash(expected):
        raise ValueError("Discovery trace does not replay against pinned inputs")
    result = {}
    if not set(additional_roots) <= set(knowledge.function_ids):
        raise ValueError("Unknown potential function")
    confirmed = set(discovery.confirmed_function_ids) | set(additional_roots)
    tentative_owners = set(discovery.tentative_function_ids) - confirmed
    tentative = defaultdict(list)
    for ref in discovery.expanded_revision_ids:
        revision = catalog.revisions[ref]
        if revision.function_id in tentative_owners:
            tentative[revision.function_id].append(revision)
    # A tentative lead can expose a potential dependency, while still having
    # no allocated order requirement or confirmed function mapping itself.
    edges = [
        edge
        for owner, revisions in tentative.items()
        for edge in _outgoing_edges(catalog, owner, revisions)
    ]
    reachable = {edge.required_function_id for edge in edges} - confirmed
    if catalog.catalog_scan:
        # Compare the whole touched family, without converting a hint into demand.
        reachable.update(
            key
            for key, group in discovery.families.items()
            if group.reach not in {"NO_CLUE", "EXCLUDED"} and key not in confirmed
        )
    pending = deque((*sorted(confirmed), *sorted(reachable)))
    seen = set(pending)
    while pending and len(result) < limit:
        function_id = pending.popleft()
        context = _build_order_evidence(index, Function(function_id=function_id), knowledge)
        candidates = _retrieve_candidates(context, catalog)
        result[function_id] = candidates
        discovered = tuple(_outgoing_edges(catalog, function_id, candidates.candidates))
        edges.extend(discovered)
        for neighbor in sorted({edge.required_function_id for edge in discovered} - seen):
            seen.add(neighbor)
            pending.append(neighbor)
    missing_knowledge = set(knowledge.rule_revision_ids) - {
        r.rule_revision_id for r in catalog.rules
    } | (
        set(knowledge.composition_template_revision_ids)
        - {t.template_revision_id for t in catalog.compositions}
    )
    missing_functions = {ref for ref, candidates in result.items() if not candidates.candidates}
    # The catalog scan keeps every matched owner before limiting display hits.
    unresolved_limit = not catalog.catalog_scan and (
        any(not q.search.complete and q.resolved_owner not in confirmed for q in discovery.queries)
        or any(not search.complete for search in discovery.explorations.values())
    )
    return RetrievalFrontier(
        order_snapshot_id=order.order_snapshot_id,
        knowledge_snapshot_id=knowledge.snapshot_id,
        discovery_hash=canonical_hash(discovery),
        limit=limit,
        candidate_sets=result,
        edges=tuple(edge for _, edge in sorted({canonical_json(e): e for e in edges}.items())),
        pending_function_ids=tuple(sorted(pending)),
        missing_function_ids=tuple(sorted(missing_functions)),
        missing_knowledge_ids=tuple(sorted(missing_knowledge)),
        tentative_revision_ids=tuple(
            sorted(c.config_revision_id for family in tentative.values() for c in family)
        ),
        complete=not (
            pending
            or missing_knowledge
            or missing_functions
            or unresolved_limit
            or any(not c.search.complete for c in result.values())
        ),
        budget_exhausted=bool(pending)
        or unresolved_limit
        or any(c.search.budget_exhausted for c in result.values()),
    )
