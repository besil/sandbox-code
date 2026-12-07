from __future__ import annotations

import json
import os
import pathlib
import shutil
import sys

from . import compose, constants, helpers, masks, policy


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
    mode = policy.mode_from_env(env_values)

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


def _resolve_settings(args, workspace: pathlib.Path, existing_compose: bool,
                      existing_env: dict[str, str]) -> dict:
    if args.allow and args.deny:
        raise helpers.SandboxError("--allow and --deny are mutually exclusive.")
    if args.hardened and (args.ssh or args.github):
        raise helpers.SandboxError("--hardened cannot be combined with --ssh or --github.")

    egress_mode = args.egress
    if egress_mode is None:
        egress_mode = policy.mode_from_env(existing_env)
    if egress_mode not in constants.EGRESS_MODES:
        raise helpers.SandboxError(f"Invalid egress mode: {egress_mode}")

    if args.allow and egress_mode != "allowlist":
        raise helpers.SandboxError(
            "--allow is only valid with --egress allowlist."
        )
    if args.deny and egress_mode != "denylist":
        raise helpers.SandboxError("--deny is only valid with --egress denylist.")
    if egress_mode == "direct" and (args.allow or args.deny):
        raise helpers.SandboxError("--egress direct cannot be combined with --allow or --deny.")
    if egress_mode == "internet-only" and (args.allow or args.deny):
        raise helpers.SandboxError(
            "--egress internet-only does not use --allow or --deny."
        )

    proxy = policy.is_proxy_mode(egress_mode)
    no_publish = bool(getattr(args, "no_publish", False))
    hardened = bool(args.hardened)

    port = args.port
    if port is None:
        port = int(existing_env.get("SANDBOX_PORT", 0) or 0) or constants.DEFAULT_PORT
    if port <= 0 or port > 65535:
        raise helpers.SandboxError(f"Invalid port: {port}")

    existing_port = int(existing_env.get("SANDBOX_PORT", 0) or 0)
    if not no_publish and (
        not existing_compose or (args.port is not None and args.port != existing_port)
    ):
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

    mask_paths = masks.normalise_mask_paths([
        constants.DEFAULT_MASK,
        *(getattr(args, "mask", None) or []),
    ])
    removed_masks = set(masks.normalise_mask_paths(getattr(args, "no_mask", None)))
    mask_paths = [item for item in mask_paths if item not in removed_masks]
    if args.no_git and constants.DEFAULT_MASK not in mask_paths:
        # Compatibility alias: --no-git always hides .git, even with --no-mask.
        mask_paths.append(constants.DEFAULT_MASK)
    mask_entries = masks.mask_entries(workspace, mask_paths)
    mask_empty_file = (
        helpers.mask_empty_path(workspace)
        if any(not mask.is_dir for mask in mask_entries)
        else None
    )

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
        "no_git": bool(args.no_git),
        "masks": mask_entries,
        "mask_empty_file": mask_empty_file,
        "no_publish": no_publish,
        "gateway_mode": gateway_mode,
        "memory": memory,
        "cpus": cpus,
        "pids_limit": pids_limit,
        "image": args.image,
        "opencode_version": args.opencode_version,
        "openspec_version": args.openspec_version,
        "openspec": bool(args.openspec),
        "no_init": bool(args.no_init),
        "allow": _normalise_domains(args.allow),
        "deny": _normalise_domains(args.deny),
    }


def _build_env(settings: dict, existing_env: dict[str, str]) -> dict[str, str]:
    values = dict(existing_env)
    values["OPENCODE_PASSWORD"] = settings["password"]
    values["SANDBOX_BIND"] = settings["bind"]
    values["SANDBOX_PORT"] = str(settings["port"])
    values["SANDBOX_EGRESS_MODE"] = settings["egress_mode"]
    values["SANDBOX_HARDENED"] = "1" if settings["hardened"] else "0"
    values.pop("SANDBOX_ISOLATED", None)
    values["SANDBOX_NO_PUBLISH"] = "1" if settings["no_publish"] else "0"
    values["SANDBOX_MASKS"] = json.dumps(
        [mask.path for mask in settings["masks"]],
        separators=(",", ":"),
    )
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

    allow_update = _egress_update(args, workspace)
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
    elif settings["egress_mode"] == "internet-only":
        helpers.write_squid_conf(workspace, [], "internet-only")

    if settings["mask_empty_file"] is not None:
        settings["mask_empty_file"].parent.mkdir(parents=True, exist_ok=True)
        settings["mask_empty_file"].write_text("")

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
        masks=settings["masks"],
        mask_empty_file=settings["mask_empty_file"],
        egress_mode=settings["egress_mode"],
        bind=settings["bind"],
        port=settings["port"],
        publish=not settings["no_publish"],
        memory=settings["memory"],
        cpus=settings["cpus"],
        pids_limit=settings["pids_limit"],
        squid_conf=helpers.squid_conf_path(workspace) if settings["proxy"] else None,
        gateway_mode=settings["gateway_mode"],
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
    if settings["no_publish"]:
        _info("Server:     TUI only (no published port)")
    else:
        _info(f"Server:     {helpers.primary_url(settings['bind'], settings['port'])}")
    _info(f"Password:   {settings['password']}")
    _info(f"Egress:     {settings['egress_mode']}")
    _info(f"Hardened:   {'yes' if settings['hardened'] else 'no'}")
    if settings["password"] == constants.DEFAULT_PASSWORD:
        _warn("Using the default password 'sandbox-code'. Change it with "
              "--password <secret> on the next init --force.")
    if settings["bind"] == "0.0.0.0" and not settings["no_publish"]:
        _warn("The server is published on all interfaces over plain HTTP. Use --bind 127.0.0.1 "
              "or a Tailscale address if the network is not trusted.")
    if settings["egress_mode"] in constants.EGRESS_LIST_MODES:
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
    elif settings["egress_mode"] == "internet-only":
        _info("Egress list: none (proxy denies private networks)")
    _info("Next: sandbox-code build   (optional)")
    _info("      sandbox-code run")
    return 0
