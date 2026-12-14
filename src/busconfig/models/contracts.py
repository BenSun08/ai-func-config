"""Trusted, packaged prompts and guarded transfer from syntax to semantics."""

from importlib.resources import files

from busconfig.domain.serialization import canonical_json
from busconfig.models.client import Contract, ModelFailure


def prompt(name, output):
    content = files("busconfig").joinpath("prompts", name + ".txt").read_text(encoding="utf-8")
    return Contract(name + "-v2", content, output)


def query(client, contract, payload, validate, **options):
    request = client.request(contract, payload, **options)
    response = client.complete(request)
    try:
        data = contract.output.model_validate_json(canonical_json(response.content))
        proposal = validate(data)
    except ModelFailure as failure:
        client.record_validation(response, failure.code)
        raise ModelFailure(failure.code, request.request_id) from None
    client.record_validation(response)
    return proposal


def require_coverage(submitted, expected, code):
    if len(submitted) != len(set(submitted)):
        raise ModelFailure("DUPLICATE_PROPOSAL")
    if set(submitted) - set(expected):
        raise ModelFailure(code)
    if set(expected) - set(submitted):
        raise ModelFailure("INCOMPLETE_PROPOSAL")
