"""A reviewer value obeys the same comparison type as a native input."""

import pytest

from busconfig.domain.contracts import AttributeSpec
from busconfig.validation.candidate import valid_order_value


@pytest.mark.parametrize(
    ("kind", "operator", "unit", "domain", "accepted", "refused"),
    [
        ("BOOLEAN", "EQ", None, None, False, (0, 1, "false", "", None)),
        ("INTEGER", "EQ", "1", None, 0, (False, 0.0, "0", None)),
        (
            "DECIMAL",
            "EQ",
            "ms",
            None,
            {"value": 0, "unit": "ms"},
            (0, False, {"value": 0, "unit": "s"}),
        ),
        ("INTEGER", "RANGE_WITHIN", "1", None, (0, 3), ((3, 0), (False, 1), (0,), (0, "3"))),
        (
            "ENUM",
            "ONE_OF",
            None,
            ("lime", "mint"),
            ("mint", "lime"),
            ((), ("mint", "mint"), "other", False),
        ),
        ("STRING_ID", "EQ", None, None, "token", ("", "  ", None, True, 0)),
        ("ORDERED_SEQUENCE", "SEQUENCE_EQUALS", None, None, (0, True, 1), ((), (None,), [1, None])),
    ],
)
def test_review_value_type_and_domain(kind, operator, unit, domain, accepted, refused):
    spec = AttributeSpec(
        attribute_code="reading",
        value_type=kind,
        comparison_operator=operator,
        unit=unit,
        domain=domain,
    )
    assert valid_order_value(spec, accepted)
    for value in refused:
        assert not valid_order_value(spec, value)


def test_identifier_with_unit_wrapper_is_not_a_scalar():
    spec = AttributeSpec(attribute_code="code", value_type="STRING_ID")
    assert not valid_order_value(spec, {"value": "token", "unit": "1"})
