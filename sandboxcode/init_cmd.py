from __future__ import annotations

import os
import pathlib
import shutil
import sys

from . import compose, constants, helpers


def _warn(message: str) -> None:
    print(f"[WARNING] {message}", file=sys.stderr)


def _info(message: str) -> None:
    print(f"[INFO] {message}")


def _as_path(value: str | None, default: pathlib.Path) -> pathlib.Path:
    if value is None:
        return default.resolve()
    return pathlib.Path(value).expanduser().resolve()


def _normalise_domains(domains: list[str] | None) -> list[str]:
    result: list[str] = []
    for domain in domains or []:
        item = helpers.normalise_domain(domain)
        if item not in result:
            result.append(item)
    return result


def _allowlist_update(args, workspace: pathlib.Path) -> int | None:
    """Handle `init --allow` on an existing isolated project."""
    if not args.allow:
        return None
    if args.force or not helpers.compose_path(workspace).is_file():
        return None

    env_values = helpers.read_env(helpers.env_path(workspace))
    if env_values.get("SANDBOX_ISOLATED") != "1":
        raise helpers.SandboxError(
            "--allow requires an existing isolated project. Re-run init with --isolated --force."
        )

    domains = helpers.update_allowlist(workspace, args.allow)
    _info(f"Updated allowlist: {helpers.allowlist_path(workspace)}")
    if domains:
        _info(f"Allowed domains ({len(domains)}): {', '.join(domains)}")
    else:
        _warn("The allowlist is empty; the agent cannot reach a model.")
    _info("Restart egress-proxy to apply: docker compose -f .sandbox-code/docker-compose.yml restart egress-proxy")
    return 0


def _resolve_settings(args, workspace: pathlib.Path, existing_compose: bool,
                      existing_env: dict[str, str]) -> dict:
    isolated = bool(args.isolated)
    if isolated and (args.ssh or args.github):
        raise helpers.SandboxError("--isolated cannot be combined with --ssh or --github.")
    if args.allow and not isolated:
        raise helpers.SandboxError("--allow is only valid with --isolated.")

    port = args.port
    if port is None:
        port = int(existing_env.get("SANDBOX_PORT", 0) or 0) or constants.DEFAULT_PORT
    if port <= 0 or port > 65535:
        raise helpers.SandboxError(f"Invalid port: {port}")

    existing_port = int(existing_env.get("SANDBOX_PORT", 0) or 0)
    if not existing_compose or (args.port is not None and args.port != existing_port):
        helpers.assert_port_free(port)

    raw_bind = args.bind or existing_env.get("SANDBOX_BIND") or constants.DEFAULT_BIND
    bind = helpers.parse_bind(raw_bind)

    password = args.password or existing_env.get("OPENCODE_PASSWORD") or constants.DEFAULT_PASSWORD

    config_dir = _as_path(args.config_dir, constants.CONFIG_DIR)
    data_dir = _as_path(args.data_dir, helpers.data_dir(workspace))

    ssh_dir: pathlib.Path | None = None
    gh_dir: pathlib.Path | None = None
    if args.ssh or args.github:
        if constants.SSH_DIR.is_dir():
            ssh_dir = constants.SSH_DIR
        else:
            _warn(f"{constants.SSH_DIR} does not exist; skipping the SSH mount.")
    if args.github:
        if constants.GH_DIR.is_dir():
            gh_dir = constants.GH_DIR
        else:
            _warn(f"{constants.GH_DIR} does not exist; skipping the GitHub mount.")

    gitdir: pathlib.Path | None = None
    if args.no_git:
        gitdir = helpers.ensure_gitmirror(workspace)
        if gitdir is None:
            _warn("git is not installed; using a temporary /workspace/.git instead.")

    gateway_mode = False
    if isolated:
        gateway_mode = helpers.gateway_mode_supported()
        if not gateway_mode:
            _warn(
                "Docker 29+ is not available; generating an internal network without "
                "gateway_mode_ipv4=isolated. Host services on the bridge gateway may be reachable."
            )

    if isolated:
        memory = args.memory or "8g"
        cpus = args.cpus or "4"
        pids_limit = args.pids_limit or 2048
    else:
        memory = args.memory
        cpus = args.cpus
        pids_limit = args.pids_limit

    return {
        "isolated": isolated,
        "port": port,
        "bind": bind,
        "password": password,
        "config_dir": config_dir,
        "data_dir": data_dir,
        "config_ro": bool(args.config_ro or isolated),
        "ssh_dir": ssh_dir,
        "gh_dir": gh_dir,
        "gitdir": gitdir,
        "no_git": bool(args.no_git),
        "gateway_mode": gateway_mode,
        "memory": memory,
        "cpus": cpus,
        "pids_limit": pids_limit,
        "image": args.image,
        "opencode_version": args.opencode_version,
        "openspec_version": args.openspec_version,
        "openspec": bool(args.openspec),
        "no_init": bool(args.no_init),
        "init_template": bool(args.init_template),
        "allow": _normalise_domains(args.allow),
    }


