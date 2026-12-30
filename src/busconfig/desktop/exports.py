"""Journal and publish a new pair by one directory rename. A retry can never replace it."""

from contextlib import ExitStack

from busconfig.desktop import delivery, review
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import RecoverExport
from busconfig.desktop.schema import transaction
from busconfig.desktop.storage import (
    digest,
    directory_id,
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
            p.name.startswith(("BusConfig-", ".pair-"))
            and any((p / name).is_file() for name in NAMES)
            for p in (folder, *folder.parents)
        )
    ):
        raise Fault("INVALID_DESTINATION")
    return folder


def staging_path(destination, info):
    return local(destination / (".pair-" + hex_digest(info["request"])[:24]))


def check_owner(folder, info):
    if (
        directory_id(folder.parent) != info["destination_id"]
        or directory_id(folder) != info["folder_id"]
    ):
        raise Fault("STAGING_MISMATCH")


def staged_files(staging, info):
    # A valid interrupted pair consists of a prefix of the two pinned files.
    check_owner(staging, info)
    names = {p.name for p in staging.iterdir()}
    if names != set(NAMES[: len(names)]):
        raise Fault("STAGING_MISMATCH")
    for name in names:
        path = local(staging / name)
        if (
            not path.is_file()
            or path.stat().st_nlink != 1
            or digest(read_file(path)) != info["files"][name]
        ):
            raise Fault("STAGING_MISMATCH")
    return names


def discard(store, staging, info):
    # Ordinary errors unwind after the command rolls back. Never remove unknown
    # entries or follow a replaced directory. A hard exit skips this callback.
    try:
        names = staged_files(staging, info)
    except (Fault, OSError):
        return
    # Authorize re-creation before removing anything. If cleanup itself is
    # interrupted the original reservation can still be verified and resumed.
    with transaction(store.db):
        if store.db.execute(
            "SELECT 1 FROM exports WHERE key=? AND manifest=?",
            (info["key"], canonical_hash(info)),
        ).fetchone():
            store.db.execute(
                "UPDATE exports SET manifest=? WHERE key=?",
                (store.save(info | {"discarding": True}), info["key"]),
            )
    for name in reversed(NAMES):
        if name in names:
            # Saving the cleanup intent may have taken time. Recheck the
            # remaining files as well as their parent before each removal.
            if staged_files(staging, info) != names:
                raise Fault("STAGING_MISMATCH")
            local(staging / name).unlink()
            names.remove(name)
    check_owner(staging, info)
    staging.rmdir()
    sync_folder(staging.parent)


def reserve(store, destination, info, cleanup):
    stage = staging_path(destination, info)
    if stage.exists():
        raise Fault("STAGING_MISMATCH")
    info["destination_id"] = directory_id(destination)
    stage.mkdir(mode=0o700)
    info["folder_id"] = directory_id(stage)
    cleanup.callback(discard, store, stage, info)
    sync_folder(destination)


def describe(pair, key, request, destination, files, template):
    return {
        "key": key,
        "request": request,
        "audit_schema": pair.audit_schema,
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


def prepare(store, files, command, cleanup):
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
        if "destination_id" in saved:
            expected["destination_id"] = directory_id(destination)
        if "folder_id" in saved:
            expected["folder_id"] = saved["folder_id"]
        if "discarding" in saved:
            expected["discarding"] = True
        if "audit_schema" not in saved:
            # Continue a previously staged pair with its original workbook columns.
            expected.pop("audit_schema")
        if canonical_hash(expected) != row["manifest"] or set(saved["files"]) != set(NAMES):
            raise Fault("EXPORT_MISMATCH")
        # Only a legacy manifest or a recorded cleanup permits a fresh
        # reservation. A missing published folder must not create a second pair.
        published = local(destination / expected["folder"]).exists()
        discarding = expected.pop("discarding", False)
        if discarding or ("folder_id" not in expected and not published):
            if published:
                raise Fault("STAGING_MISMATCH")
            with transaction(store.db):
                stage = staging_path(destination, expected)
                if discarding and stage.exists():
                    staged_files(stage, expected)
                else:
                    reserve(store, destination, expected, cleanup)
                store.db.execute(
                    "UPDATE exports SET manifest=? WHERE key=?", (store.save(expected), key)
                )
        return pair, destination, expected

    if recovering:
        raise Fault("NO_PENDING_EXPORT")
    checked[0].require_current_reading()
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
        reserve(store, destination, info, cleanup)
        store.db.execute(
            "INSERT INTO exports VALUES(?,?,?,?)", (key, pair.receipt, store.save(info), pair.title)
        )
    return pair, destination, info


def verify(folder, pair, info):
    if not local(folder).is_dir() or {p.name for p in folder.iterdir()} != set(NAMES):
        raise Fault("OUTPUT_MISMATCH")
    if "folder_id" in info:
        check_owner(folder, info)
    for name in NAMES:
        path = local(folder / name)
        data = read_file(path)
        if path.stat().st_nlink != 1 or digest(data) != info["files"][name]:
            raise Fault("OUTPUT_MISMATCH")
        delivery.reopen(data, pair, audit=name == delivery.AUDIT, legacy="audit_schema" not in info)


def complete(store, command, prepared, check):
    pair, destination, info = prepared
    final = local(destination / info["folder"])
    staging = staging_path(destination, info)
    if final.exists():
        if staging.exists():
            raise Fault("STAGING_MISMATCH")
    else:
        present = staged_files(staging, info)
        for name in NAMES:
            if name not in present:
                check_owner(staging, info)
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
    with ExitStack() as cleanup:
        result = store.apply(
            command,
            check,
            lambda prepared: complete(store, command, prepared, check),
            prepare=lambda: prepare(store, files, command, cleanup),
        )
        cleanup.pop_all()
        return result
