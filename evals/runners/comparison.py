"""Offline, typed measurements of paired discovery and identical-input replay."""

from collections import Counter, defaultdict
from itertools import combinations

from evals.runners.decision_sources import verify_sources
from evals.runners.judge import observe
from evals.runners.native_evidence import verify_scalars
from evals.runners.observations import (
    checksum,
    equal,
    inspect_audit,
    key,
    require,
    verify_observations,
)
from evals.runners.references import CATALOG, digest, encode, read_json

DISCOVERY = ("row", "function", "hybrid")
FACTORS = ("attributes", "rules")
WEIGHTS = {"TYPED_MATCH": 1, "TYPED_MISMATCH": -1, "other": 0}
IDENTITIES = (
    "files",
    "order_snapshot_id",
    "order_hash",
    "knowledge_files",
    "knowledge_id",
    "knowledge_hash",
    "components",
    "runtime_sha256",
    "limit",
    "preparation_limit",
    "budget",
    "obligations",
)
INVARIANT = ("coverage", "evidence", "lineages", "fact_inputs", "joins", "residuals", "query_rows")


def signed(raw):
    """Rescore bytes without the matcher, the checker, or a reference answer."""
    trace = read_json(raw)
    require(raw == encode(trace), "Non-canonical discovery")
    observations = defaultdict(lambda: defaultdict(set))
    owners = defaultdict(set)
    counts = Counter()
    rows = set()
    for query in trace["queries"]:
        hits = query["hits"]
        require(query["row_id"] not in rows, "Repeated row")
        rows.add(query["row_id"])
        ids = [h["config_revision_id"] for h in hits]
        limit = (
            100
            if trace["policy"] == "hybrid" and len(query["search"]["passes"]) == 2
            else trace["row_limit"]
        )
        require(len(set(ids)) == len(ids) <= limit, "Repeated or excessive row hits")
        equal(len(hits), min(query["matched_revision_count"], limit), "Incomplete hits")
        for rank, hit in enumerate(hits, 1):
            owner = hit["function_id"]
            revision = hit["config_revision_id"]
            equal(hit["rank"], rank, "Misordered rank")
            require(revision in CATALOG.get(owner, ()), "Wrong hit owner")
            owners[owner].add(revision)
            counts[owner] += 1
            seen = observations[revision]
            for c in hit["contributions"]:
                expected = WEIGHTS.get(c["reason"], WEIGHTS["other"])
                equal(c["sign"], expected, "Incorrect contribution")
                require(checksum(c["lineage_id"]), "No observation lineage")
                seen[c["lineage_id"]].add(expected)
    scores = {
        revision: sum(sum(v) for v in lineages.values())
        for revision, lineages in observations.items()
    }
    equal(scores, trace["scores"], "Score replay differs")
    equal(sorted(scores), trace["raw_revision_ids"], "Wrong shortlist")
    selections = {}
    abstentions = {}
    for owner, group in owners.items():
        highest = max(scores[x] for x in group)
        leaders = sorted(x for x in group if scores[x] == highest)
        if highest > 0 and len(leaders) == 1:
            selections[owner] = leaders[0]
        else:
            abstentions[owner] = "NONPOSITIVE" if highest <= 0 else "TIE"
    return dict(
        trace_hash=key(trace),
        row_hit_hash=key(trace["queries"]),
        pool=sorted(scores),
        scores=scores,
        raw_proposals=dict(counts),
        duplicate_owners=sorted(k for k, v in owners.items() if len(v) > 1),
        repeated_hits=sorted(k for k, v in counts.items() if v > 1),
        selections=selections,
        abstentions=abstentions,
    )


def _choice(selections, ref):
    plans = ref["acceptable_plans"]
    incorrect = {k: v for k, v in selections.items() if not any(plan.get(k) == v for plan in plans)}
    return dict(
        selections=selections,
        matches_plan=selections in plans,
        wrong=incorrect,
        missed=sorted(set(ref["unresolved"]) & set(selections)),
        required_issues=ref["required_issues"],
        missing=sorted(set.intersection(*(set(p) for p in plans)) - set(selections)),
    )


def _hypothetical(score, checked, ref):
    # Consult checks only after the hypothetical map has been chosen.
    choices = score["selections"]
    audit = checked["observed"]["checks"]
    failures = {}
    unknown = {}
    for revision in choices.values():
        if revision not in audit:
            continue
        checks = audit[revision]["checks"]
        for target, outcome in ((failures, "FAIL"), (unknown, "UNKNOWN")):
            fields = sorted(
                {
                    str(c["field"])
                    for c in checks
                    if c["role"] == "REQUIRED_CONDITION" and c["result"] == outcome
                }
            )
            if fields:
                target[revision] = fields
    details = dict(score)
    details.update(_choice(choices, ref))
    details.update(
        unchecked=sorted(set(choices.values()) - audit.keys()),
        hard_failures=failures,
        unresolved_checks=unknown,
        missing_receiver=choices.get("F-CALL") == "SEND.1" and choices.get("F-LAMP") != "PULSE.1",
        excluded=sorted(choices.keys() & set(ref["excluded"])),
        unsupported=sorted(k for k in choices.values() if k in audit and not audit[k]["eligible"]),
    )
    return details


