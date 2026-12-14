"""Author an extended Mica demo from native sources, independently of evaluation results."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from busconfig.domain.contracts import DocxLayoutProfile, SourceDocument
from busconfig.ingest.docx_parser import parse_docx
from busconfig.knowledge.compiler import COLUMNS as ATTR_COLUMNS
from busconfig.knowledge.compiler import AttributeDefinition
from busconfig.knowledge.engineering import parent_material
from busconfig.knowledge.rules import COLUMNS as RULE_COLUMNS
from synthetic.inputs import iter_order_inputs
from synthetic.renderers import fixtures

REVIEWER = "Fictional Mica engineering desk"
# Reviewed Mica bench R1 applies only to these exact native library bytes.
REVIEWED_DOCX = "sha256:27c16921215ce6853fb329665de4f2b2adf55b6d52f374630f9ce526893cab80"
PORT = dict(
    signal_identity="CALL-EDGE",
    polarity_or_encoding="rising",
    timing="pulse-8ms",
    reset="low-after-pulse",
)
PARENTS = {
    "F-LEVEL": ("awake_step", "ignore_asleep"),
    "F-CALL": ("count_once",),
    "F-BEACON": ("paired_beacons",),
    "F-TAG": ("while_enabled",),
}
FIELDS = {
    "binding": ("STRING_ID", "EQ", "Current connection"),
    "mechanism": ("ENUM", "EQ", "Mechanism"),
    "sequence": ("ORDERED_SEQUENCE", "SEQUENCE_EQUALS", "Control description"),
    "lens": ("STRING_ID", "EQ", "Preferred lens"),
    "resets_on_clear": ("BOOLEAN", "EQ", "Reset on CLEAR"),
    "socket": ("STRING_ID", "EQ", "Socket"),
    "mode": ("ENUM", "ONE_OF", "Counting mode"),
    "emit_delay_ms": ("INTEGER", "EQ", "Reviewed event trace"),
    "input": ("STRING_ID", "EQ", "Lamp source"),
    "output": ("STRING_ID", "EQ", "Lamp output"),
}
DOMAINS = {"mode": ["local", "announced"], "mechanism": ["momentary", "latching"]}
ROLES = {"lens": "PREFERENCE", "emit_delay_ms": "DISPLAY_ONLY", "output": "DISPLAY_ONLY"}


def _definitions():
    for key, (kind, operator, hint) in FIELDS.items():
        yield dict(
            attribute_code=key,
            value_type=kind,
            unit="ms" if key.endswith("_ms") else None,
            domain=DOMAINS.get(key),
            applicability_predicate="always",
            comparison_operator=operator,
            decision_role=ROLES.get(key, "REQUIRED_CONDITION"),
            order_evidence_hints=hint,
            definition_evidence="Mica field review R1 / " + key,
            missing_policy="UNKNOWN",
            schema_version="1.0",
        )


def _eq(signal):
    return dict(operator="EQ", signal=signal, value=True)


def _review(unit, fields, values, parents):
    claims = []
    ports = []
    behavior = None
    citations = {}

    def cite(*blocks):
        citations.update({b.block_id: b.raw_text for b in blocks})
        return [b.block_id for b in blocks]

    for key in PARENTS.get(unit.function_id, ()):
        claims.append(dict(attribute_code=key, value=True, evidence_ids=cite(*parents)))
    if unit.function_id == "F-LAMP":
        claims.append(
            dict(
                attribute_code="steady_supply",
                value=fields["input"] == "supply",
                evidence_ids=cite(values["behavior"]),
            )
        )
    if fields.get("emits") == "CALL-EDGE":
        refs = cite(*parents, values["emits"], values["emit_delay_ms"])
        ports = [dict(name="event", direction="OUT", evidence_ids=refs, **PORT)]
        behavior = dict(
            evidence_ids=refs,
            defaults={"count": 0, "event": False},
            rules=[
                dict(
                    condition=_eq("button"), output="count", value=1, trigger="RISING", delay_ms=0
                ),
                dict(
                    condition=_eq("button"),
                    output="event",
                    value=True,
                    trigger="RISING",
                    delay_ms=fields["emit_delay_ms"],
                    timeout_ms=8,
                    reset_value=False,
                    polarity="ACTIVE_HIGH",
                ),
            ],
        )
    elif fields.get("input") == "CALL-EDGE":
        refs = cite(
            *(
                values[k]
                for k in ("input", "output", "behavior", "set_delay_ms", "ack_clear_delay_ms")
            )
        )
        ports = [dict(name="request", direction="IN", evidence_ids=refs, **PORT)]
        behavior = dict(
            evidence_ids=refs,
            defaults={"lamp": False},
            rules=[
                dict(
                    condition=_eq("request"),
                    output="lamp",
                    value=True,
                    trigger="RISING",
                    delay_ms=fields["set_delay_ms"],
                    reset=_eq("ack"),
                    reset_value=False,
                    reset_delay_ms=fields["ack_clear_delay_ms"],
                )
            ],
        )
    return dict(
        function_id=unit.function_id,
        config_revision_id=unit.config_revision_id,
        citations=citations,
        claims=claims,
        ports=ports,
        formal_behavior=behavior,
    )


def _attributes(folder, inputs, world):
    doc = SourceDocument(**inputs["library"])
    if doc.byte_hash != REVIEWED_DOCX:
        raise ValueError("New Mica library requires another engineering review")
    layout = DocxLayoutProfile.model_validate_json((folder / "library-layout.json").read_bytes())
    library = parse_docx(
        doc.model_copy(update={"original_path": str(folder / doc.original_path)}), layout
    )
    parents = parent_material(library)
    book = fixtures.workbook()
    columns = tuple(AttributeDefinition.model_fields)
    fixtures.table(
        book, "AttributeDefinitions", columns, ([d[k] for k in columns] for d in _definitions())
    )
    rows = []
    revisions = []
    for u in library.configurations:
        fields = world["functions"][u.function_id]["revisions"][u.config_revision_id]
        body = library.effective_configuration_body(u.configuration_heading_id)
        values = {
            b.raw_text: body[i + 1]
            for i, b in enumerate(body)
            if b.locator.cell and b.locator.cell[1] == 0 and b.raw_text in fields
        }
        for code, value in fields.items():
            if code not in FIELDS:
                continue
            rows.append(
                (
                    u.function_id,
                    u.config_revision_id,
                    code,
                    "configuration",
                    "ms" if code.endswith("_ms") else None,
                    "KNOWN",
                    value,
                    "CONFIRMED",
                    REVIEWER,
                    doc.document_id,
                    doc.business_revision,
                    doc.byte_hash,
                    values[code].locator.xml_path,
                    "1.0",
                )
            )
        revisions.append(_review(u, fields, values, parents[u.function_heading_id]))
    fixtures.table(book, "ConfigAttributes", ATTR_COLUMNS, rows)
    inputs["engineering"] = dict(
        library_hash=doc.byte_hash,
        source_ref="MICA-BENCH.1",
        reviewer=REVIEWER,
        review_state="CONFIRMED",
        revisions=revisions,
    )
    fixtures.save_native(book, folder / inputs["attributes"]["original_path"])


def _experience(folder, inputs, world):
    item = world["dependency_rules"]["FOLLOW.1"]
    effect = dict(
        parent=item["when_selected"],
        function_id=item["requires"]["function_id"],
        allowed_configs=[item["requires"]["config_revision_id"]],
    )
    condition = {"op": "eq", "path": "count_once", "value": True}
    book = fixtures.workbook()
    fixtures.table(
        book,
        "Rules",
        RULE_COLUMNS,
        [
            (
                "FOLLOW",
                "1",
                "FOLLOW.1",
                "mica",
                "2025-01-01",
                None,
                "REQUIRE_DEPENDENCY",
                condition,
                effect,
                "HARD",
                [],
                "Mica call bench R1",
                item["basis"],
                "Mica bench",
                "CONFIRMED",
                REVIEWER,
                "1.0",
            )
        ],
    )
    inputs["fact_paths"] = {"count_once": "BOOLEAN"}
    fixtures.save_native(book, folder / inputs["experience"]["original_path"])


def _composition(folder, inputs, world):
    reviewed = world["composition_templates"]["RELAY.1"]
    obligations = []
    for clause, owner, role, signal, output in (
        ("count", "F-CALL", "Count once", "button", "count"),
        ("emit", "F-CALL", "Publish pulse", "button", "event"),
        ("activate", "F-LAMP", "Latch", "request", "lamp"),
        ("clear", "F-LAMP", "Acknowledge", "ack", "lamp"),
    ):
        obligations.append(
            dict(
                clause_id=clause,
                function_id=owner,
                role=role,
                inputs=[signal],
                outputs=[output],
                behavior=reviewed["obligations"][owner],
                required_fields={"input": "CALL-EDGE", "steady_supply": False}
                if clause == "activate"
                else {},
                source_ref="Mica bench R1",
            )
        )
    steps = []
    previous = {}
    for row in reviewed["reviewed_trace"]:
        delta = {k: v for k, v in row.items() if previous.get(k) != v}
        steps.append(
            dict(
                ms=row["ms"],
                inputs={k: v for k, v in delta.items() if k in ("button", "ack")},
                changes={
                    name: delta[key]
                    for name, key in (
                        ("event", "call_edge"),
                        ("count", "count"),
                        ("lamp", "lamp_on"),
                    )
                    if key in delta
                },
                witnesses={20: ["count", "emit"], 28: ["activate"], 72: ["clear"]}.get(
                    row["ms"], []
                ),
            )
        )
        previous = row
    template = dict(
        template_id="RELAY",
        revision="1",
        template_revision_id="RELAY.1",
        requirement_pattern="COUNT_AND_LIGHT",
        required_clauses={r["clause_id"]: r["role"] for r in obligations},
        participants=["F-CALL", "F-LAMP"],
        obligations=obligations,
        connections=[
            dict(
                producer="F-CALL",
                output="event",
                consumer="F-LAMP",
                input="request",
                source_ref="Mica CALL-EDGE",
                **PORT,
            )
        ],
        operating_domain=reviewed["domain"],
        interface_assumptions="BUTTON, NACRE/local-event-6, ACK and CALL-LIGHT",
        dependencies=[
            dict(when_participating="F-CALL", requires="F-LAMP", source_ref="Mica bench R1")
        ],
        verification_method="EVENT_TRACE",
        verification_basis=reviewed["verifier"],
        trace=steps,
        source_ref="MICA-BENCH.1",
        owner="Mica bench",
        review_state="CONFIRMED",
        reviewer=REVIEWER,
    )
    document = {"schema_version": "1.0", "templates": [template]}
    (folder / inputs["compositions"]["original_path"]).write_text(
        yaml.safe_dump(document, sort_keys=False), encoding="utf-8"
    )


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _author(folder, world):
    path = folder / "knowledge-inputs.json"
    inputs = json.loads(path.read_bytes())
    _attributes(folder, inputs, world)
    _experience(folder, inputs, world)
    _composition(folder, inputs, world)
    for key in ("attributes", "experience", "compositions"):
        doc = inputs[key]
        doc["byte_hash"] = "sha256:" + _digest(folder / doc["original_path"])
        doc["business_revision"] = "MICA-ENGINEERING-R1"
    path.write_text(json.dumps(inputs, indent=2) + "\n", encoding="utf-8")


def _additional_orders(folder, world, inventory):
    """Add one full fit schedule and a distinct cross-table disagreement."""
    logic = {
        "A": "Shelf light",
        "B": "Use DIAL-A with a momentary contact. "
        "While awake step 0/2/5/0, otherwise ignore presses.",
    }
    absent = ("Aisle and desk beacons", "Route tag", "Stop request", "Call lamp")
    for name, revision, tables in (
        (
            "complete",
            "Mica-full-r1",
            {
                "logic": [logic],
                "trim": [{"A": label, "B": False, "D": "trim desk"} for label in absent],
            },
        ),
        (
            "E19",
            "Mica-dispute-r1",
            {
                "logic": [logic],
                "pins": [{"A": "Shelf dial", "B": "DIAL-B"}],
            },
        ),
    ):
        directory = folder / "orders" / name
        directory.mkdir()
        for role, cells in tables.items():
            rows = {f"{role}-{i}": {"row": i, "cells": values} for i, values in enumerate(cells, 4)}
            book, locations = fixtures.order_table(revision, role, world["tables"][role], rows)
            path = directory / (role + ".xlsx")
            fixtures.save_native(book, path)
            inventory.append(
                dict(
                    path=path.relative_to(folder).as_posix(),
                    role=role,
                    business_revision=revision,
                    layout_profile=f"mica-{role}-v1",
                    sha256=_digest(path),
                    **locations,
                )
            )
    inventory.sort(key=lambda e: e["path"])


def render_demo(output: Path):
    """Stage a fresh, separate demo. Never replace a historical bundle."""
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() or output.is_symlink():
        raise FileExistsError("Choose a new demo output directory")
    with TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp) / "demo"
        manifest = fixtures.render(folder)
        _, _, world = next(iter_order_inputs(fixtures.WORLDS))
        _author(folder / "knowledge", world)
        inventory = json.loads(manifest.read_bytes())
        _additional_orders(folder, world, inventory["files"])
        for entry in inventory["files"]:
            path = folder / entry["path"]
            if _digest(path) != entry["sha256"]:
                entry["sha256"] = _digest(path)
                entry["business_revision"] = "MICA-ENGINEERING-R1"
        manifest.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
        folder.rename(output)
    return output / "manifest.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(render_demo(args.output))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
