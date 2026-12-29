"""Independently reconcile the public, disposable UI rehearsal with the stored confirmation."""

import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from openpyxl import load_workbook


def digest(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def check(project, folder, title, *, quartz=False):
    database = (project / "project.sqlite").as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(database, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        assert db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        ((run, revision, receipt),) = db.execute("SELECT run,revision,confirmed FROM project")
        assert revision and receipt
        revisions = list(
            db.execute("SELECT id,parent FROM revisions WHERE run=? ORDER BY rowid", (run,))
        )
        if quartz:
            assert revisions == [(revision, None)]
        else:
            root, working = revisions
            assert root[1] is None and working == (revision, root[0])
        assert db.execute(
            "SELECT revision FROM confirmations WHERE receipt=?", (receipt,)
        ).fetchone() == (revision,)
        selections = dict(
            db.execute("SELECT function,choice FROM selections WHERE revision=?", (revision,))
        )
        if quartz:
            assert selections == {f"F-Q-S{n}-08_2": f"C-Q-S{n}-08_2_01.1" for n in range(1, 10)}
        else:
            assert len(selections) == 9 and selections["F-CALL"] == "CALL-B.1"
        ((manifest,),) = db.execute(
            "SELECT x.manifest FROM exports x JOIN commands c ON c.key=x.key "
            "WHERE c.stage='committed' AND x.receipt=?",
            (receipt,),
        )
        pin = project / "objects" / manifest[7:]
        assert digest(pin) == manifest
        record = json.loads(pin.read_bytes())
        assert record["receipt"] == receipt and record["title"] == title
    (pair,) = folder.glob("BusConfig-*")
    assert pair.name == record["folder"]
    assert (
        {p.name for p in pair.iterdir()}
        == set(record["files"])
        == {"审核明细.xlsx", "交付配置.xlsx"}
    )
    for name, key in record["files"].items():
        path = pair / name
        assert digest(path) == key
        book = load_workbook(path, read_only=True)
        try:
            data = list(book.active.values)
            assert data[0][3] == title and len(data) == 20
            selected = [(row[1], row[3]) for row in data[2:] if row[6] == "是"]
            assert len(selected) == 9 and dict(selected) == selections
            if name == "审核明细.xlsx":
                assert list(book["运行记录"].values)[-1][11] == receipt
                if quartz:
                    assert record["audit_schema"] == 3
                    assert len(list(book["版式定位"].values)) == 95
                    assert len(list(book["章节证据"].values)) == 116
                    links = list(book["证据关联"].values)[1:]
                    assert {r[9] for r in links if r[1] == "事实" and r[8] == "整车项目"} >= {
                        "G5",
                        "G6",
                    }
        finally:
            book.close()
    case = "Quartz originals with Word evidence" if quartz else "Prism with one correction"
    print("Verified", case, "including nine choices, confirmation, D1 and both file hashes")


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], quartz=sys.argv[4:] == ["quartz"])