def _resources(receipt):
    used = receipt["usage"]
    trace = receipt["trace"]
    checks = [c for x in receipt["observed"]["checks"].values() for c in x["checks"]]
    expected = dict(
        candidate_checks=len(checks),
        unique_definitions=len(receipt["observed"]["checked"]),
        incomplete_comparisons=sum(
            c["role"] == "REQUIRED_CONDITION" and c["result"] == "UNKNOWN" for c in checks
        ),
        unique_hits=len(trace["raw_revision_ids"]),
        unique_expanded=len(receipt["observed"]["expanded"]),
        unique_retrieved=len(
            set(trace["raw_revision_ids"])
            | set(receipt["observed"]["checked"])
            | set(receipt["observed"]["expanded"])
        ),
        row_queries=0 if receipt["policy"] == "fixed" else len(trace["queries"]),
        replayed_queries=len(trace["queries"]) if receipt["policy"] == "fixed" else 0,
        zero_hits=sum(not q["hits"] for q in trace["queries"]),
        truncated_queries=sum(not q["search"]["complete"] for q in trace["queries"]),
        model_calls=0,
        total_input_tokens=0,
        total_output_tokens=0,
        peak_input_tokens=0,
        splits=0,
        service_cost=0,
        human_corrections=None,
        review_seconds=None,
    )
    equal({k: used[k] for k in expected}, expected, "Usage mismatch")
    for k in ("input_ns", "elapsed_ns", "process_ns"):
        require(type(used[k]) is int and used[k] > 0, "Missing clock")
    require(
        type(used["nodes"]) is int
        and 0 <= used["nodes"] <= receipt["budget"]["max_nodes"]
        and type(used["search_exhausted"]) is bool,
        "Invalid search measurement",
    )
    require(used["input_ns"] + used["elapsed_ns"] <= used["process_ns"], "Clock disagreement")


def _trace_sources(receipt):
    observed = receipt["observed"]
    cells = observed["coverage"]
    issued = set()
    for q in receipt["trace"]["queries"]:
        doc = q["document"]
        role = doc["role"]
        equal(
            doc["byte_hash"], "sha256:" + receipt["files"][role + ".xlsx"], "Wrong query document"
        )
        blocks = {b["block_id"]: b for b in q["blocks"]}
        require(blocks and len(blocks) == len(q["blocks"]), "No distinct query blocks")
        parts = defaultdict(list)
        assertions = set()
        for clause in q["clauses"]:
            parts[clause["source_span"]["block_id"]].append(clause)
            if clause["statement_scope"] == "CURRENT_ORDER":
                assertions.update(clause["assertion_ids"])
        require(parts.keys() == blocks.keys(), "Missing clause block")
        for ident, block in blocks.items():
            loc = block["locator"]
            address = f"{role}/{loc['sheet']}/{loc['cells'][0]}"
            meta = cells.get(address, {})
            equal(meta.get("id"), ident, "Wrong block address")
            equal(meta["text"], key(block["raw_text"]), "Wrong raw block")
            equal(meta["spans"], len(parts[ident]), "Missing query clause")
            equal(meta["last"], key(parts[ident][-1]["raw_text"]), "Lost trailing clause")
            equal(
                key([c["clause_id"] for c in parts[ident]]), meta["clause_ids"], "Wrong clause set"
            )
            equal(key(parts[ident]), meta["clause_hash"], "Changed clause")
        for h in q["hits"]:
            require(
                all(c["assertion_id"] in assertions for c in h["contributions"]),
                "Noncurrent scored contribution",
            )
        issued.add(q["row_id"])
    if receipt["trace"]["policy"] == "row":
        equal(sorted(issued), observed["query_rows"], "Omitted row, including a zero-hit query")


def _evidence(obs, expected):
    for location, cell in expected.items():
        equal(obs["evidence"].get(location), cell["scope"], "Missing or relabelled cell")
        coverage = obs["coverage"][location]
        equal(coverage["text"], cell["text"], "Native text or trailing exception lost")
        equal(coverage["length"], cell["length"], "Truncated cell")
        require(coverage["spans"] >= 1 and checksum(coverage["last"]), "No final span")
        require(checksum(obs["lineages"][location]), "Missing lineage")


