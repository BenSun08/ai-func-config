"""One authoring path for native and interactive drafts. Only tested releases can bind."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.desktop.boundary import Fault
from busconfig.desktop.experience_rules import compile_rows, exercise, normalize
from busconfig.desktop.library import catalog, publish_release, rebind, validate_library
from busconfig.desktop.sheets import book, encoded, table
from busconfig.desktop.storage import hex_digest, local, read_file, write_file
from busconfig.desktop.workbooks import EXPERIENCE, EXTENDED_EXPERIENCE, read_rows, source, stable
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.rule_contracts import REVIEWED_PROFILE

PROFILE = "experience-v1"


def profile(rows):
    return REVIEWED_PROFILE if "反例" in rows[0] else PROFILE


def read_experience(path, key=None):
    doc = source(path, "experience", PROFILE, key)
    meta, header, *records = read_rows(doc, "经验", len(EXTENDED_EXPERIENCE))
    if meta == ("经验草稿", PROFILE, *([None] * 13)) and header == (*EXPERIENCE, None):
        if any(row[-1] is not None for row in records):
            raise Fault("EXPERIENCE_PROFILE")
        header = EXPERIENCE
        records = [row[:-1] for row in records]
    elif header != EXTENDED_EXPERIENCE or meta != ("经验草稿", REVIEWED_PROFILE, *([None] * 13)):
        raise Fault("EXPERIENCE_PROFILE")
    return normalize([dict(zip(header, values, strict=True)) for values in records])


def workbook(rows):
    wb = book()
    extended = profile(rows) == REVIEWED_PROFILE
    fields = EXTENDED_EXPERIENCE if extended else EXPERIENCE
    table(
        wb,
        "经验",
        fields,
        [[row[key] for key in fields] for row in rows],
        first=("经验草稿", profile(rows)),
        widths=(20, 12, 16, 36, 14, 18, 18, 18, 20, 15, 48, 20, 18, 18)
        + ((32,) if extended else ()),
    )
    return encoded(wb)


def draft(store, rows, library, details):
    rows = normalize(rows)
    key = store.put(workbook(rows))
    path = store.objects / hex_digest(key)
    if read_experience(path, key) != rows:
        raise Fault("EXPERIENCE_ROUNDTRIP")
    doc = stable(source(path, "experience", profile(rows), key), canonical_hash(rows))
    rules = compile_rows(rows, doc, details, store.state()["actor"])
    draft_key = store.save(
        {
            "version": profile(rows),
            "library": library,
            "source": key,
            "rows": rows,
            "compiled": canonical_hash(rules),
        }
    )
    store.db.execute(
        "INSERT INTO drafts VALUES(?,'experience',?,?,NULL) ON CONFLICT DO NOTHING",
        (draft_key, key, library),
    )
    store.db.execute("UPDATE project SET experience_draft=?", (draft_key,))
    return {"draft": draft_key, "rows": len(rows), "compiled": canonical_hash(rules)}


def load_rules(store, key, details, *, library=None):
    state = store.state()
    entry = store.db.execute(
        "SELECT library,source,tested FROM drafts WHERE digest=? AND kind='experience'", (key,)
    ).fetchone()
    if not entry or (library or state["library"]) != entry[0]:
        raise Fault("WRONG_LIBRARY")
    record = store.load(key)
    if (
        record["library"] != entry[0]
        or record["source"] != entry[1]
        or record["version"] not in {PROFILE, REVIEWED_PROFILE}
    ):
        raise Fault("EXPERIENCE_CHANGED")
    store.get(entry[1])
    file = store.objects / hex_digest(entry[1])
    rows = read_experience(file, entry[1])
    if rows != record["rows"] or profile(rows) != record["version"]:
        raise Fault("EXPERIENCE_CHANGED")
    doc = stable(source(file, "experience", profile(rows), entry[1]), canonical_hash(rows))
    rules = compile_rows(rows, doc, details, state["actor"])
    if record["compiled"] != canonical_hash(rules):
        raise Fault("EXPERIENCE_CHANGED")
    return rules, entry[2]


def run_tests(store, key, details, *, library=None):
    library = library or store.state()["library"]
    rules, prior = load_rules(store, key, details, library=library)
    knowledge = catalog(library, details, experience=key, rules=rules)
    receipt = exercise(rules, details) | {
        "draft": key,
        "library": library,
        "knowledge": knowledge.snapshot_id,
        "compiler": rules.source.layout_profile,
    }
    return rules, prior, receipt


def tested(store, key, details, *, library=None):
    rules, prior, receipt = run_tests(store, key, details, library=library)
    if not prior or prior != canonical_hash(receipt) or not receipt["passed"]:
        raise Fault("TEST_EXPERIENCE_FIRST")
    if store.load(prior) != receipt:
        raise Fault("RECEIPT_MISMATCH")
    return rules


def published(store, details, *, binding=None):
    pins = binding or store.state()
    key = pins["experience"]
    if not key or not store.db.execute("SELECT 1 FROM releases WHERE digest=?", (key,)).fetchone():
        raise Fault("PUBLISH_EXPERIENCE_FIRST")
    return tested(store, key, details, library=pins["library"])


def rows_for(store, target, *, manifest=None):
    if target == "releases":
        return [
            dict(r)
            for r in store.db.execute(
                "SELECT r.digest,r.published_at,r.published_by,d.kind,d.library FROM releases r "
                "JOIN drafts d ON d.digest=r.digest ORDER BY r.published_at DESC, r.digest"
            )
            if not manifest or r["digest"] in (manifest["experience"], manifest["library"])
        ]
    if manifest:
        key = manifest["experience"]
    else:
        state = store.state()
        key = state["experience"] if target == "published" else state["experience_draft"]
    if not key:
        return []
    if target in ("receipt", "cases"):
        tested = store.db.execute("SELECT tested FROM drafts WHERE digest=?", (key,)).fetchone()[0]
        if not tested:
            return []
        result = store.load(tested)
        cases = result.pop("cases")
        return cases if target == "cases" else [result | {"receipt": tested, "tests": len(cases)}]
    return store.load(key)["rows"]


def write_draft(store, key, folder, command_key, check):
    if not local(folder).is_dir() or folder.is_relative_to(store.folder):
        raise Fault("INVALID_DESTINATION")
    item = store.load(key)
    data = store.get(item["source"])
    suffix = canonical_hash([key, command_key])[7:27]
    file = local(folder / f"experience-{suffix}.xlsx")
    if not file.exists():
        with TemporaryDirectory(prefix=".check-", dir=folder) as staging:
            probe = Path(staging) / file.name
            write_file(probe, data)
            if read_experience(probe) != item["rows"]:
                raise Fault("EXPERIENCE_ROUNDTRIP")
            check()
            # An exclusive create avoids overwriting a user's existing file.
            try:
                os.link(probe, file)
            except FileExistsError as exc:
                raise Fault("DESTINATION_EXISTS") from exc
    if read_file(file) != data:
        raise Fault("DESTINATION_EXISTS")
    return {"name": file.name, "digest": item["source"]}


def require_reviewed(store, key):
    # A legacy release can still reconstitute its pinned runs and receipts.
    # Never apply its generated-only counterexample to a new order.
    if store.load(key)["version"] != REVIEWED_PROFILE:
        raise Fault("COUNTEREXAMPLE_REQUIRED")


def version_check(store, key):
    """A published identity may only acquire an earlier retirement date."""
    current = {(r["编号"], r["版本"]): r for r in store.load(key)["rows"]}
    for (old,) in store.db.execute(
        "SELECT r.digest FROM releases r JOIN drafts d ON r.digest=d.digest "
        "WHERE d.kind='experience' AND d.library=?",
        (store.state()["library"],),
    ):
        for row in store.load(old)["rows"]:
            changed = current.get((row["编号"], row["版本"]))
            if not changed or changed == row:
                continue
            end = changed["截止日期"]
            if (
                not end
                or row["截止日期"]
                and end > row["截止日期"]
                or (row | {"截止日期": end}) != changed
            ):
                raise Fault("NEW_RULE_VERSION_REQUIRED")


def edit_rows(store, command):
    if command.op == "experience.edit":
        return command.rows
    rows = store.load(command.draft)["rows"]
    matches = [row for row in rows if row["编号"] + "." + row["版本"] == command.rule]
    if len(matches) != 1:
        raise Fault("UNKNOWN_RULE")
    original = matches[0]
    if command.op == "experience.clone":
        rows.append(original | {"编号": command.new_id, "版本": command.version})
    else:
        original["截止日期"] = command.through
    return rows


def select_release(store, command):
    key = command.release
    item = store.db.execute(
        "SELECT d.kind FROM drafts d JOIN releases r ON d.digest=r.digest WHERE d.digest=?",
        (key,),
    ).fetchone()
    if not item or command.op != item[0] + ".select":
        raise Fault("UNKNOWN_RELEASE")
    state = store.state()
    if command.op == "library.select":
        validate_library(store, key)
        if state["library"] != key:
            rebind(store, key, None)
            store.db.execute("UPDATE project SET library_draft=?,experience_draft=NULL", (key,))
    else:
        tested(store, key, validate_library(store, state["library"]))
        rebind(store, state["library"], key)
        store.db.execute("UPDATE project SET experience_draft=?", (key,))
    return {"release": key, "generation": store.state()["generation"]}


def execute(store, files, command, check):
    if command.op in ("library.select", "experience.select"):
        return select_release(store, command)
    state = store.state()
    library = state["library"]
    if not library:
        raise Fault("PUBLISH_LIBRARY_FIRST")
    details = validate_library(store, library)
    if command.op == "experience.import":
        raw = store.put(read_file(files.resolve(command.handle, "experience")))
        rows = read_experience(store.objects / hex_digest(raw), raw)
        return draft(store, rows, library, details) | {"original": raw}
    if command.draft != state["experience_draft"]:
        raise Fault("STALE_DRAFT")
    if command.op in ("experience.edit", "experience.clone", "experience.retire"):
        return draft(store, edit_rows(store, command), library, details)
    key = command.draft
    if command.op == "experience.export":
        return write_draft(
            store, key, files.resolve(command.destination, "destination"), command.key, check
        )
    if command.op == "experience.test":
        if not store.db.execute("SELECT 1 FROM releases WHERE digest=?", (key,)).fetchone():
            require_reviewed(store, key)
        _, _, receipt = run_tests(store, key, details)
        result = store.save(receipt)
        store.db.execute("UPDATE drafts SET tested=? WHERE digest=?", (result, key))
        return {
            "passed": receipt["passed"],
            "receipt": result,
            "tests": len(receipt["cases"]),
            "failures": receipt["failures"][:20],
        }
    if command.op == "experience.publish":
        from busconfig.desktop.rule_trace import compare_tested

        require_reviewed(store, key)
        rules = tested(store, key, details)
        version_check(store, key)
        check()
        comparison = compare_tested(store, key, command.baseline, details, rules)
        if comparison.get("reason") == "REVIEWED":
            raise Fault("INVALID_BASELINE")
        # The journal must still fit a command-status read at the smallest
        # negotiated frame. The result already pins the published draft.
        # Keep the historical pins and warnings local to this project.
        summary = (
            "revision",
            "manifest",
            "previous",
            "as_of",
            "impact",
            "side",
            "reason",
            "rule_count",
            "in_scope_count",
            "revised_count",
            "inactive_change_count",
            "eligible",
            "draft_eligible",
            "lost_eligibility",
            "changed",
            "lost",
            "gained",
            "missing_count",
        )
        regression = {k: comparison[k] for k in summary if k in comparison}
        regression["digest"] = canonical_hash(comparison)
        publish_release(store, key)
        rebind(store, library, key)
        return {
            "experience": key,
            "generation": store.state()["generation"],
            "regression": regression,
        }
    raise Fault("UNAVAILABLE")
