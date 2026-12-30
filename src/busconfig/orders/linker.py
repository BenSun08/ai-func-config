"""Public order linking and trusted registry replay."""

from busconfig.domain.contracts import AliasRegistry, LinkedOrder, OrderInterpretation
from busconfig.domain.order_linking import derive_links
from busconfig.domain.order_sources import SCHEDULE_PARSER, link_policy
from busconfig.orders import mica_v2
from busconfig.orders.interpreter import valid_schedule
from busconfig.orders.mica import scope_issues
from busconfig.orders.replay import replay_issue


def resolve_links(order: OrderInterpretation, aliases: AliasRegistry) -> LinkedOrder:
    """Resolve an interpreted order using the supplied reviewed registry."""
    retained = {
        name: getattr(order, name)
        for name in OrderInterpretation.model_fields
        if name not in {"issues", "unresolved_items", "facts", "instances"}
    }
    if order.context is not None:
        if not valid_schedule(order):
            raise ValueError("Schedule reading no longer matches the order snapshot")
        # New interpretations use the current policy. Loading an immutable
        # LinkedOrder still recomputes its ledger with the original policy.
        retained["context"] = order.context.model_copy(
            update={"link_policy": link_policy(order, aliases)}
        )
        order = order.model_copy(update={"context": retained["context"]})
    # A clarification can relink the parent's source issues without reparsing.
    issues = mica_v2.effective_source_issues(order.context, order.assertions, order.issues)
    linked = LinkedOrder(
        **retained,
        registry=aliases,
        source_issue_ids=tuple(i.issue_id for i in issues),
        **derive_links(order, aliases, issues),
    )
    mica_v2.check_review(linked)
    return linked


def replay_linked_order(data: bytes | str, aliases: AliasRegistry) -> LinkedOrder:
    """Require a complete T06 artifact and the caller's pinned reviewed registry."""
    linked = LinkedOrder.model_validate_json(data)
    if linked.context is None or linked.registry != aliases:
        raise ValueError("Linked order requires the pinned reviewed registry")
    if any(
        i.code == "UNVERIFIED_ORDER_SCOPE" or i not in linked.issues for i in scope_issues(linked)
    ):
        raise ValueError("The retained decision rows or order scope do not replay")
    if (
        linked.context.language_profile == "mica-v1"
        or linked.context.schedule
        or any(
            d.layout_profile in mica_v2.HEADERS or d.parser_version == SCHEDULE_PARSER
            for d in linked.source_documents
        )
    ) and replay_issue(linked):
        raise ValueError("The retained native ledger does not replay")
    return linked
