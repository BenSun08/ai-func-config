"""Use the public Prism controls and a separate H. Never grant H to the worker."""

from io import BytesIO
from zipfile import ZipFile

import pytest

from evals.desktop.acquire import observe
from evals.desktop.development import EXPERIENCE, LIBRARY, REVIEWED_EXPERIENCE, prepare
from evals.desktop.protocol import Attempt, identity
from evals.selection.coverage import Frozen, report
from evals.selection.reference import Catalog, read_reference
from synthetic.renderers.desktop import FAMILIES
from tests.desktop.expected import ALTERNATIVE, COMPLETE
from tests.desktop.test_comparison import MARKER, change
from tests.unit.test_reference_alignment import write


def inventory():
    rows = []
    for system, stem, name, _, prop, first, second in FAMILIES:
        for index, (suffix, value) in enumerate([("A", first), ("B", second)], 1):
            rows.append(
                dict(
                    system=system,
                    function=f"F-{stem}",
                    choice=f"{stem}-{suffix}.1",
                    name=name,
                    local_function="8.2",
                    local_choice=f"8.2.0{index}",
                    choice_name=value,
                    body_digest=identity([f"{name} · {value}", f"设置 {prop} = {value}"]),
                    row=len(rows) + 3,
                )
            )
    return Catalog.parse(dict(release=LIBRARY, version="PRISM.1", scope="PRISM", rows=rows))


def test_reviewed_demo_retains_all_exposed_orders_and_independent_labels(tmp_path):
    legacy, before, original = prepare(tmp_path / "legacy", reviewed=False)
    current, after, settings = prepare(tmp_path / "current")
    assert before == after and settings == original
    assert current.label_commitment == legacy.label_commitment
    assert current.max_nodes == legacy.max_nodes and current.build == legacy.build
    assert REVIEWED_EXPERIENCE != EXPERIENCE
    for left, right in zip(legacy.cases, current.cases, strict=True):
        assert left.experience == EXPERIENCE and right.experience == REVIEWED_EXPERIENCE
        assert left.order == right.order and left.groups == right.groups
        assert left.native() == right.native() and left.library == right.library
        assert left.files.keys() == right.files.keys()
        assert {k for k in left.files if left.files[k] != right.files[k]} == {"experience"}


def first(c, catalog, folder):
    plan, _, settings = prepare(folder)
    case = next(case for case in plan.cases if case.order == "complete")
    (arm,) = plan.arms
    head = c.run(max_nodes=plan.max_nodes)
    root, model = observe(c, case, plan, arm, head, settings[arm.name])
    attempt = Attempt(
        registration=identity(plan),
        build=plan.build,
        order=case.order,
        arm=arm.name,
        configuration=arm.configuration,
        scope=plan.scope(case),
        attempt=1,
        stage="complete",
        effective=model["effective"],
        dispatches=model["dispatches"],
        fallback=model["fallback"],
        uncertain=False,
        failure=None,
        r0=root,
    )
    assert not attempt.dispatches and not attempt.fallback
    return Frozen.from_attempt(catalog, plan, attempt)


def observed_groups(c, revision):
    choices = c.rows("choices", revision=revision)
    groups = []
    for entry in c.rows("coverage", revision=revision):
        function = entry["function"]
        rows = [r for r in choices if r["function"] == function]
        ids = {key for r in rows for check in r["checks"] for key in check["evidence_ids"]}
        groups.append(
            dict(
                function=function,
                choices=[r["choice"] for r in rows if r["selected"]],
                verified=[r["choice"] for r in rows if r["eligible"]],
                candidates=entry["candidates"],
                evidence=sorted(ids),
                trace=identity([entry, rows]),
            )
        )
    return groups


def reviewed(c, r0):
    child = change(c, "fan", "west")
    confirmation = c.confirm(child)
    assert confirmation["r0"] == r0.root and confirmation["revision"] == child["revision"]
    assert confirmation["receipt"] == c.state["confirmed"] and not c.rows("issues")
    return Frozen.parse(
        r0.model_dump(mode="json")
        | dict(
            groups=observed_groups(c, child["revision"]),
            confirmation=confirmation["receipt"],
            receipt=child["snapshot"],
            revision=child["revision"],
            blocking=False,
        )
    )


def test_swapping_and_removing_native_h_changes_only_the_offline_report(bound, tmp_path):
    c = bound
    catalog = inventory()
    r0 = first(c, catalog, tmp_path / "registration")
    rn = reviewed(c, r0)
    assert any(e.startswith("sha256:") for group in rn.groups for e in group.evidence)
    assert c.selections(r0.root) == COMPLETE and c.selections()["F-FAN"] == ALTERNATIVE["F-FAN"]

    def deliver():
        result = c.mutate("export.pair", destination=c.pick(tmp_path, "destination"))
        assert result["receipt"] == rn.confirmation
        return {p.name: p.read_bytes() for p in (tmp_path / result["folder"]).iterdir()}

    def state():
        return (
            c.state,
            c.rows("revisions"),
            c.rows("confirmations"),
            c.rows("events"),
            c.rows("trace", target="model", revision=r0.root),
            c.app.store.db.total_changes,
            set(c.app.store.objects.iterdir()),
        )

    original = deliver()
    expected = state()
    meta = ("原生对照-v2", "complete", catalog.version, catalog.scope, LIBRARY)
    for labels, ordered, counts in [
        (COMPLETE, catalog.rows, (9, 8)),
        (COMPLETE, reversed(catalog.rows), (9, 8)),
        (ALTERNATIVE, catalog.rows, (0, 1)),
    ]:
        rows = [
            (
                r.system,
                f"{r.local_function} {r.name}",
                f"{r.local_choice} {r.choice_name}",
                "是" if labels[r.function] == r.choice else "否",
                r.body_digest,
                MARKER,
            )
            for r in ordered
        ]
        path = write(tmp_path, *rows, meta=meta)
        stages = report(catalog, read_reference(path), r0, rn)["stages"]
        for stage, tp in zip(("R0", "Rn"), counts, strict=True):
            values = stages[stage]["strict"]["overall"]
            assert (values["tp"], values["fp"], values["fn"]) == (tp, 9 - tp, 9 - tp)
            assert not stages[stage]["critical"]
        assert state() == expected

    path.rename(tmp_path / "withdrawn.xlsx")
    with pytest.raises(ValueError):
        read_reference(path)
    assert state() == expected and c.selections(r0.root) == COMPLETE
    assert deliver() == original and len(original) == 2
    for content in original.values():
        with ZipFile(BytesIO(content)) as archive:
            assert not any(MARKER.encode() in archive.read(k) for k in archive.namelist())
