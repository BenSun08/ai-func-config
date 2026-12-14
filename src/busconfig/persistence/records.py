"""Persistence command identity and audit data, independent from HTTP and jobs."""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from pydantic import Field

from busconfig.domain.contracts import FactValue, Identifier, Nonblank, VersionedModel
from busconfig.domain.immutable import FrozenMap


class Conflict(ValueError):
    """A named conflict safe to report without database or actor details."""


class Missing(LookupError):
    """The requested immutable artifact or order does not exist."""


class Mutation(VersionedModel):
    order_id: Identifier
    action: Identifier
    actor: Identifier
    key: Annotated[Identifier, Field(max_length=160)]
    expected_revision_id: Identifier | None
    expected_generation: Annotated[int, Field(ge=0)]
    reason: Nonblank
    inputs: FrozenMap[str, FactValue]


@dataclass(frozen=True)
class OrderState:
    order_id: str
    input_generation: int
    working_revision_id: str | None
    approved_revision_id: str | None


@dataclass(frozen=True)
class Event:
    sequence: int
    request: Mutation
    generation: int
    revision_id: str | None
    occurred_at: datetime
