"""Opt-in live verification for the pinned, isolated synthetic endpoint."""

import argparse
import json
import sys

from pydantic import field_validator

from busconfig.domain.contracts import DomainModel
from busconfig.models.client import Contract, ModelClient, ModelFailure, probe
from busconfig.settings import SettingsError, load_settings


class _NegativeControl(DomainModel):
    flag: bool

    @field_validator("flag")
    @classmethod
    def refuse_both_values(cls, value):
        raise ValueError("Synthetic local schema rejection")


def exercise_schema_failure(client: ModelClient):
    contract = Contract("negative-v1", "Return flag true in JSON.", _NegativeControl)
    try:
        client.complete(client.request(contract, {"answer": True}))
    except ModelFailure as error:
        if (
            error.code == "INVALID_SCHEMA"
            and len(client.attempts) == 2
            and all(a.status == "INVALID_SCHEMA" for a in client.attempts)
        ):
            return
        raise
    raise ModelFailure("NEGATIVE_CONTROL_FAILED")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exercise-failures", action="store_true")
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        if settings.model_mode != "http":
            raise ModelFailure("EXPLICIT_HTTP_REQUIRED")
        live = ModelClient(settings)
        probe(live)
        results = {"probe": live.report()}
        if args.exercise_failures:
            negative = ModelClient(settings)
            exercise_schema_failure(negative)
            results["intentional_schema_failure"] = negative.report()
            small = settings.model_copy(update={"model_timeout_seconds": 0.1})
            timeout = ModelClient(small)
            try:
                probe(timeout)
            except ModelFailure as error:
                if (
                    error.code != "MODEL_TIMEOUT"
                    or any(a.status != "MODEL_TIMEOUT" for a in timeout.attempts)
                    or len(timeout.attempts) != 1 + small.model_transport_retries
                ):
                    raise
                results["intentional_timeout"] = timeout.report()
            else:
                raise ModelFailure("TIMEOUT_NOT_REPRODUCED")
        print(json.dumps(results, sort_keys=True))
        return 0
    except (SettingsError, ModelFailure) as error:
        print(str(error), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
