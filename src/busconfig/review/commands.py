"""Strict service commands. Identity is supplied by the authenticated caller."""

from typing import Annotated, ClassVar

from pydantic import Field

from busconfig.domain.contracts import (
    ConfigRevisionId,
    DecisionRevisionId,
    FunctionId,
    Identifier,
    Nonblank,
    VersionedModel,
)
from busconfig.persistence.records import Mutation


class RevisionCommand(VersionedModel):
    action: ClassVar[str]
    order_id: Identifier
    expected_decision_revision_id: DecisionRevisionId
    expected_generation: Annotated[int, Field(ge=0)]
    actor: Identifier
    reason: Nonblank
    key: Annotated[Identifier, Field(max_length=160)]

    def mutation(self):
        return Mutation(
            order_id=self.order_id,
            action=self.action,
            key=self.key,
            actor=self.actor,
            expected_revision_id=self.expected_decision_revision_id,
            expected_generation=self.expected_generation,
            reason=self.reason,
            inputs=self.model_dump(mode="json", exclude=set(RevisionCommand.model_fields)),
        )


class ReplaceSelectionCommand(RevisionCommand):
    action = "REPLACE"
    function_id: FunctionId
    config_revision_id: ConfigRevisionId


class ClearSelectionCommand(RevisionCommand):
    action = "CLEAR"
    function_id: FunctionId
