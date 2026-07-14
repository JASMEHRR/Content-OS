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


def cmd_cli(args: argparse.Namespace) -> int:
    """Per-engine CLI passthrough (engines register CLIs from Phase 4)."""
    print(f"No CLI registered for engine {args.engine!r} yet — engine CLIs arrive with the engines.")
    return 1


def cmd_version(args: argparse.Namespace) -> int:
    from core import CORE_API_VERSION, CORE_VERSION

    print(f"Content OS {CORE_VERSION} (core API {CORE_API_VERSION})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="contentos", description="Content OS platform")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="run the dashboard server")
    p_serve.set_defaults(func=cmd_serve)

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
