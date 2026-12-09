from __future__ import annotations

import os
import pathlib
import shlex
import shutil
import subprocess
import sys

from . import constants, helpers


def _require_initialized(workspace: pathlib.Path) -> None:
    if not helpers.is_initialized(workspace):
        raise helpers.SandboxError(
            f"No {constants.SANDBOX_DIR}/{constants.COMPOSE_FILE} in {workspace}. "
            "Run 'sandbox-code init' first."
        )


def _require_current_state_paths(workspace: pathlib.Path) -> None:
    stale = helpers.legacy_state_paths(workspace)
    if stale:
        raise helpers.SandboxError(
            f"{', '.join(stale)} point under {constants.LEGACY_SANDBOX_HOME}. "
            "Run 'sandbox-code init --force' to relocate this project to "
            f"{constants.SANDBOX_HOME}."
        )


def _run(workspace: pathlib.Path, *args: str, capture: bool = False):
    try:
        return helpers.run_compose(workspace, *args, capture=capture)
    except FileNotFoundError as exc:
        raise helpers.SandboxError("docker is not installed or not on PATH.") from exc


def _env(workspace: pathlib.Path) -> dict[str, str]:
    return helpers.read_env(helpers.env_path(workspace))


def _egress_mode(env: dict[str, str]) -> str:
    mode = env.get("SANDBOX_EGRESS_MODE", "")
    if mode in ("direct", "allowlist", "denylist"):
        return mode
    return "allowlist" if env.get("SANDBOX_ISOLATED") == "1" else "direct"


def _is_proxy(env: dict[str, str]) -> bool:
    return _egress_mode(env) in ("allowlist", "denylist")


def _stop_args(workspace: pathlib.Path) -> list[str]:
    """Stop only the sandbox container when the project is integrated."""
    if helpers.compose_mode(workspace) == "fragment":
        return ["stop", "opencode"]
    return ["stop"]


def _egress_list(workspace: pathlib.Path, env: dict[str, str]) -> list[str]:
    return helpers.read_egress_list(workspace, _egress_mode(env))


def _port(env: dict[str, str]) -> int:
    return int(env.get("SANDBOX_PORT", constants.DEFAULT_PORT))


def _bind(env: dict[str, str]) -> str:
    return env.get("SANDBOX_BIND", constants.DEFAULT_BIND)


def _warn_default_password(password: str) -> None:
    if password == constants.DEFAULT_PASSWORD:
        print(
            "[WARNING] Using the default password 'sandbox-code'; anyone who can "
            "reach the port can control this sandbox. Change it with "
            "'sandbox-code init --force --password <secret>'.",
            file=sys.stderr,
        )


def print_connection(
    workspace: pathlib.Path, env: dict[str, str], *, follow: bool = False,
) -> None:
    bind = _bind(env)
    port = _port(env)
    password = env.get("OPENCODE_PASSWORD", "")
    _warn_default_password(password)
    urls = helpers.connection_urls(bind, port)
    primary = helpers.primary_url(bind, port)

    print()
    print(f"Server:    {primary}")
    for url in urls:
        if url != primary:
            print(f"           {url}")
    print(f"Password:  {password}")
    print(f"Client:    OPENCODE_PASSWORD={shlex.quote(password)} opencode --server {primary}")
    print(f"Web UI:    {primary}")
    if _is_proxy(env):
        mode = _egress_mode(env)
        domains = _egress_list(workspace, env)
        print(
            f"Egress:    {mode}, {helpers.egress_list_path(workspace, mode)} "
            f"({len(domains)} domains)"
        )
    if follow:
        print("Logs:      streaming (Ctrl-C stops the server)")
    else:
        print("Logs:      sandbox-code logs -f")
    print("Stop:      sandbox-code stop")


def _stdin_is_tty() -> bool:
    return sys.stdin.isatty()


def _stdout_is_tty() -> bool:
    return sys.stdout.isatty()


