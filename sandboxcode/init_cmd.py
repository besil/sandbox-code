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


def _egress_update(args, workspace: pathlib.Path) -> int | None:
    """Handle `init --allow`/`--deny` on an existing project."""
    if not (args.allow or args.deny):
        return None
    if args.force or not helpers.compose_path(workspace).is_file():
        return None
    if args.allow and args.deny:
        raise helpers.SandboxError("--allow and --deny are mutually exclusive.")

    env_values = helpers.read_env(helpers.env_path(workspace))
    mode = env_values.get("SANDBOX_EGRESS_MODE")
    if mode not in ("direct", "allowlist", "denylist"):
        mode = "allowlist" if env_values.get("SANDBOX_ISOLATED") == "1" else "direct"

    if args.allow:
        if mode != "allowlist":
            raise helpers.SandboxError(
                "--allow requires an allowlist project. Re-run init with "
                "--egress allowlist --force."
            )
        domains = helpers.update_egress_list(workspace, "allowlist", args.allow)
        path = helpers.egress_list_path(workspace, "allowlist")
    else:
        if mode != "denylist":
            raise helpers.SandboxError(
                "--deny requires a denylist project. Re-run init with "
                "--egress denylist --force."
            )
        domains = helpers.update_egress_list(workspace, "denylist", args.deny)
        path = helpers.egress_list_path(workspace, "denylist")

    _info(f"Updated {mode}: {path}")
    if domains:
        _info(f"Domains ({len(domains)}): {', '.join(domains)}")
    elif mode == "allowlist":
        _warn("The allowlist is empty; all egress is blocked.")
    else:
        _warn("The denylist is empty; all egress is allowed.")
    _info("Restart egress-proxy to apply: docker compose -f .sandbox-code/docker-compose.yml restart egress-proxy")
    return 0


def _resolve_mode(args, workspace: pathlib.Path) -> str:
    """Choose standalone or fragment mode from flags and the project root."""
    fragment = bool(getattr(args, "fragment", False))
    standalone = bool(getattr(args, "standalone", False))
    if fragment and standalone:
        raise helpers.SandboxError("--fragment and --standalone are mutually exclusive.")

    if standalone:
        return "standalone"
    if fragment:
        return "fragment"
    return "fragment" if helpers.host_compose_path(workspace) is not None else "standalone"


def _resolve_settings(args, workspace: pathlib.Path, existing_compose: bool,
                      existing_env: dict[str, str], mode: str) -> dict:
    if args.allow and args.deny:
        raise helpers.SandboxError("--allow and --deny are mutually exclusive.")
    if args.hardened and (args.ssh or args.github):
        raise helpers.SandboxError("--hardened cannot be combined with --ssh or --github.")

    fragment = mode == "fragment"


    egress_mode = args.egress
    if egress_mode is None:
        egress_mode = existing_env.get("SANDBOX_EGRESS_MODE") or (
            "allowlist" if existing_env.get("SANDBOX_ISOLATED") == "1" else "direct"
        )
    if egress_mode not in ("direct", "allowlist", "denylist"):
        raise helpers.SandboxError(f"Invalid egress mode: {egress_mode}")

    if args.allow and egress_mode != "allowlist":
        raise helpers.SandboxError("--allow is only valid with --egress allowlist.")
    if args.deny and egress_mode != "denylist":
        raise helpers.SandboxError("--deny is only valid with --egress denylist.")
    if egress_mode == "direct" and (args.allow or args.deny):
        raise helpers.SandboxError("--egress direct cannot be combined with --allow or --deny.")

    proxy = egress_mode in ("allowlist", "denylist")
    if fragment and proxy:
        raise helpers.SandboxError(
            "Fragment mode cannot be combined with proxy egress "
            "(--egress allowlist or --egress denylist); use --egress direct "
            "or --standalone."
        )

    hardened = bool(args.hardened)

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
    if proxy:
        gateway_mode = helpers.gateway_mode_supported()
        if not gateway_mode:
            _warn(
                "Docker 29+ is not available; generating an internal network without "
                "gateway_mode_ipv4=isolated. Host services on the bridge gateway may be reachable."
            )

    if hardened:
        memory = args.memory or "8g"
        cpus = args.cpus or "4"
        pids_limit = args.pids_limit or 2048
    else:
        memory = args.memory
        cpus = args.cpus
        pids_limit = args.pids_limit

    return {
        "mode": mode,
        "fragment": fragment,
        "egress_mode": egress_mode,
        "proxy": proxy,
        "hardened": hardened,
        "port": port,
        "bind": bind,
        "password": password,
        "config_dir": config_dir,
        "data_dir": data_dir,
        "config_ro": bool(args.config_ro or hardened),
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
        "deny": _normalise_domains(args.deny),
    }


