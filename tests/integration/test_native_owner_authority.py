"""Identity and coverage of signed schedules come from the original cells."""

from contextlib import closing

from openpyxl import load_workbook

from busconfig.domain.order_sources import LINK_POLICY
from busconfig.pipeline import run_pipeline
from synthetic.inputs import iter_order_inputs
from synthetic.renderers import fixtures
from tests.integration.test_native_profiles import read
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_negative_activation import JOINT, _relay
from tests.level_cases import _author, _hash, _release


def display_release(folder):
    """Compile a legitimate display field with the same name as a trim column."""
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    for lamp in world["functions"]["F-LAMP"]["revisions"].values():
        lamp["Component"] = "LAMP"
    manifest, data = _author(folder, world, ["Component"])
    source = data["attributes"]
    path = manifest.parent / source["original_path"]
    with closing(load_workbook(path)) as book:
        header, *rows = book["AttributeDefinitions"].rows
        columns = {c.value: i for i, c in enumerate(header)}
        [field] = [r for r in rows if r[columns["attribute_code"]].value == "Component"]
        field[columns["decision_role"]].value = "DISPLAY_ONLY"
        fixtures.save_native(book, path)
    source["byte_hash"] = _hash(path)
    return _release(manifest, data)


def test_published_attribute_does_not_rename_device_or_cancel_a_negative(tmp_path, site):
    release = display_release(tmp_path)
    clear = read(release, *_relay(tmp_path, "SET Component = LAMP", "v1", False))
    original = run_pipeline(clear, release)
    assert original.validation.approval_eligible and dict(original.plan.selections) == JOINT

    docs = _relay(tmp_path, "SET Component = LAMP", "v1", True)
    _, run, info = run_sources(site, release, docs)
    assert not info["can_approve"]
    assert site.runner.repo.snapshot("TRIAL", 1).context["link_policy"] == LINK_POLICY
    assert run["status"] == "WAITING_REVIEW"
    assert any(
        i["code"] == "DEPENDENCY_CONFLICT" and i["resolution_target"] == "F-LAMP"
        for i in info["report"]["issues"]
    )
    deny_signature(site, info)