def _run_cli_tui(workspace: pathlib.Path, env: dict[str, str]) -> int:
    """Attach the in-container OpenCode TUI to the running server."""
    _warn_default_password(env.get("OPENCODE_PASSWORD", ""))
    print(
        "[INFO] Starting the OpenCode TUI inside the sandbox "
        "(no host OpenCode install required)..."
    )

    term = os.environ.get("TERM") or "xterm-256color"
    command = ["exec", "-it", "-w", "/workspace", "-e", f"TERM={term}"]
    colorterm = os.environ.get("COLORTERM")
    if colorterm:
        command.extend(["-e", f"COLORTERM={colorterm}"])
    command.extend([
        "opencode", "opencode", "--server", "http://127.0.0.1:4096",
    ])

    code = 0
    try:
        result = _run(workspace, *command)
        code = result.returncode
        if code in (130, -2):
            code = 0
    except KeyboardInterrupt:
        print()
        code = 0
    finally:
        stop_ok = False
        try:
            stop_ok = _run(workspace, *_stop_args(workspace)).returncode == 0
        except (KeyboardInterrupt, helpers.SandboxError):
            pass
        if stop_ok:
            print(
                "[INFO] Stopped the sandbox. "
                "Start it again with 'sandbox-code run'."
            )
        else:
            print(
                "[WARNING] The sandbox may still be running; "
                "check 'sandbox-code status'.",
                file=sys.stderr,
            )
    return code


def _show_logs(workspace: pathlib.Path) -> None:
    try:
        _run(workspace, "logs", "--tail=80")
    except helpers.SandboxError:
        pass


