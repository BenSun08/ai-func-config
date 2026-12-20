"""Rehearse the same committed operator workflow used by a local Linux installation."""

import pytest


@pytest.fixture(scope="session")
def deployed(tmp_path_factory):
    from tests.release_cases import exercise

    return exercise(tmp_path_factory.mktemp("release"))
