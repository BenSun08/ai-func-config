"""Local draft and release artifact writer."""

import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.serialization import canonical_json
from busconfig.knowledge.snapshots import (
    MANIFEST_FILE,
    KnowledgeInputs,
    compile_knowledge,
    read_input,
    snapshot_bytes,
)


def compile_command(input_dir: Path, output: Path, *, publish: bool) -> int:
    try:
        inputs = KnowledgeInputs.model_validate_json(read_input(input_dir / MANIFEST_FILE))
        compilation = compile_knowledge(inputs, directory=input_dir)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Invalid knowledge input: {exc}", file=sys.stderr)
        return 2

    release = None
    if publish:
        try:
            release = compilation.validated_snapshot()
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Choose a new output directory: {output}")
        with TemporaryDirectory(dir=output.parent) as staging:
            bundle = Path(staging) / "bundle"
            bundle.mkdir()
            data = snapshot_bytes(compilation.draft_snapshot)
            (bundle / "draft.json").write_bytes(data)
            (bundle / "issues.json").write_bytes(canonical_json(compilation.issues) + b"\n")
            if release is not None:
                (bundle / "snapshot.json").write_bytes(data)
                (bundle / "snapshot.id").write_text(release.snapshot_id + "\n", encoding="ascii")
                digest = hashlib.sha256(data).hexdigest()
                (bundle / "snapshot.sha256").write_text(
                    f"{digest}  snapshot.json\n", encoding="utf-8"
                )
            bundle.rename(output)
    except (OSError, ValueError) as exc:
        print(f"Cannot write knowledge output: {exc}", file=sys.stderr)
        return 3
    print(compilation.draft_snapshot.snapshot_id)
    return 2 if publish and release is None else 0