def _build_env(settings: dict, existing_env: dict[str, str]) -> dict[str, str]:
    values = dict(existing_env)
    values["OPENCODE_PASSWORD"] = settings["password"]
    values["SANDBOX_BIND"] = settings["bind"]
    values["SANDBOX_PORT"] = str(settings["port"])
    values["SANDBOX_EGRESS_MODE"] = settings["egress_mode"]
    values["SANDBOX_MODE"] = settings["mode"]
    values["SANDBOX_HARDENED"] = "1" if settings["hardened"] else "0"
    values.pop("SANDBOX_ISOLATED", None)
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
    helpers.validate_generated_names(workspace)
    mode = _resolve_mode(args, workspace)
    existing_compose = helpers.compose_path(workspace).is_file()
    existing_env = helpers.read_env(helpers.env_path(workspace))

    if mode == "fragment" and args.egress in ("allowlist", "denylist"):
        raise helpers.SandboxError(
            "Fragment mode cannot be combined with proxy egress "
            "(--egress allowlist or --egress denylist); use --egress direct "
            "or --standalone."
        )

    allow_update = None if mode == "fragment" else _egress_update(args, workspace)
    if allow_update is not None:
        return allow_update

    if existing_compose and not args.force:
        raise helpers.SandboxError(
            f"{helpers.compose_path(workspace)} already exists. Use --force to regenerate it."
        )

    if (existing_compose
            and helpers.compose_mode(workspace) != mode
            and helpers.container_exists(helpers.container_name(workspace))):
        raise helpers.SandboxError(
            "The sandbox container still exists. Run 'sandbox-code stop --down' "
            "before changing integration modes."
        )

    settings = _resolve_settings(
        args, workspace, existing_compose, existing_env, mode,
    )

    sb = helpers.sb_dir(workspace)
    sb.mkdir(parents=True, exist_ok=True)

    domains: list[str] = []
    if settings["egress_mode"] == "allowlist":
        domains = helpers.read_allowlist(workspace)
        for domain in settings["allow"]:
            if domain not in domains:
                domains.append(domain)
        helpers.write_egress_list(workspace, "allowlist", domains)
    elif settings["egress_mode"] == "denylist":
        domains = helpers.read_denylist(workspace)
        for domain in settings["deny"]:
            if domain not in domains:
                domains.append(domain)
        helpers.write_egress_list(workspace, "denylist", domains)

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
        egress_mode=settings["egress_mode"],
        bind=settings["bind"],
        port=settings["port"],
        memory=settings["memory"],
        cpus=settings["cpus"],
        pids_limit=settings["pids_limit"],
        squid_conf=helpers.squid_conf_path(workspace) if settings["proxy"] else None,
        gateway_mode=settings["gateway_mode"],
        fragment=settings["fragment"],
    )

    helpers.compose_path(workspace).write_text(compose.render_compose(compose_config))
    helpers.entrypoint_path(workspace).write_text(
        compose.render_entrypoint(
            workspace,
            settings["proxy"],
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
    _info(f"Egress:     {settings['egress_mode']}")
    _info(f"Hardened:   {'yes' if settings['hardened'] else 'no'}")
    _info(f"Mode:       {settings['mode']}")
    if settings["fragment"]:
        _info("Include:    add to the host Compose file:")
        _info("  include:")
        _info("    - path: .sandbox-code/docker-compose.yml")
    if settings["password"] == constants.DEFAULT_PASSWORD:
        _warn("Using the default password 'sandbox-code'. Change it with "
              "--password <secret> on the next init --force.")
    if settings["bind"] == "0.0.0.0":
        _warn("The server is published on all interfaces over plain HTTP. Use --bind 127.0.0.1 "
              "or a Tailscale address if the network is not trusted.")
    if settings["egress_mode"] in ("allowlist", "denylist"):
        if domains:
            _info(
                f"Egress list: {helpers.egress_list_path(workspace, settings['egress_mode'])} "
                f"({len(domains)} domains)"
            )
        elif settings["egress_mode"] == "allowlist":
            _warn("The allowlist is empty; all egress is blocked. Add domains with "
                  f"'sandbox-code init --allow <domain>' or edit "
                  f"{helpers.egress_list_path(workspace, 'allowlist')}.")
        else:
            _warn("The denylist is empty; all egress is allowed. Add blocked domains with "
                  f"'sandbox-code init --deny <domain>' or edit "
                  f"{helpers.egress_list_path(workspace, 'denylist')}.")
    if settings["fragment"]:
        _info("Next: docker compose up -d")
    else:
        _info("Next: sandbox-code build   (optional)")
        _info("      sandbox-code run")
    return 0
