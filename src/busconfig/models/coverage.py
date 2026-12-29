"""Proposal coverage shared by the desktop and service adapters. No transport dependencies."""

from busconfig.domain.diagnostics import public_issue_code


class ModelFailure(ValueError):
    """Safe issue code at the inference boundary. Never expose backend exception text."""

    def __init__(self, code: str, request_id: str | None = None):
        self.code = code
        self.request_id = request_id
        super().__init__(code)

    @property
    def public_code(self) -> str:
        return public_issue_code(self.code)


def require_coverage(submitted, expected, code):
    if len(submitted) != len(set(submitted)):
        raise ModelFailure("DUPLICATE_PROPOSAL")
    if set(submitted) - set(expected):
        raise ModelFailure(code)
    if set(expected) - set(submitted):
        raise ModelFailure("INCOMPLETE_PROPOSAL")
