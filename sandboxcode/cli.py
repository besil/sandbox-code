from __future__ import annotations

import argparse
import sys

from . import constants, helpers, init_cmd, runtime


def _add_workspace(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-w", "--workspace", default=None,
        help="Project directory (default: current directory)",
    )


def _add_init_args(parser: argparse.ArgumentParser) -> None:
    _add_workspace(parser)
    parser.add_argument(
        "--force", action="store_true",
        help="Overwrite generated files and allow a refused project root",
    )
    parser.add_argument(
        "--ssh", action="store_true",
        help="Mount ~/.ssh read-only. SECURITY: exposes SSH private keys to the agent",
    )
    parser.add_argument(
        "--github", action="store_true",
        help="Mount ~/.ssh read-only and ~/.config/gh writable. SECURITY: exposes GitHub credentials",
    )
    parser.add_argument(
        "--egress", choices=constants.EGRESS_MODES, default=None,
        help=(
            "Egress policy: direct, allowlist, denylist, or internet-only "
            "(default: direct or existing mode)"
        ),
    )
    parser.add_argument(
        "--deny", action="append", default=None, metavar="DOMAIN",
        help="Add a domain to the denylist (repeatable; denylist only)",
    )
    parser.add_argument(
        "--hardened", action="store_true",
        help="Read-only config, default resource limits, no SSH/GitHub; proxy gateway isolation when supported",
    )
    parser.add_argument(
        "--port", type=int, default=None,
        help=f"Host port to publish (default: {constants.DEFAULT_PORT})",
    )
    parser.add_argument(
        "--bind", default=None,
        help="Host bind address: 0.0.0.0, 127.0.0.1, lan, tailscale, or an IPv4 address",
    )
    parser.add_argument(
        "--password", default=None,
        help="OpenCode server password (default: sandbox-code)",
    )
    parser.add_argument(
        "--openspec", action="store_true",
        help="Run 'openspec init --tools opencode' once on the first start",
    )
    parser.add_argument(
        "--no-git", action="store_true",
        help="Alias for --mask .git (hide the repository inside the container)",
    )
    parser.add_argument(
        "--mask", action="append", default=None, metavar="PATH",
        help=(
            "Mask a workspace-relative path inside the container (repeatable; "
            f"default: {constants.DEFAULT_MASK})"
        ),
    )
    parser.add_argument(
        "--no-mask", action="append", default=None, metavar="PATH",
        help="Remove a path from the default mask set (repeatable; e.g. .git)",
    )
    parser.add_argument(
        "--no-publish", action="store_true",
        help="Do not publish the OpenCode port; use the in-container TUI only",
    )
    parser.add_argument(
        "--no-init", action="store_true",
        help="Do not create or run .sandbox-code/sandbox-init.sh",
    )
    parser.add_argument(
        "--memory", default=None,
        help="Container memory limit (for example 8g)",
    )
    parser.add_argument(
        "--cpus", default=None,
        help="Container CPU limit (for example 4)",
    )
    parser.add_argument(
        "--pids-limit", type=int, default=None,
        help="Container PID limit",
    )
    parser.add_argument(
        "--allow", action="append", default=None, metavar="DOMAIN",
        help="Add a domain to the egress allowlist (repeatable; allowlist only)",
    )
    parser.add_argument(
        "--config-ro", action="store_true",
        help="Mount the shared OpenCode config read-only",
    )
    parser.add_argument(
        "--data-dir", default=None,
        help="Per-project OpenCode data directory",
    )
    parser.add_argument(
        "--config-dir", default=None,
        help="Shared OpenCode config directory",
    )
    parser.add_argument(
        "--image", default="sandbox-code:latest",
        help="Sandbox image tag (default: sandbox-code:latest)",
    )
    parser.add_argument(
        "--opencode-version", default="latest",
        help="OpenCode version to install when building the image",
    )
    parser.add_argument(
        "--openspec-version", default="latest",
        help="OpenSpec version to install when building the image",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sandbox-code",
        description="Run OpenCode as a per-project Docker Compose sandbox server.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    init_parser = sub.add_parser("init", help="Generate .sandbox-code/docker-compose.yml")
    _add_init_args(init_parser)

    build_parser = sub.add_parser("build", help="Build images and validate the Compose stack")
    _add_workspace(build_parser)
    build_parser.add_argument("--no-cache", action="store_true", help="Rebuild without layer cache")

    run_parser = sub.add_parser(
        "run",
        help="Attach the OpenCode TUI, or run the server with 'run server'",
        description=(
            "Start the OpenCode server and wait for health. Without a subcommand, "
            "attach the OpenCode TUI inside the container; it requires an "
            "interactive terminal and the stack stops when the TUI exits. Use "
            "'run server' for server mode and 'run server -d' to start it in the "
            "background."
        ),
    )
    _add_workspace(run_parser)
    run_parser.add_argument(
        "--timeout", type=int, default=300,
        help="Seconds to wait for /api/info (default: 300)",
    )
    run_subparsers = run_parser.add_subparsers(dest="run_mode")
    server_parser = run_subparsers.add_parser(
        "server",
        help="Run the server without attaching the TUI",
        description=(
            "Start the OpenCode server, wait for health, print the connection "
            "details, and follow logs. With -d, return after startup."
        ),
    )
    server_parser.add_argument(
        "-d", "--detach", action="store_true",
        help="Start in the background and return after startup",
    )
    server_parser.add_argument(
        "--timeout", type=int, default=argparse.SUPPRESS,
        help="Seconds to wait for /api/info (default: the run timeout)",
    )

    stop_parser = sub.add_parser("stop", help="Stop the Compose stack")
    _add_workspace(stop_parser)
    stop_parser.add_argument("--down", action="store_true", help="Remove containers instead of stopping them")

    logs_parser = sub.add_parser("logs", help="Stream Compose logs")
    _add_workspace(logs_parser)
    logs_parser.add_argument("-f", "--follow", action="store_true", help="Follow log output")
    logs_parser.add_argument("--tail", type=int, default=None, help="Number of lines to show")
    logs_parser.add_argument("--service", default=None, help="Limit to one service")

    status_parser = sub.add_parser("status", help="Show server health and connection details")
    _add_workspace(status_parser)

    features_parser = sub.add_parser("features", help="Show enabled project features")
    _add_workspace(features_parser)

    clean_parser = sub.add_parser("clean", help="Remove the stack and generated files")
    _add_workspace(clean_parser)
    clean_parser.add_argument(
        "--purge-data", action="store_true",
        help="Also delete the per-project OpenCode data directory",
    )

    reset_parser = sub.add_parser("reset", help="Delete all global sandbox-code state")
    reset_parser.add_argument("--yes", action="store_true", help="Skip the confirmation prompt")

    version_parser = sub.add_parser("version", help="Print image OpenCode and OpenSpec versions")
    version_parser.add_argument(
        "--image", default="sandbox-code:latest",
        help="Sandbox image tag (default: sandbox-code:latest)",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    if not args_in or (args_in[0].startswith("-") and args_in[0] not in ("-h", "--help")):
        args_in = ["run", *args_in]

    parser = build_parser()
    args = parser.parse_args(args_in)

    handlers = {
        "init": init_cmd.run,
        "build": runtime.cmd_build,
        "run": runtime.cmd_run,
        "stop": runtime.cmd_stop,
        "logs": runtime.cmd_logs,
        "status": runtime.cmd_status,
        "features": runtime.cmd_features,
        "clean": runtime.cmd_clean,
        "reset": runtime.cmd_reset,
        "version": runtime.cmd_version,
    }
    handler = handlers.get(args.command)
    if handler is None:
        parser.error(f"unknown command: {args.command}")

    try:
        return int(handler(args) or 0)
    except helpers.SandboxError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
