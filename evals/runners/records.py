"""Canonical, type-preserving comparisons of isolated acquisition records."""

from evals.runners.references import digest, encode


def key(value):
    return "sha256:" + digest(encode(value))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def equal(left, right, reason):
    # Treat a boolean and a number as different observations.
    require(encode(left) == encode(right), reason)


def _check_digest(item, field):
    equal(item[field], key({k: v for k, v in item.items() if k != field}), f"Wrong {field}")


def _indexed(values, field):
    result = {v[field]: v for v in values}
    require(len(result) == len(values), f"Repeated {field}")
    return result


def _identifier(prefix, *parts):
    return prefix + "-" + digest(encode(parts))


def retained_candidates(packet):
    """Packet order fixes the first alternative offered to the optional advisor."""
    candidates = _indexed(packet["candidates"]["candidates"], "config_revision_id")
    equal(list(candidates), sorted(candidates), "Noncanonical candidate order")
    return candidates