def _build_env(settings: dict, existing_env: dict[str, str]) -> dict[str, str]:
    values = dict(existing_env)
    values["OPENCODE_PASSWORD"] = settings["password"]
    values["SANDBOX_BIND"] = settings["bind"]
    values["SANDBOX_PORT"] = str(settings["port"])
    values["SANDBOX_ISOLATED"] = "1" if settings["isolated"] else "0"
    values["SANDBOX_NO_INIT"] = "1" if settings["no_init"] else "0"
    values["SANDBOX_OPENSPEC"] = "1" if settings["openspec"] else "0"
    values["SANDBOX_DATA_DIR"] = str(settings["data_dir"])
    values["SANDBOX_CONFIG_DIR"] = str(settings["config_dir"])
    values["SANDBOX_SSH"] = "1" if settings["ssh_dir"] is not None else "0"
    values["SANDBOX_GITHUB"] = "1" if settings["gh_dir"] is not None else "0"
    values["SANDBOX_NO_GIT"] = "1" if settings["no_git"] else "0"
    values["SANDBOX_IMAGE"] = settings["image"]

    for key in constants.API_KEY_VARS:
        values.pop(key, None)
    return values


def run(args) -> int:
    workspace = helpers.project_root(args.workspace, force=args.force)
    existing_compose = helpers.compose_path(workspace).is_file()
    existing_env = helpers.read_env(helpers.env_path(workspace))

    allow_update = _allowlist_update(args, workspace)
    if allow_update is not None:
        return allow_update

    if existing_compose and not args.force:
        raise helpers.SandboxError(
            f"{helpers.compose_path(workspace)} already exists. Use --force to regenerate it."
        )

    settings = _resolve_settings(args, workspace, existing_compose, existing_env)

    sb = helpers.sb_dir(workspace)
    sb.mkdir(parents=True, exist_ok=True)

    domains: list[str] = []
    if settings["isolated"]:
        domains = helpers.read_allowlist(workspace)
        for domain in settings["allow"]:
            if domain not in domains:
                domains.append(domain)
        helpers.write_allowlist(workspace, domains)

    compose_config = compose.ComposeConfig(
        workspace=workspace,
        project_name=helpers.compose_project_name(workspace),
        container_name=helpers.container_name(workspace),
        image=settings["image"],
        config_dir=settings["config_dir"],
        data_dir=settings["data_dir"],
        opencode_version=settings["opencode_version"],
        openspec_version=settings["openspec_version"],
        config_ro=settings["config_ro"],
        ssh_dir=settings["ssh_dir"],
        gh_dir=settings["gh_dir"],
        gitdir=settings["gitdir"],
        no_git=settings["no_git"],
        isolated=settings["isolated"],
        bind=settings["bind"],
        port=settings["port"],
        memory=settings["memory"],
        cpus=settings["cpus"],
        pids_limit=settings["pids_limit"],
        squid_conf=helpers.squid_conf_path(workspace) if settings["isolated"] else None,
        gateway_mode=settings["gateway_mode"],
    )

    helpers.compose_path(workspace).write_text(compose.render_compose(compose_config))
    helpers.entrypoint_path(workspace).write_text(
        compose.render_entrypoint(
            workspace,
            settings["isolated"],
            helpers.init_marker_key(workspace),
            helpers.openspec_marker_key(workspace),
        )
    )
    helpers.entrypoint_path(workspace).chmod(0o755)

    helpers.refresh_global_env()
    helpers.migrate_project_api_keys(workspace)

    helpers.write_env(
        helpers.env_path(workspace),
        _build_env(settings, existing_env),
    )

    helpers.ensure_config_seeded(settings["config_dir"])
    settings["data_dir"].mkdir(parents=True, exist_ok=True)
    helpers.ensure_gitignore(workspace)

    if not settings["no_init"]:
        template = constants.TEMPLATES_DIR / constants.INIT_SCRIPT
        destination = helpers.init_script_path(workspace)
        if destination.exists():
            _info(f"Keeping existing {constants.SANDBOX_DIR}/{constants.INIT_SCRIPT}")
        elif template.is_file():
            shutil.copy2(template, destination)
            destination.chmod(0o755)
            _info(f"Created {constants.SANDBOX_DIR}/{constants.INIT_SCRIPT} from template")
        else:
            _warn(f"Template not found: {template}")

    _info(f"Initialized {workspace}")
    _info(f"Compose:    {helpers.compose_path(workspace)}")
    _info(f"Environment:{helpers.env_path(workspace)}")
    _info(f"Global env: {helpers.global_env_path()}")
    _info(f"Entrypoint: {helpers.entrypoint_path(workspace)}")
    _info(f"Server:     {helpers.primary_url(settings['bind'], settings['port'])}")
    _info(f"Password:   {settings['password']}")
    if settings["password"] == constants.DEFAULT_PASSWORD:
        _warn("Using the default password 'sandbox-code'. Change it with "
              "--password <secret> on the next init --force.")
    if settings["bind"] == "0.0.0.0":
        _warn("The server is published on all interfaces over plain HTTP. Use --bind 127.0.0.1 "
              "or a Tailscale address if the network is not trusted.")
    if settings["isolated"]:
        if domains:
            _info(f"Allowlist:  {helpers.allowlist_path(workspace)} ({len(domains)} domains)")
        else:
            _warn("The egress allowlist is empty. The agent cannot reach a model until you run "
                  f"'sandbox-code init --allow <domain>' or edit {helpers.allowlist_path(workspace)}.")
    _info("Next: sandbox-code build   (optional)")
    _info("      sandbox-code run")
    return 0
