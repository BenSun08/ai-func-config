"""Public route segments preserve the exact external function identifier."""

import pytest
from pydantic import TypeAdapter, ValidationError

from busconfig.api.boundary import FunctionSegment, function_segment


@pytest.mark.parametrize(
    "value", ["F-01", "F+1", ".", "..", "光/1", "A\\B", "~TQ", "~", "A#?%B", "é", "e\u0301"]
)
def test_literal_and_escaped_function_ids(value):
    segment = function_segment(value)
    assert TypeAdapter(FunctionSegment).validate_python(segment) == value
    assert segment not in {".", ".."} and "/" not in segment and "\\" not in segment
    if value in {"F-01", "F+1"}:
        assert value == segment


@pytest.mark.parametrize(
    "segment",
    ["~", "~+", "~QSxC", "~QSBC", "~AA", "~QQ", "~_w", ".", "..", "a\\b", "a,b", "a b", 7],
)
def test_invalid_or_ambiguous_segments(segment):
    with pytest.raises(ValidationError):
        TypeAdapter(FunctionSegment).validate_python(segment)