def cmd_build(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    _require_current_state_paths(workspace)
    helpers.refresh_global_env()
    env = _env(workspace)
    fragment = helpers.compose_mode(workspace) == "fragment"

    config = _run(workspace, "config", "-q", capture=True)
    if config.returncode != 0:
        sys.stderr.write(config.stderr or "")
        raise helpers.SandboxError("docker compose config validation failed.")

    build_args = ["build"]
    if getattr(args, "no_cache", False):
        build_args.append("--no-cache")
    if fragment:
        build_args.append("opencode")
    result = _run(workspace, *build_args)
    if result.returncode != 0:
        raise helpers.SandboxError("docker compose build failed.")

    if not fragment and _is_proxy(env):
        result = _run(workspace, "pull", "egress-proxy", "port-forward")
        if result.returncode != 0:
            raise helpers.SandboxError("Pulling the egress proxy images failed.")

    helpers.ensure_config_seeded(pathlib.Path(env.get("SANDBOX_CONFIG_DIR", constants.CONFIG_DIR)))
    pathlib.Path(env.get("SANDBOX_DATA_DIR", helpers.data_dir(workspace))).mkdir(
        parents=True, exist_ok=True,
    )
    print("[INFO] Build and configuration validation complete.")
    return 0


def cmd_run(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    _require_current_state_paths(workspace)

    helpers.warn_pending_conversion(workspace)
    helpers.refresh_global_env()
    if helpers.compose_includes_global_env(workspace):
        helpers.migrate_project_api_keys(workspace)
    else:
        print(
            "[WARNING] This Compose file does not include the global env file; "
            "project API keys are left in .env. Run 'sandbox-code init --force' "
            "to enable global API keys.",
            file=sys.stderr,
        )
    env = _env(workspace)
    if not env.get("OPENCODE_PASSWORD"):
        raise helpers.SandboxError("OPENCODE_PASSWORD is missing from .env; re-run init --force.")
    if _is_proxy(env) and not helpers.read_egress_list(workspace, _egress_mode(env)):
        mode = _egress_mode(env)
        if mode == "allowlist":
            print(
                "[WARNING] The egress allowlist is empty. Add a model domain with "
                "'sandbox-code init --allow <domain>'; the agent cannot reach a model yet.",
                file=sys.stderr,
            )
        else:
            print(
                "[WARNING] The egress denylist is empty; all outbound traffic is allowed.",
                file=sys.stderr,
            )

    detach = getattr(args, "detach", False)
    server_mode = getattr(args, "run_mode", None) == "server"
    if detach and not server_mode:
        raise helpers.SandboxError(
            "'-d/--detach' is only valid with 'run server'."
        )
    if not server_mode and (not _stdin_is_tty() or not _stdout_is_tty()):
        raise helpers.SandboxError(
            "run attaches the OpenCode TUI and requires an interactive terminal "
            "on stdin and stdout. Use 'run server' for server mode or "
            "'run server -d' to start it in the background."
        )

    try:
        result = _run(workspace, "up", "-d", "--wait", "--remove-orphans")
        if result.returncode != 0:
            _show_logs(workspace)
            raise helpers.SandboxError(
                "docker compose up did not become healthy. Check the logs above. "
                "In proxy egress modes, confirm the required domains are permitted."
            )

        ok, detail = helpers.wait_for_health(
            helpers.health_host(_bind(env)),
            _port(env),
            env["OPENCODE_PASSWORD"],
            timeout=getattr(args, "timeout", 300),
        )
        if not ok:
            _show_logs(workspace)
            raise helpers.SandboxError(
                f"The server did not answer /api/info from the host: {detail}. "
                "Check 'sandbox-code logs' and the egress policy."
            )

        if not server_mode:
            return _run_cli_tui(workspace, env)

        print_connection(workspace, env, follow=not detach)

        if detach:
            return 0

        return _run(workspace, "logs", "-f").returncode
    except KeyboardInterrupt:
        print()
        print("[INFO] Stopping the stack...")
        try:
            _run(workspace, *_stop_args(workspace))
        except KeyboardInterrupt:
            pass
        print("[INFO] Stopped the stack. Start it again with 'sandbox-code run server'.")
        return 0


def cmd_stop(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    fragment = helpers.compose_mode(workspace) == "fragment"
    sandbox_services = ["opencode"]

    if getattr(args, "down", False):
        if fragment:
            result = _run(workspace, "rm", "-s", "-f", *sandbox_services)
            message = "Removed the sandbox containers; host services are untouched."
        else:
            result = _run(workspace, "down", "--remove-orphans")
            message = "Removed the Compose stack."
    else:
        if fragment:
            result = _run(workspace, "stop", *sandbox_services)
            message = "Stopped the sandbox containers; host services keep running."
        else:
            result = _run(workspace, "stop")
            message = "Stopped the Compose stack; containers and data are preserved."
    if result.returncode != 0:
        raise helpers.SandboxError("docker compose stop/down failed.")
    print(f"[INFO] {message}")
    return 0


def cmd_logs(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    command = ["logs"]
    if getattr(args, "follow", False):
        command.append("-f")
    if getattr(args, "tail", None) is not None:
        command.extend(["--tail", str(args.tail)])
    if getattr(args, "service", None):
        command.append(args.service)
    elif helpers.compose_mode(workspace) == "fragment":
        command.append("opencode")
    try:
        result = _run(workspace, *command)
    except KeyboardInterrupt:
        return 0
    return result.returncode


def cmd_status(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    _require_current_state_paths(workspace)
    env = _env(workspace)

    helpers.warn_pending_conversion(workspace)
    result = _run(workspace, "ps", capture=True)
    if result.stdout:
        print(result.stdout.rstrip())

    bind = _bind(env)
    port = _port(env)
    password = env.get("OPENCODE_PASSWORD", "")
    _warn_default_password(password)
    ok, detail = helpers.health_check(helpers.health_host(bind), port, password)

    print()
    print(f"Workspace: {workspace}")
    print(f"Health:    {'healthy' if ok else 'unhealthy'}")
    if not ok:
        print(f"Detail:    {detail}")
    urls = helpers.connection_urls(bind, port)
    print(f"Server:    {helpers.primary_url(bind, port)}")
    for url in urls[1:]:
        print(f"           {url}")
    print(f"Password:  {password}")
    print(f"Data:      {env.get('SANDBOX_DATA_DIR', helpers.data_dir(workspace))}")
    if _is_proxy(env):
        mode = _egress_mode(env)
        domains = _egress_list(workspace, env)
        print(
            f"Egress:    {mode}, {helpers.egress_list_path(workspace, mode)} "
            f"({len(domains)} domains)"
        )
    return 0 if ok else 1


def cmd_features(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    features = helpers.detect_features(workspace)

    def line(label: str, value: object) -> None:
        print(f"{label:<12} {value}")

    line("Project:", features["project"])
    line("Container:", features["container"])
    line("Mode:", features["mode"])
    line("Image:", features["image"])
    line("Bind:", f"{features['bind']}:{features['port']}")
    print()
    line("SSH:", "enabled" if features["ssh"] else "disabled")
    line("GitHub:", "enabled" if features["github"] else "disabled")
    line("No-git:", "enabled" if features["no_git"] else "disabled")
    line("Hardened:", "enabled" if features["hardened"] else "disabled")
    line("Egress:", features["egress_mode"])
    if features["init_script"]:
        line("Init:", f"enabled  ({features['init_script_path']})")
    else:
        line("Init:", "disabled")
    line("OpenSpec:", "enabled" if features["openspec"] else "disabled")
    if features["egress_mode"] in ("allowlist", "denylist"):
        line(
            "Egress list:",
            f"{features['egress_list_count']} domains ({features['egress_list_path']})",
        )
    else:
        line("Egress list:", "none (direct)")
    print()
    line("Data:", features["data_dir"])
    line("Config:", features["config_dir"])
    return 0


def cmd_clean(args) -> int:
    workspace = helpers.project_root(args.workspace)
    _require_initialized(workspace)
    env = _env(workspace)
    fragment = helpers.compose_mode(workspace) == "fragment"
    sandbox_services = ["opencode"]

    try:
        if fragment:
            _run(workspace, "rm", "-s", "-f", *sandbox_services)
        else:
            _run(workspace, "down", "--remove-orphans")
    except helpers.SandboxError:
        pass

    for path in (
        helpers.compose_path(workspace),
        helpers.env_path(workspace),
        helpers.entrypoint_path(workspace),
        helpers.allowlist_path(workspace),
        helpers.denylist_path(workspace),
        helpers.squid_conf_path(workspace),
    ):
        if path.exists():
            path.unlink()
            print(f"[INFO] Removed {path}")

    # sandbox-init.sh is intentionally left in place as user-authored input.
    if getattr(args, "purge_data", False):
        data = pathlib.Path(env.get("SANDBOX_DATA_DIR", helpers.data_dir(workspace)))
        shutil.rmtree(data, ignore_errors=True)
        mirror = constants.GITMIRROR_DIR / helpers.workspace_hash(workspace)
        shutil.rmtree(mirror, ignore_errors=True)
        print(f"[INFO] Removed per-project data: {data}")

    helpers.clean_gitignore(workspace)
    print("[INFO] Cleaned generated sandbox files. sandbox-init.sh was preserved.")
    return 0


def cmd_reset(args) -> int:
    target = constants.SANDBOX_HOME
    if not getattr(args, "yes", False):
        message = f"This will delete {target} (config, data, git mirrors, egress state)."
        if not sys.stdin.isatty():
            raise helpers.SandboxError(f"{message} Re-run with --yes in non-interactive mode.")
        print(message)
        answer = input("Continue? [y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            print("[INFO] Aborted.")
            return 0
    shutil.rmtree(target, ignore_errors=True)
    print(f"[INFO] Removed {target}")
    return 0


def cmd_version(args) -> int:
    image = getattr(args, "image", None) or "sandbox-code:latest"
    command = [
        "docker", "run", "--rm", "--entrypoint", "bash", image,
        "-lc", "opencode --version; openspec --version",
    ]
    try:
        result = subprocess.run(command, text=True)
    except FileNotFoundError as exc:
        raise helpers.SandboxError("docker is not installed or not on PATH.") from exc
    return result.returncode
