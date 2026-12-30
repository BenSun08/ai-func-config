import pytest

from synthetic.renderers.desktop import render
from tests.desktop.helpers import Client


@pytest.fixture(scope="session")
def prism(tmp_path_factory):
    return render(tmp_path_factory.mktemp("prism") / "展车", reviewed=True)


@pytest.fixture
def library_client(tmp_path, prism):
    client = Client(tmp_path)
    try:
        client.create()
        client.publish_library(prism / "library.xlsx")
        yield client
    finally:
        client.close()


@pytest.fixture
def released(library_client, prism):
    key = library_client.import_experience(prism)["draft"]
    library_client.publish_experience(key)
    return library_client


@pytest.fixture
def bound(released, prism):
    released.bind(prism)
    return released


@pytest.fixture
def confirmed(bound):
    bound.confirm(bound.run())
    return bound
