"""Kill only a child in the offline, empty rehearsal volume at three write boundaries."""

import json
import os
import signal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from busconfig.api import knowledge
from busconfig.domain.contracts import OrderSnapshot, SourceDocument
from busconfig.operations.archive_files import copy_store, scan_store
from busconfig.orders.mica import native_document_id
from busconfig.workflow import stages
from busconfig.workflow.files import BlobStore, digest


def expect(value):
    if not value:
        raise ValueError("Unexpected storage interruption result")


def interrupt(*args, **kwargs):
    os.kill(os.getpid(), signal.SIGKILL)


def write_half(fd, *args, **kwargs):
    expect(os.write(fd, b"half") == 4)
    interrupt()


def killed(action):
    pid = os.fork()
    if pid == 0:
        try:
            action()
        finally:
            os._exit(1)
    _, status = os.waitpid(pid, 0)
    expect(os.waitstatus_to_exitcode(status) == -signal.SIGKILL)


def exercise(folder, demo):
    files = {f.name: f.read_bytes() for f in (demo / "upload-knowledge").iterdir()}
    body = (demo / "orders/E01/logic.xlsx").read_bytes()
    reader = "xlsx-values-v2"
    layout = "mica-logic-v1"
    revision = "M31-r1"
    source = SourceDocument(
        document_id=native_document_id("logic", revision, digest(body), reader, layout),
        role="logic",
        business_revision=revision,
        layout_profile=layout,
        parser_version=reader,
        original_path="logic.xlsx",
        byte_hash=digest(body),
    )
    initial = OrderSnapshot(
        order_id="INTERRUPT", snapshot_id="INIT", input_generation=0, documents=(), context={}
    )
    store = BlobStore(folder / "live")
    identity = store.put(body)

    def parse(release=None):
        return stages.inspect_documents(store, [source], release, snapshot=initial)

    def partial():
        with patch.object(os, "fdopen", write_half):
            store.put(b"half way")

    def materialize_order():
        with patch.object(stages, "inspect_order_sources", interrupt):
            parse()

    def materialize_library():
        with patch.object(knowledge, "read_guarded_archive", interrupt):
            knowledge._compile(files)

    expected = {identity: len(body)}
    checks = {}
    for name, action in (
        ("object", partial),
        ("order", materialize_order),
        ("knowledge", materialize_library),
    ):
        killed(action)
        expect(scan_store(store.root) == expected)
        checks[name] = "SIGKILL"

    expected[store.put(b"half way")] = len(b"half way")
    compiled, _ = knowledge._compile(files)
    order, (receipt,) = parse(compiled.validated_snapshot())
    expect(receipt.completeness.complete and not order.issues)
    for name in ("capture", "restored"):
        target = folder / name
        target.mkdir(mode=0o700)
        expect(copy_store(store.root, target) == expected)
        store = BlobStore(target)
    expect(store.read(identity) == body and store.read(digest(b"half way")) == b"half way")
    return dict(interrupted=checks, retried=True, restored=len(expected))


if __name__ == "__main__":
    volume = Path("/var/lib/busconfig")
    expect(os.getuid() == 10001 and not any(volume.iterdir()))
    with TemporaryDirectory(dir=volume) as tmp:
        print(json.dumps(exercise(Path(tmp), Path("/demo"))))
