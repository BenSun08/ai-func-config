"""Shared immutable native inputs. Nothing here loads reference outcomes."""

from functools import cache

import pytest


@pytest.fixture(scope="session")
def native_bundle(tmp_path_factory):
    from synthetic.renderers.demo import render_demo

    folder = tmp_path_factory.mktemp("pipeline") / "bundle"
    render_demo(folder)
    return folder


@pytest.fixture(scope="session")
def release(native_bundle):
    from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge

    src = native_bundle / "knowledge"
    return compile_knowledge(
        KnowledgeInputs.model_validate_json((src / "knowledge-inputs.json").read_bytes()),
        directory=src,
    ).validated_snapshot()


@pytest.fixture(scope="session")
def load_case(native_bundle, release):
    from busconfig.orders.native import load_native_order

    @cache
    def read(name):
        return load_native_order(native_bundle / "orders" / name, release)

    return read


@pytest.fixture
def db():
    from tests.postgres import isolated_schema

    with isolated_schema() as database:
        yield database


@pytest.fixture(scope="session")
def review_bundle(tmp_path_factory):
    from synthetic.renderers.review import render_review

    folder = tmp_path_factory.mktemp("review") / "inputs"
    render_review(folder)
    return folder


@pytest.fixture(scope="session")
def review_case(review_bundle, release):
    from busconfig.orders.native import load_native_order

    @cache
    def load(name):
        return load_native_order(review_bundle / "orders" / name, release)

    return load


@pytest.fixture
def site(db, tmp_path):
    from tests.http_cases import Session, with_server

    with with_server(Session(db, tmp_path / "api")) as session:
        yield session
