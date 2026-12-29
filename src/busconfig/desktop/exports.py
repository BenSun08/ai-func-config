"""Journal and publish a new pair by one directory rename. A retry can never replace it."""

from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.desktop import delivery, review
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import RecoverExport
from busconfig.desktop.schema import transaction
from busconfig.desktop.storage import (
    digest,
    hex_digest,
    local,
    publish,
    read_file,
    sync_folder,
    write_file,
)
from busconfig.domain.serialization import canonical_hash

NAMES = (delivery.AUDIT, delivery.DELIVERY)


def entries(store, query):
    stage = "prepared" if query.target == "pending" else "committed"
    return [
        store.load(row[0]) | {"manifest": row[0], "stage": stage}
        for row in store.db.execute(
            "SELECT x.manifest FROM exports x JOIN commands c ON x.key=c.key "
            "JOIN confirmations f ON f.receipt=x.receipt WHERE c.stage=? "
            "AND (? IS NULL OR f.revision=?) ORDER BY x.rowid DESC",
            (stage, query.revision, query.revision),
        )
    ]


def directory(store, files, handle):
    folder = local(files.resolve(handle, "destination"))
    if (
        not folder.is_dir()
        or folder.is_relative_to(store.folder)
        or any(
            p.name.startswith("BusConfig-") and any((p / name).is_file() for name in NAMES)
            for p in (folder, *folder.parents)
        )
    ):
        raise Fault("INVALID_DESTINATION")
    return folder


def describe(pair, key, request, destination, files, template):
    return {
        "key": key,
        "request": request,
        "audit_schema": 2,
        "destination": canonical_hash(str(destination)),
        "folder": "BusConfig-" + hex_digest(canonical_hash([key, pair.receipt]))[:24],
        "revision": pair.revision,
        "receipt": pair.receipt,
        "title": pair.title,
        "library": pair.library,
        "template": pair.template,
        "blank": template is not None,
        "files": files,
    }


def prepare(store, files, command):
    checked = review.current(store)
    destination = directory(store, files, command.destination)
    recovering = isinstance(command, RecoverExport)
    key = command.original if recovering else command.key
    row = store.db.execute(
        "SELECT c.request,c.op,c.stage,x.manifest,x.receipt,x.title "
        "FROM commands c LEFT JOIN exports x ON c.key=x.key WHERE c.key=?",
        (key,),
    ).fetchone()
    if not row or row["op"] != "export.pair" or row["stage"] != "prepared":
        raise Fault("NO_PENDING_EXPORT")
    if row["manifest"]:
        saved = store.load(row["manifest"])
        if row["receipt"] != checked[-1]:
            raise Fault("STALE_STATE")
        template = saved["template"] if saved["blank"] else None
        pair = delivery.resolve(store, checked, row["title"], template)
        expected = describe(pair, key, row["request"], destination, saved["files"], template)
        if "audit_schema" not in saved:
            # Continue a previously staged pair with its original workbook columns.
            expected.pop("audit_schema")
        if canonical_hash(expected) != row["manifest"] or set(saved["files"]) != set(NAMES):
            raise Fault("EXPORT_MISMATCH")
        return pair, destination, expected

    if recovering:
        raise Fault("NO_PENDING_EXPORT")
    with transaction(store.db):
        template = None
        if command.template:
            template = store.put(read_file(files.resolve(command.template, "template")))
        pair = delivery.resolve(store, checked, command.title, template)
        output = delivery.render(pair)
        pins = {name: store.put(data) for name, data in output.items()}
        info = describe(pair, key, row["request"], destination, pins, template)
        if local(destination / info["folder"]).exists():
            raise Fault("DESTINATION_EXISTS")
        store.db.execute(
            "INSERT INTO exports VALUES(?,?,?,?)", (key, pair.receipt, store.save(info), pair.title)
        )
    return pair, destination, info


def verify(folder, pair, info):
    if not local(folder).is_dir() or {p.name for p in folder.iterdir()} != set(NAMES):
        raise Fault("OUTPUT_MISMATCH")
    for name in NAMES:
        data = read_file(folder / name)
        if digest(data) != info["files"][name]:
            raise Fault("OUTPUT_MISMATCH")
        delivery.reopen(data, pair, audit=name == delivery.AUDIT, legacy="audit_schema" not in info)


def complete(store, command, prepared, check):
    pair, destination, info = prepared
    final = local(destination / info["folder"])
    if not final.exists():
        with TemporaryDirectory(prefix=".pair-", dir=destination) as path:
            staging = Path(path)
            for name in NAMES:
                write_file(staging / name, store.get(info["files"][name]))
                store.inject("audit_written" if name == delivery.AUDIT else "delivery_written")
            sync_folder(staging)
            store.inject("before_pair_publish")
            verify(staging, pair, info)
            if store.guard(command)["confirmed"] != pair.receipt:
                raise Fault("STALE_STATE")
            check()
            publish(staging, final)
            store.inject("after_pair_publish")
    verify(final, pair, info)
    if store.guard(command)["confirmed"] != pair.receipt:
        raise Fault("STALE_STATE")
    result = info | {"manifest": canonical_hash(info)}
    if isinstance(command, RecoverExport):
        store.commit_result(command.original, "export.pair", result)
    return result


def execute(store, files, command, check):
    return store.apply(
        command,
        check,
        lambda prepared: complete(store, command, prepared, check),
        prepare=lambda: prepare(store, files, command),
    )
