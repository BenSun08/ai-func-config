"""Local command entry point."""

import argparse
import json
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryFile

from busconfig.settings import Settings, SettingsError, load_settings


def redact(text: str) -> str:
    """Scrub configured credentials before JSON escaping diagnostic text."""
    secrets = {
        value
        for name, value in os.environ.items()
        if name.startswith("BUSCONFIG_")
        and value
        and any(marker in name for marker in ("KEY", "SECRET", "TOKEN", "PASSWORD", "URL"))
    }
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, "[REDACTED]")
    return text


def doctor(settings: Settings) -> int:
    """Report local readiness without connecting to a model or database.

    Use an explicit output allowlist: URLs, model names, credentials and raw
    settings/exception representations must not enter diagnostics.
    """
    writable = False
    try:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryFile(dir=settings.data_dir) as probe:
            probe.write(b"busconfig doctor\n")
            probe.flush()
        writable = True
    except OSError:
        pass  # The structured failure below avoids exposing exception contents.

    report = {
        "versions": {
            "python": platform.python_version(),
            "busconfig": version("ai-func-config"),
            **{
                name: version(name)
                for name in (
                    "pydantic",
                    "openpyxl",
                    "python-docx",
                    "pyyaml",
                    "httpx",
                )
            },
        },
        "environment": settings.env,
        "model_mode": settings.model_mode,
        "data_dir": {"path": redact(str(settings.data_dir)), "writable": writable},
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if writable else 3


def _run(args) -> int:
    from busconfig.domain.contracts import SearchBudget
    from busconfig.orders.native import load_native_order
    from busconfig.pipeline import load_release, run_pipeline, write_draft

    try:
        settings = load_settings(
            {
                key: os.environ[key]
                for key in (
                    "BUSCONFIG_PREPARATION_LIMIT",
                    "BUSCONFIG_SEARCH_MAX_NODES",
                    "BUSCONFIG_SEARCH_TIMEOUT_SECONDS",
                )
                if key in os.environ
            }
        )
        knowledge = load_release(args.knowledge, args.knowledge_id)
        order = load_native_order(args.order, knowledge)
        draft = run_pipeline(
            order,
            knowledge,
            policy=args.discovery,
            row_limit=args.row_limit,
            preparation_limit=settings.preparation_limit,
            budget=SearchBudget(
                max_nodes=settings.search_max_nodes, timeout_seconds=settings.search_timeout_seconds
            ),
        )
    except (
        OSError,
        ValueError,
        TypeError,
        RecursionError,
        SyntaxError,
        KeyError,
        IndexError,
    ) as exc:
        print(
            f"Cannot generate a draft ({type(exc).__name__}). Check the native inventory, "
            "validated snapshot, knowledge pin and run settings.",
            file=sys.stderr,
        )
        return 2
    try:
        result = write_draft(draft, args.output)
    except FileExistsError:
        print("Choose a new output directory.", file=sys.stderr)
        return 3
    except (OSError, ValueError):
        print(
            "Cannot write the verified draft. Check the output directory and storage.",
            file=sys.stderr,
        )
        return 3
    print(json.dumps(result, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="busconfig")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Check local versions, settings and writable data directory")
    backup = commands.add_parser("backup", help="Capture a stopped release under maintenance")
    backup.add_argument("--output", type=Path, required=True)
    restore = commands.add_parser("restore", help="Verify and load a separate empty installation")
    restore.add_argument("--input", type=Path, required=True)
    restore.add_argument("--target-env", type=Path, required=True)
    worker = commands.add_parser("worker", help="Process durable order stages and workbook exports")
    mode = worker.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Process at most one stage")
    mode.add_argument("--drain", action="store_true", help="Drain the currently available queue")
    database = commands.add_parser("db", help="Manage PostgreSQL schema versions")
    database.add_subparsers(dest="action", required=True).add_parser("migrate")
    knowledge = commands.add_parser("knowledge", help="Compile reviewed local knowledge")
    actions = knowledge.add_subparsers(dest="action", required=True)
    compile_parser = actions.add_parser("compile")
    compile_parser.add_argument("--input", type=Path, required=True)
    compile_parser.add_argument("--output", type=Path, required=True)
    compile_parser.add_argument("--publish", action="store_true", help="Write a validated release")
    run = commands.add_parser("run", help="Generate a validated draft from one native order")
    run.add_argument("--order", type=Path, required=True)
    run.add_argument("--knowledge", type=Path, required=True)
    run.add_argument("--knowledge-id", help="Independent trusted snapshot ID")
    run.add_argument("--model", choices=["disabled"], default="disabled")
    run.add_argument("--discovery", choices=["function", "row", "hybrid"], default="function")
    run.add_argument("--row-limit", type=int, default=20)
    run.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command in {"backup", "restore"}:
        from busconfig.operations.recovery import command

        return command(args)
    if args.command == "worker":
        from busconfig.workflow.worker import run_worker

        return run_worker(once=args.once, drain=args.drain)
    if args.command == "db":
        from busconfig.persistence.migrate import migrate_command

        return migrate_command()
    if args.command == "run":
        return _run(args)
    if args.command == "knowledge":
        from busconfig.knowledge.command import compile_command

        return compile_command(args.input, args.output, publish=args.publish)
    try:
        settings = load_settings()
    except SettingsError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return doctor(settings)


if __name__ == "__main__":
    raise SystemExit(main())
