"""Admit inert Word and Excel parts after the ZIP size and source-identity gate."""

from io import BytesIO
from posixpath import dirname, join, normpath, splitext
from zipfile import BadZipFile, ZipFile

from lxml import etree
from openpyxl.xml.constants import CONTYPES_NS, PKG_REL_NS, REL_NS

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError

# Only package-relative document, presentation and evidence references.
_RELATIONSHIPS = {
    f"{PKG_REL_NS}/metadata/core-properties",
    f"{PKG_REL_NS}/metadata/thumbnail",
    "http://schemas.microsoft.com/office/2007/relationships/stylesWithEffects",
    *(
        f"{REL_NS}/{name}"
        for name in (
            "officeDocument",
            "extended-properties",
            "custom-properties",
            "styles",
            "settings",
            "webSettings",
            "fontTable",
            "theme",
            "customXml",
            "customXmlProps",
            "numbering",
            "footer",
            "header",
            "endnotes",
            "footnotes",
            "comments",
            "worksheet",
            "sharedStrings",
            "drawing",
            "image",
            "table",
            "calcChain",
        )
    ),
}
_IMAGES = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".gif": b"GIF8",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}
_IMAGE_TYPES = {"image/png", "image/jpeg", "image/gif"}
_UNSUPPORTED = {
    "altchunk",
    "connections",
    "control",
    "controls",
    "ddelink",
    "externalreferences",
    "externallink",
    "oleobject",
    "oleobjects",
    "olelink",
    "webpublishitems",
}


def _relationship(part, node, ids, files):
    target = node.get("Target", "")
    key = node.get("Id")
    # A Word document can reach ../customXml. Never walk above the package root.
    base = "" if target.startswith("/") else dirname(dirname(part))
    path = normpath(join(base, target.removeprefix("/")))
    if (
        node.tag != f"{{{PKG_REL_NS}}}Relationship"
        or node.get("Type") not in _RELATIONSHIPS
        or node.get("TargetMode") not in (None, "Internal")
        or not key
        or key in ids
        or not target
        or target.startswith("//")
        or any(c in target for c in ":\\%?#")
        or path not in files
        or (splitext(path)[1].lower() in _IMAGES)
        != (node.get("Type") in {f"{REL_NS}/image", f"{PKG_REL_NS}/metadata/thumbnail"})
    ):
        raise ValueError("Invalid internal relationship")
    ids.add(key)


def _validate_part(archive, part, files, literal_only):
    relations = part.lower().endswith(".rels")
    manifest = part == "[Content_Types].xml"
    ids = set()
    with archive.open(part) as stream:
        # Stream large worksheets. Do not decode images or materialize formulas.
        events = etree.iterparse(stream, resolve_entities=False, load_dtd=False, no_network=True)
        for _, node in events:
            parent = node.getparent()
            if parent is None:
                if node.getroottree().docinfo.doctype:
                    raise ValueError("DTD")
                if relations and node.tag != f"{{{PKG_REL_NS}}}Relationships":
                    raise ValueError("Invalid relationship table")
                if manifest and node.tag != f"{{{CONTYPES_NS}}}Types":
                    raise ValueError("Invalid manifest")
            elif relations:
                _relationship(part, node, ids, files)
            elif manifest:
                kind = node.get("ContentType", "").lower()
                if not (
                    kind.endswith("+xml") or kind == "application/xml" or kind in _IMAGE_TYPES
                ) or any(tag in kind for tag in ("macro", "activex", "vba", "externallink")):
                    raise ValueError("Unsupported content type")
            tag = etree.QName(node).localname.lower()
            if tag in _UNSUPPORTED:
                raise ValueError("Active or external content")
            if literal_only and (
                tag in {"definedname", "f", "formula", "formula1", "formula2"}
                or (tag == "c" and node.get("t") == "str")
            ):
                raise ValueError("Formula or cached result in a literal workbook")
            node.clear()
            while parent is not None and node.getprevious() is not None:
                del parent[0]


def check_passive(
    data: bytes, limits: ArchiveLimits = ArchiveLimits(), *, literal_only: bool = False
) -> None:
    """Inspect the ZIP-guarded bytes. A literal workbook also forbids auxiliary formulas."""
    try:
        with ZipFile(BytesIO(data)) as archive:
            files = {item.filename for item in archive.infolist() if not item.is_dir()}
            if not {"[Content_Types].xml", "_rels/.rels"} <= files or len(
                {name.casefold() for name in files}
            ) != len(files):
                raise ValueError("Ambiguous package")
            for part in sorted(files):
                name = part.lower()
                if any(s in name for s in ("/embeddings/", "/activex/", "/externallinks/", "vba")):
                    raise ValueError("Unsupported part")
                if name.endswith((".xml", ".rels")):
                    _validate_part(archive, part, files, literal_only)
                else:
                    signature = _IMAGES.get(splitext(name)[1])
                    with archive.open(part) as stream:
                        if not signature or stream.read(len(signature)) != signature:
                            raise ValueError("Unknown binary part")
    except (BadZipFile, ValueError, SyntaxError) as exc:
        raise ArchiveGuardError("UNSAFE_OFFICE_PACKAGE", limits) from exc
