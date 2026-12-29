import pytest

from synthetic.renderers.desktop import render
from tests.desktop.helpers import Client


@pytest.fixture(scope="session")
def prism(tmp_path_factory):
    return render(tmp_path_factory.mktemp("prism") / "展车")


@pytest.fixture
def library_client(tmp_path, prism):
    client = Client(tmp_path)
    try:
        client.create()
        client.publish_library(prism / "library.xlsx")
        yield client
    finally:
        client.close()