def verify_audit_fields(receipt, arm):
    """The separate audit measures additional work after ordinary discovery."""
    fields = {"normalization", "native_receipts", "order_check"}
    require(
        fields.intersection(receipt) == (fields if arm == "audit" else set()),
        f"Unexpected or incomplete audit fields on {arm}",
    )


def measure(pins, receipt, arm, ref):
    verify_audit_fields(receipt, arm)
    policy = "function" if arm in FACTORS or arm == "audit" else arm
    trace = receipt["trace"]
    obs = receipt["observed"]
    knowledge = pins["library"][arm if arm in FACTORS else "full"]
    common = dict(
        policy=policy,
        limit=pins["k"],
        components=pins["components"],
        budget=pins["budget"],
        runtime_sha256=pins["software"]["runtime"],
        files=pins["files"],
        preparation_limit=pins["preparation_limit"],
        knowledge_id=knowledge["snapshot"],
        knowledge_hash=knowledge["hash"],
        knowledge_files=knowledge["files"],
        isolation=dict(orders=[pins["case_id"]], reference_visible=False),
        trace_hash=key(trace),
        row_hit_hash=key(trace["queries"]),
    )
    equal({k: receipt[k] for k in common}, common, f"Uncontrolled factor on {arm}")
    verify_sources(pins, receipt)
    for k in ("order_hash", "preparation_hash", "plan_hash", "decision_hash", "report_hash"):
        require(checksum(receipt[k]), f"Malformed {k}")
    require(
        set(receipt["obligations"])
        == {"requirements", "root", "residual", "clauses", "allocations", "guards"}
        and all(map(checksum, receipt["obligations"].values())),
        "Missing obligations",
    )
    binding = dict(
        policy="row" if arm == "fixed" else policy,
        row_limit=pins["k"],
        order_snapshot_id=receipt["order_snapshot_id"],
        order_content_hash=receipt["order_hash"],
        knowledge_snapshot_id=knowledge["snapshot"],
        inventory_function_ids=sorted(CATALOG),
        index_version=pins["components"]["index"],
        scoring_version=pins["components"]["scoring"],
        raw_revision_ids=obs["raw"],
    )
    equal(
        obs["expanded"],
        obs["raw"] if arm == "fixed" else trace["expanded_revision_ids"],
        "Wrong candidate pool",
    )
    equal({k: trace[k] for k in binding}, binding, "Trace binding")
    equal(receipt["search_complete"], obs["complete"], "Search status")
    require(type(receipt["preparation_complete"]) is bool, "Preparation status")
    if policy == "function":
        require(not trace["queries"], "Unexpected row discovery")
    signed(encode(trace))
    full = set()
    for owner, ids in receipt["families"].items():
        equal(ids, sorted(CATALOG[owner]), "Partial candidate family")
        full.update(ids)
    frozen = arm == "fixed"
    pool = trace["raw_revision_ids"] if frozen else None
    equal(receipt["pool"], pool, "Changed replay pool")
    missing = sorted(full - set(pool)) if frozen else []
    equal(receipt["missing"], missing, "Changed omissions")
    equal(obs["checked"], sorted(full - set(missing)), "Incomplete candidate checks")
    equal(sorted(obs["checks"]), obs["checked"], "Missing checks")
    if frozen:
        reasons = {i["code"] for i in obs["issues"] if i["severity"] == "BLOCKING"}
        require("REPLAY_ONLY" in reasons and not obs["approval_eligible"], "Operational replay")
        require(
            not missing or (not obs["complete"] and "INCOMPLETE_CANDIDATE_POOL" in reasons),
            "Missing pool not acknowledged",
        )
    require("advice" not in receipt, "Unregistered model run")
    _trace_sources(receipt)
    verify_scalars(receipt, pins["cells"])
    verify_observations(receipt)
    _resources(receipt)
    _evidence(obs, pins["cells"])
    grade = observe(ref, obs)
    # Dependencies prepared after the initial expansion are reported separately.
    grade["metrics"]["candidate_checked"] = [
        sum(
            bool(set(obs["checked"]) & {p.get(f) for p in ref["acceptable_plans"]}) for f in CATALOG
        ),
        grade["metrics"]["candidate_after"][1],
    ]
    return grade


def _same(left, right):
    for k in IDENTITIES:
        equal(left[k], right[k], f"Changed control {k}")
    packets = left["source"]["preparation"]["packets"]
    paired = right["source"]["preparation"]["packets"]
    for owner in packets.keys() & paired.keys():
        a, b = packets[owner], paired[owner]
        if encode(a["context"]) == encode(b["context"]):
            equal(a["candidates"], b["candidates"], "Unequal retrieval for the same packet context")
    shared = set(left["observed"]["checked"]) & set(right["observed"]["checked"])
    for revision in shared:
        equal(
            left["observed"]["checks"][revision],
            right["observed"]["checks"][revision],
            "Unequal checks on shared candidates",
        )
    for k in INVARIANT:
        equal(left["observed"][k], right["observed"][k], f"Changed source {k}")


