"""D00 controls for exercising the scorer. No independent labels or live calls."""

import shutil
import sys
from dataclasses import asdict

from evals.desktop.acquire import collect, save, sealed
from evals.desktop.inventory import INVENTORY
from evals.desktop.protocol import (
    CRITERIA,
    EXPOSED,
    INPUTS,
    Allocation,
    Arm,
    Case,
    Group,
    Labels,
    Reference,
    ReferenceRow,
    Registration,
    digest,
    identity,
    implementation,
)
from evals.desktop.score import judge

LIBRARY = "sha256:23596542b01967b00d3f34da8611df54a3d6bb53ab286ee6f051dac78952e75d"
EXPERIENCE = "sha256:ec072de02d2a28c34848502e865e2350d775d7121d59df1e05b72eaa7aee2138"


# The original experience release above stays pinned for historical controls.
REVIEWED_EXPERIENCE = "sha256:a489cfbaecd649f43f94817dd98af614c52aa6398a7620def8ec86d6b09f7478"


def prepare(folder, build=None, *, reviewed=True):
    from desktop.installer.payload import ROOT, worker_files
    from synthetic.renderers.desktop import render
    from tests.desktop.expected import ALTERNATIVE, COMPLETE, SYSTEMS

    sample = render(folder / "prism", reviewed=reviewed)
    experience = REVIEWED_EXPERIENCE if reviewed else EXPERIENCE
    families = []
    for source in INVENTORY:
        data = asdict(source)
        if data.pop("exposed") is not True or data["split"] != "development":
            raise ValueError("Only the exposed Prism inventory belongs in this demo")
        families.append(Allocation(**data, platform="prism", exposure=("development",)))
    groups = tuple(
        Group(function=f, system=system, choices=(COMPLETE[f], ALTERNATIVE[f]), critical="ordinary")
        for system, f in SYSTEMS.items()
    )
    cases, refs = [], []
    for order in families[0].orders:
        dest = folder / "inputs" / order
        dest.mkdir(parents=True)
        workbook = {}
        for role in INPUTS:
            src = sample if role in {"library", "experience"} else sample / "orders" / order
            file = dest / (role + ".xlsx")
            shutil.copyfile(src / file.name, file)
            workbook[role] = digest(file.read_bytes())
        cases.append(
            Case(order=order, files=workbook, library=LIBRARY, experience=experience, groups=groups)
        )
        control = {"complete": COMPLETE, "alternative": ALTERNATIVE}.get(order)
        for group in groups:
            rows = tuple(
                ReferenceRow(
                    choice=choice,
                    mark=None
                    if not control
                    else ("yes" if control[group.function] == choice else "no"),
                )
                for choice in group.choices
            )
            refs.append(
                Reference(
                    order=order,
                    function=group.function,
                    system=group.system,
                    library=LIBRARY,
                    rows=rows,
                    must_block=False,
                )
            )
    if {c.native() for c in cases} != EXPOSED:
        raise ValueError("Changed development fixtures")
    labels = Labels(records=tuple(refs))
    settings = {"disabled": {"mode": "disabled"}}
    if build is None:
        build = identity({p.as_posix(): digest((ROOT / p).read_bytes()) for p in worker_files()})
    plan = Registration(
        version=CRITERIA["version"],
        study="prism-development",
        purpose="development",
        scorer=implementation(),
        build=build,
        client_evidence=None,
        label_commitment=identity(labels),
        max_nodes=10000,
        families=tuple(families),
        cases=tuple(cases),
        arms=(
            Arm(
                mode="disabled", configuration=identity(settings["disabled"]), transport="disabled"
            ),
        ),
        changes=(),
    )
    return plan, labels, settings


def demo(folder, worker=None, build=None):
    if bool(worker) != bool(build):
        raise ValueError("Supply both the verified worker and its manifest pin")
    folder.mkdir(parents=True)
    plan, labels, settings = prepare(folder, build)
    save(folder / "registration.json", plan)
    tag = collect(plan, folder / "inputs", settings, folder / "capture", worker or sys.executable)
    attempts = sealed(folder / "capture", plan, tag)
    save(folder / "controls.json", labels)
    report = judge(plan, attempts, labels)
    pin = save(folder / "report.json", report)
    total = report["modes"]["disabled"]["overall"]
    if (
        total["completed"] != 4
        or total["dispatches"]
        or total["raw"] != 36
        or total["comparable"] != 18
        or total["tp"] != 18
        or total["fp"]
        or total["fn"]
        or total["excluded"] != {"blank": 18}
        or report["decision"] != "insufficient"
    ):
        raise ValueError("Incomplete development control. Inspect the sanitized attempts.")
    return {
        "build": plan.build,
        "completed": total["completed"],
        "comparable": total["comparable"],
        "quarantined": total["excluded_count"],
        "dispatches": total["dispatches"],
        "registration": identity(plan),
        "seal": tag,
        "report": pin,
        "decision": "development_only",
    }
