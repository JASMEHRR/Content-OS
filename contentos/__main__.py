"""Content OS command-line entry point."""

from __future__ import annotations

import argparse
import sys


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from core.config import get_settings

    settings = get_settings()
    uvicorn.run(
        "dashboard.app:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )
    return 0


def cmd_new_engine(args: argparse.Namespace) -> int:
    from core.scaffold import new_engine

    try:
        target = new_engine(args.name)
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}")
        return 1
    print(f"Engine scaffolded at {target}")
    print("It appears on the dashboard immediately; its smoke test runs in the compat matrix.")
    return 0


def cmd_cli(args: argparse.Namespace) -> int:
    """Per-engine CLI: `contentos cli <engine> run` executes one run
    synchronously (no dashboard needed)."""
    if not args.rest or args.rest[0] != "run":
        print(f"usage: contentos cli {args.engine} run")
        return 1

    from core.config import get_settings
    from core.queue import QueueWorker
    from core.runner import register_engine_runner, request_engine_run
    from core.secrets.store import install_scrubber
    from core.store import init_db

    import logging

    logging.basicConfig(level="INFO")
    install_scrubber()
    get_settings().ensure_dirs()
    init_db()
    register_engine_runner()
    try:
        job_id = request_engine_run(args.engine)
    except ValueError as exc:
        print(f"error: {exc}")
        return 1
    print(f"Running {args.engine} (job {job_id})...")
    QueueWorker().run_pending_once()
    from core.queue import get_job

    job = get_job(job_id)
    print(f"Job {job_id}: {job.status}" + (f" — {job.error}" if job.error else ""))
    return 0 if job.status == "done" else 1


def cmd_version(args: argparse.Namespace) -> int:
    from core import CORE_API_VERSION, CORE_VERSION

    print(f"Content OS {CORE_VERSION} (core API {CORE_API_VERSION})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="contentos", description="Content OS platform")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="run the dashboard server")
    p_serve.set_defaults(func=cmd_serve)

    p_new = sub.add_parser("new-engine", help="scaffold a new engine from the template")
    p_new.add_argument("name")
    p_new.set_defaults(func=cmd_new_engine)

    p_cli = sub.add_parser("cli", help="run an engine's CLI")
    p_cli.add_argument("engine")
    p_cli.add_argument("rest", nargs=argparse.REMAINDER)
    p_cli.set_defaults(func=cmd_cli)

    p_version = sub.add_parser("version", help="show version")
    p_version.set_defaults(func=cmd_version)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