def _replay(row, fixed, score, grade, ref):
    equal(row["trace"], fixed["trace"], "Different replay trace")
    equal(row["families"], fixed["families"], "Different fixed-pool obligation families")
    equal(score["result"], signed(encode(row["trace"])), "Score-only drift")
    equal(row["obligations"], score["obligations"], "Different replay obligations")
    equal(fixed["pool"], score["result"]["pool"], "Different score-only shortlist")
    require(type(score["elapsed_ns"]) is int and score["elapsed_ns"] > 0, "Missing score latency")
    require(not grade["violations"], "Duplicate decisions in replay")
    obs = fixed["observed"]
    checked = _choice(dict(obs["decisions"]), ref)
    checked.update(
        issues=obs["issues"],
        failures=grade["failures"],
        correct_abstention=grade["metrics"]["correct_unresolved"],
    )
    return dict(
        score=_hypothetical(score["result"], fixed, ref),
        checked=checked,
        complete=obs["complete"],
        missing=fixed["missing"],
        obligations=fixed["obligations"],
        score_ns=score["elapsed_ns"],
        checked_ns=fixed["usage"]["elapsed_ns"],
        missing_dependency=("PULSE.1" in fixed["missing"] and "SEND.1" in fixed["pool"]),
    )


def compare(pins, data, ref):
    """Validate one pair. A missing arm cannot be converted to an abstention."""
    require(set(data) == {*DISCOVERY, "fixed", "score"}, "Missing comparison")
    require(
        pins["case_id"] == ref["case_id"]
        and pins["family"] == ref["family"]
        and pins["reference"] == digest(encode(ref)),
        "Unbound answer",
    )
    arms = {k: measure(pins, data[k], k, ref) for k in (*DISCOVERY, "fixed")}
    for left, right in combinations(arms, 2):
        _same(data[left], data[right])
    diagnostic = _replay(data["row"], data["fixed"], data["score"], arms.pop("fixed"), ref)
    return dict(discovery=arms, diagnostic=diagnostic)


def controls(pins, base, arms, ref):
    """Measure separate changes after the two primary experiments."""
    require(set(arms) == {"audit", *FACTORS}, "Missing control")
    verify_audit_fields(base, "function")
    audit = arms["audit"]
    measure(pins, audit, "audit", ref)
    _same(base, audit)
    for k in (
        "trace_hash",
        "preparation_hash",
        "plan_hash",
        "decision_hash",
        "report_hash",
        "observed",
    ):
        equal(audit[k], base[k], f"Audit control did not reproduce {k}")
    normalization, marginal = inspect_audit(audit)
    on, off = normalization["with"], normalization["without"]
    equal(on["language"], "mica-v1", "No language profile")
    require(off["language"] is None, "Language profile still active")
    for k in ("native", "control", "clauses"):
        equal(on[k], off[k], f"Unpaired normalization {k}")
    for sample in (on, off):
        require(
            all(checksum(sample[k]) for k in ("native", "control", "interpretation"))
            and all(
                type(sample[k]) is int and sample[k] >= 0
                for k in ("clauses", "unparsed", "assertions", "requirements", "elapsed_ns")
            ),
            "Incomplete interpretation",
        )
    equal(marginal["plan_hash"], base["plan_hash"], "Plan selection changed")
    equal(marginal["validated"], base["observed"]["approval_eligible"], "Report changed")
    equal(
        marginal["codes"], sorted({i["code"] for i in base["observed"]["issues"]}), "Changed issues"
    )
    if "coverage_removed" in marginal:
        gap = marginal["coverage_removed"]
        require(
            gap["plan_hash"] != base["plan_hash"]
            and gap["validated"] is False
            and gap["planner_only"] == marginal["planner_only"]
            and "COVERAGE_REPLAY_MISMATCH" in gap["codes"],
            "Invalid removal control",
        )
    require(not marginal["validated"] or "coverage_removed" in marginal, "Omitted removal")
    results = {}
    for factor in FACTORS:
        receipt = arms[factor]
        results[factor] = measure(pins, receipt, factor, ref)
        for k, v in base["obligations"].items():
            if factor != "rules" or k != "guards":
                equal(receipt["obligations"][k], v, "Ablation changed ordinary obligations")
        for k in ("order_hash", "order_snapshot_id"):
            equal(base[k], receipt[k], f"Different order under {factor}")
        for k in INVARIANT:
            equal(base["observed"][k], receipt["observed"][k], f"Changed source under {factor}")
    return dict(normalization=normalization, order_check=marginal, **results)
