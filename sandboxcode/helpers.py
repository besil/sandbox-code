from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

from . import constants


class SandboxError(Exception):
    """A user-facing sandbox-code error."""


# ---------------------------------------------------------------------------
# paths and identity
# ---------------------------------------------------------------------------

def project_root(path: str | None = None, force: bool = False,
                 home: pathlib.Path | None = None) -> pathlib.Path:
    """Resolve the project root and refuse dangerous roots."""
    candidate = pathlib.Path(path or os.getcwd()).expanduser().resolve()
    home = (home or pathlib.Path.home()).expanduser().resolve()

    if not candidate.is_dir():
        raise SandboxError(f"Project path is not a directory: {candidate}")

    dangerous = candidate == pathlib.Path("/") or candidate == home or candidate in home.parents
    if dangerous and not force:
        raise SandboxError(
            f"Refusing to use {candidate} as a project root. "
            "Run from a project directory, pass -w PATH, or use --force."
        )
    return candidate


_SLUG_MAX_LENGTH = 48
MAX_GENERATED_NAME_LENGTH = 128
_ASCII_LOWER = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "abcdefghijklmnopqrstuvwxyz",
)
_COMPOSE_NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")
_CONTAINER_NAME_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]+")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", value.translate(_ASCII_LOWER))
    slug = slug.strip("-_")
    if len(slug) > _SLUG_MAX_LENGTH:
        slug = slug[:_SLUG_MAX_LENGTH].rstrip("-_")
    return slug


def is_valid_generated_name(value: str) -> bool:
    return (
        0 < len(value) <= MAX_GENERATED_NAME_LENGTH
        and _COMPOSE_NAME_RE.fullmatch(value) is not None
    )


def is_valid_compose_project_name(value: str) -> bool:
    return (
        0 < len(value) <= MAX_GENERATED_NAME_LENGTH
        and _COMPOSE_NAME_RE.fullmatch(value) is not None
    )


def is_valid_container_name(value: str) -> bool:
    return (
        0 < len(value) <= MAX_GENERATED_NAME_LENGTH
        and _CONTAINER_NAME_RE.fullmatch(value) is not None
    )


def _identity(workspace: pathlib.Path) -> str:
    slug = slugify(workspace.name)
    digest = workspace_hash(workspace)[:8]
    if slug:
        return f"{slug}-{digest}"
    return digest


def workspace_hash(workspace: pathlib.Path) -> str:
    return hashlib.sha256(str(workspace.resolve()).encode()).hexdigest()[:16]


def compose_project_name(workspace: pathlib.Path) -> str:
    return f"sandbox-code-{_identity(workspace)}"


def container_name(workspace: pathlib.Path) -> str:
    return compose_project_name(workspace)


def proxy_container_name(workspace: pathlib.Path) -> str:
    return f"{compose_project_name(workspace)}-proxy"


def forward_container_name(workspace: pathlib.Path) -> str:
    return f"{compose_project_name(workspace)}-forward"


def validate_generated_names(workspace: pathlib.Path) -> None:
    candidates = [
        ("Compose project name", compose_project_name(workspace),
         is_valid_compose_project_name),
        ("container name", container_name(workspace),
         is_valid_container_name),
        ("proxy container name", proxy_container_name(workspace),
         is_valid_container_name),
        ("forwarder container name", forward_container_name(workspace),
         is_valid_container_name),
    ]
    for label, value, grammar in candidates:
        if not is_valid_generated_name(value) or not grammar(value):
            raise SandboxError(f"Generated {label} {value!r} is invalid.")


def data_dir(workspace: pathlib.Path) -> pathlib.Path:
    return constants.DATA_ROOT / workspace_hash(workspace)


def sb_dir(workspace: pathlib.Path) -> pathlib.Path:
    return workspace / constants.SANDBOX_DIR


def compose_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / constants.COMPOSE_FILE


def env_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / constants.ENV_FILE


def entrypoint_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / constants.ENTRYPOINT_FILE


def init_script_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / constants.INIT_SCRIPT


def allowlist_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / "allowlist.txt"


def denylist_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / "denylist.txt"


def egress_list_path(workspace: pathlib.Path, mode: str) -> pathlib.Path:
    return denylist_path(workspace) if mode == "denylist" else allowlist_path(workspace)


def squid_conf_path(workspace: pathlib.Path) -> pathlib.Path:
    return sb_dir(workspace) / "squid.conf"


def is_initialized(workspace: pathlib.Path) -> bool:
    return compose_path(workspace).is_file()


def host_compose_path(workspace: pathlib.Path) -> pathlib.Path | None:
    """Return the root host Compose file, if one exists."""
    for name in constants.HOST_COMPOSE_FILES:
        path = workspace / name
        if path.is_file():
            return path
    return None


def compose_mode(workspace: pathlib.Path) -> str:
    """Return "standalone" or "fragment" for an initialized project."""
    env = read_env(env_path(workspace))
    mode = env.get("SANDBOX_MODE", "")
    if mode in ("standalone", "fragment"):
        return mode
    path = compose_path(workspace)
    if not path.is_file():
        return "standalone"
    for line in path.read_text().splitlines():
        if line.startswith("name:"):
            return "standalone"
    return "fragment"


def container_exists(name: str) -> bool:
    """Return True when a container with this exact name exists."""
    try:
        result = subprocess.run(
            ["docker", "ps", "-a", "--filter", f"name=^{name}$",
             "--format", "{{.Names}}"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and name in result.stdout.split()


def warn_pending_conversion(workspace: pathlib.Path) -> bool:
    """Warn when a standalone project could be converted to a fragment."""
    if not is_initialized(workspace) or compose_mode(workspace) != "standalone":
        return False
    host = host_compose_path(workspace)
    if host is None:
        return False
    print(
        f"[WARNING] {host.name} was detected, but this project was initialized "
        "standalone. Re-run 'sandbox-code init --force' to integrate the "
        "sandbox with the host Compose project.",
        file=sys.stderr,
    )
    return True


def compose_includes_global_env(workspace: pathlib.Path) -> bool:
    path = compose_path(workspace)
    if not path.is_file():
        return False
    return str(constants.GLOBAL_ENV_PATH) in path.read_text()


def _is_under(path: str, root: pathlib.Path) -> bool:
    try:
        candidate = pathlib.Path(path).expanduser().resolve()
        parent = root.expanduser().resolve()
    except (OSError, RuntimeError):
        return False
    return candidate == parent or parent in candidate.parents


def legacy_state_paths(workspace: pathlib.Path) -> list[str]:
    """Return recorded env keys whose path points under the legacy root."""
    env = read_env(env_path(workspace))
    return [
        key for key in ("SANDBOX_CONFIG_DIR", "SANDBOX_DATA_DIR")
        if env.get(key) and _is_under(env[key], constants.LEGACY_SANDBOX_HOME)
    ]


def detect_features(workspace: pathlib.Path) -> dict[str, object]:
    """Return the enabled project features without touching Docker."""
    env = read_env(env_path(workspace))
    compose_file = compose_path(workspace)
    compose = compose_file.read_text() if compose_file.is_file() else ""

    def flag(name: str) -> bool:
        return env.get(name) == "1"

    egress_mode = env.get("SANDBOX_EGRESS_MODE", "")
    if egress_mode not in ("direct", "allowlist", "denylist"):
        egress_mode = "allowlist" if (
            flag("SANDBOX_ISOLATED") or "egress-proxy:" in compose
        ) else "direct"
    proxy = egress_mode in ("allowlist", "denylist")
    no_init = flag("SANDBOX_NO_INIT")
    hardened = flag("SANDBOX_HARDENED") or flag("SANDBOX_ISOLATED")
    return {
        "project": str(workspace),
        "container": container_name(workspace),
        "mode": compose_mode(workspace),
        "image": env.get("SANDBOX_IMAGE", "sandbox-code:latest"),
        "bind": env.get("SANDBOX_BIND", constants.DEFAULT_BIND),
        "port": int(env.get("SANDBOX_PORT", constants.DEFAULT_PORT)),
        "ssh": flag("SANDBOX_SSH") or 'target: "/home/ubuntu/.ssh"' in compose,
        "github": flag("SANDBOX_GITHUB") or 'target: "/home/ubuntu/.config/gh"' in compose,
        "no_git": flag("SANDBOX_NO_GIT") or "/workspace/.git" in compose,
        "hardened": hardened,
        "egress_mode": egress_mode,
        "init_script": (not no_init) and init_script_path(workspace).is_file(),
        "init_script_path": str(init_script_path(workspace)),
        "openspec": flag("SANDBOX_OPENSPEC"),
        "egress_list_count": len(read_egress_list(workspace, egress_mode)) if proxy else 0,
        "egress_list_path": str(egress_list_path(workspace, egress_mode)) if proxy else "",
        "data_dir": env.get("SANDBOX_DATA_DIR", str(data_dir(workspace))),
        "config_dir": env.get("SANDBOX_CONFIG_DIR", str(constants.CONFIG_DIR)),
    }


# ---------------------------------------------------------------------------
# env files
# ---------------------------------------------------------------------------

def env_quote(value: str) -> str:
    if value == "" or any(ch in value for ch in " \t#\"'\n"):
        escaped = (value.replace("\\", "\\\\")
                   .replace('"', '\\"')
                   .replace("\n", "\\n"))
        return f'"{escaped}"'
    return value


def read_env(path: pathlib.Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
            value = (value.replace("\\n", "\n")
                     .replace('\\"', '"')
                     .replace("\\\\", "\\"))
        values[key.strip()] = value
    return values


def write_env(path: pathlib.Path, values: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{key}={env_quote(str(value))}" for key, value in values.items()]
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)


def global_env_path() -> pathlib.Path:
    return constants.GLOBAL_ENV_PATH


def strip_api_keys(values: dict[str, str]) -> dict[str, str]:
    """Remove known provider API keys from an env mapping."""
    return {key: value for key, value in values.items()
            if key not in constants.API_KEY_VARS}


def refresh_global_env() -> None:
    """Update known API-key entries in the host-global env file."""
    path = constants.GLOBAL_ENV_PATH
    values = read_env(path)
    changed = not path.exists()
    for key in constants.API_KEY_VARS:
        current = os.environ.get(key, "")
        if current and values.get(key) != current:
            values[key] = current
            changed = True
    if changed:
        write_env(path, values)


def migrate_project_api_keys(workspace: pathlib.Path) -> None:
    """Move known API keys from a project env to the global env file."""
    path = env_path(workspace)
    if not path.is_file():
        return
    project = read_env(path)
    migrated = {key: project[key] for key in constants.API_KEY_VARS
                if project.get(key)}
    if not migrated:
        return
    global_values = read_env(constants.GLOBAL_ENV_PATH)
    for key, value in migrated.items():
        if not global_values.get(key):
            global_values[key] = value
        project.pop(key, None)
    write_env(constants.GLOBAL_ENV_PATH, global_values)
    write_env(path, project)


# ---------------------------------------------------------------------------
# ports and addresses
# ---------------------------------------------------------------------------

def port_available(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def assert_port_free(port: int) -> None:
    if port <= 0 or port > 65535:
        raise SandboxError(f"Invalid port: {port}")
    if not port_available(port, "0.0.0.0") or not port_available(port, "127.0.0.1"):
        raise SandboxError(
            f"Port {port} is already in use. Choose another port with --port."
        )


def _command_addresses() -> list[str]:
    addresses: list[str] = []
    commands = [
        ["ifconfig"],
        ["ip", "-4", "-o", "addr", "show"],
    ]
    for command in commands:
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode != 0:
            continue
        addresses.extend(re.findall(r"\binet\s+(?:addr:)?(\d+\.\d+\.\d+\.\d+)", result.stdout))
        if addresses:
            break
    return addresses


def host_addresses() -> list[str]:
    """Return unique non-loopback IPv4 addresses on the host."""
    found: list[str] = []
    for address in _command_addresses():
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if ip.version != 4 or ip.is_loopback or ip.is_link_local or str(ip) == "0.0.0.0":
            continue
        if str(ip) not in found:
            found.append(str(ip))

    if not found:
        try:
            _, _, ips = socket.gethostbyname_ex(socket.gethostname())
        except OSError:
            ips = []
        for address in ips:
            if address not in found and not address.startswith("127."):
                found.append(address)
    return found


def is_tailscale(address: str) -> bool:
    try:
        return ipaddress.ip_address(address) in ipaddress.ip_network("100.64.0.0/10")
    except ValueError:
        return False


def parse_bind(value: str | None) -> str:
    """Normalise a bind setting to an IPv4 address Docker can publish on."""
    raw = (value or constants.DEFAULT_BIND).strip()
    if raw in ("", "0.0.0.0"):
        return "0.0.0.0"
    if raw in ("localhost", "127.0.0.1"):
        return "127.0.0.1"
    if raw == "lan":
        candidates = [ip for ip in host_addresses() if not is_tailscale(ip)]
        if not candidates:
            raise SandboxError("No LAN address found; pass an explicit --bind address.")
        return candidates[0]
    if raw == "tailscale":
        candidates = [ip for ip in host_addresses() if is_tailscale(ip)]
        if not candidates:
            raise SandboxError("No Tailscale address found; pass an explicit --bind address.")
        return candidates[0]

    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        try:
            return socket.gethostbyname(raw)
        except OSError as exc:
            raise SandboxError(f"Cannot resolve bind address '{raw}'.") from exc
    if ip.version != 4:
        raise SandboxError("Only IPv4 bind addresses are supported.")
    return str(ip)


def connection_urls(bind: str, port: int) -> list[str]:
    if bind == "0.0.0.0":
        urls = [f"http://127.0.0.1:{port}"]
        urls.extend(f"http://{ip}:{port}" for ip in host_addresses())
        return list(dict.fromkeys(urls))
    return [f"http://{bind}:{port}"]


def primary_url(bind: str, port: int) -> str:
    urls = connection_urls(bind, port)
    for url in urls:
        if "127.0.0.1" in url:
            return url
    return urls[0]


def health_host(bind: str) -> str:
    return "127.0.0.1" if bind in ("0.0.0.0", "") else bind


# ---------------------------------------------------------------------------
# docker and health
# ---------------------------------------------------------------------------

def docker_compose(workspace: pathlib.Path, *args: str) -> list[str]:
    if compose_mode(workspace) == "fragment":
        host = host_compose_path(workspace)
        if host is not None:
            return ["docker", "compose", "-f", str(host), *args]
    return [
        "docker", "compose",
        "-f", str(compose_path(workspace)),
        "-p", compose_project_name(workspace),
        *args,
    ]


def run_compose(workspace: pathlib.Path, *args: str,
                capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        docker_compose(workspace, *args),
        cwd=workspace,
        env=os.environ,
        text=True,
        capture_output=capture,
    )


def docker_server_version() -> str | None:
    try:
        result = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def gateway_mode_supported() -> bool:
    version = docker_server_version()
    if not version:
        return False
    match = re.match(r"(\d+)\.(\d+)", version)
    if not match:
        return False
    return (int(match.group(1)), int(match.group(2))) >= (29, 0)


def _basic_auth(password: str) -> str:
    token = base64.b64encode(f"opencode:{password}".encode()).decode()
    return f"Basic {token}"


def health_check(host: str, port: int, password: str,
                 timeout: float = 5.0) -> tuple[bool, object]:
    url = f"http://{host}:{port}/api/info"
    request = urllib.request.Request(url, headers={"Authorization": _basic_auth(password)})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return True, json.loads(response.read().decode())
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError) as exc:
        return False, str(exc)


def wait_for_health(host: str, port: int, password: str,
                    timeout: float = 300.0, interval: float = 2.0) -> tuple[bool, object]:
    deadline = time.monotonic() + timeout
    last: object = "not started"
    while time.monotonic() < deadline:
        ok, result = health_check(host, port, password)
        if ok:
            return True, result
        last = result
        time.sleep(interval)
    return False, last


# ---------------------------------------------------------------------------
# host state
# ---------------------------------------------------------------------------

def ensure_config_seeded(config_dir: pathlib.Path | None = None) -> list[pathlib.Path]:
    """Copy repository config defaults once; never overwrite user edits."""
    target = config_dir or constants.CONFIG_DIR
    target.mkdir(parents=True, exist_ok=True)
    created: list[pathlib.Path] = []
    for name in ("opencode.jsonc", "cli.json"):
        destination = target / name
        source = constants.CONFIG_TEMPLATE_DIR / name
        if not destination.exists() and source.exists():
            shutil.copy2(source, destination)
            created.append(destination)
    return created


def ensure_gitignore(workspace: pathlib.Path) -> None:
    entries = [
        f"{constants.SANDBOX_DIR}/*",
        f"!{constants.SANDBOX_DIR}/{constants.INIT_SCRIPT}",
    ]
    gitignore = workspace / ".gitignore"
    existing: set[str] = set()
    content = ""
    if gitignore.is_file():
        content = gitignore.read_text()
        existing = {line.strip() for line in content.splitlines()}
    missing = [entry for entry in entries if entry not in existing]
    if not missing:
        return
    prefix = "" if not content or content.endswith("\n") else "\n"
    lines = ["# sandbox-code generated files", *missing, ""]
    with gitignore.open("a") as handle:
        handle.write(prefix + "\n".join(lines))


def clean_gitignore(workspace: pathlib.Path) -> None:
    managed = {
        f"{constants.SANDBOX_DIR}/*",
        f"!{constants.SANDBOX_DIR}/{constants.INIT_SCRIPT}",
        "# sandbox-code generated files",
    }
    gitignore = workspace / ".gitignore"
    if not gitignore.is_file():
        return
    lines = gitignore.read_text().splitlines()
    kept = [line for line in lines if line.strip() not in managed]
    if len(kept) != len(lines):
        gitignore.write_text("\n".join(kept) + ("\n" if kept else ""))


def ensure_gitmirror(workspace: pathlib.Path) -> pathlib.Path | None:
    if shutil.which("git") is None:
        return None
    digest = workspace_hash(workspace)
    repo_root = constants.GITMIRROR_DIR / digest
    gitdir = repo_root / ".git"
    if (gitdir / "HEAD").exists():
        return gitdir

    constants.GITMIRROR_DIR.mkdir(parents=True, exist_ok=True)
    if repo_root.exists():
        shutil.rmtree(repo_root, ignore_errors=True)
    subprocess.run(["git", "init", "-q", str(repo_root)], check=True)
    subprocess.run(
        [
            "git", "-C", str(repo_root),
            "-c", "user.name=sandbox-code",
            "-c", "user.email=sandbox-code@localhost",
            "-c", "commit.gpgsign=false",
            "commit", "--allow-empty", "-q", "-m", "sandbox-code project marker",
        ],
        check=True,
    )
    return gitdir


def init_marker_key(workspace: pathlib.Path) -> str:
    raw = f"{workspace.resolve()}:{constants.INIT_SCRIPT_REL}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def openspec_marker_key(workspace: pathlib.Path) -> str:
    raw = f"{workspace.resolve()}:openspec"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# egress allowlist
# ---------------------------------------------------------------------------

def normalise_domain(value: str) -> str:
    domain = value.strip().lower().rstrip(".")
    if "://" in domain:
        domain = domain.split("://", 1)[1]
    domain = domain.split("/", 1)[0]
    if not domain:
        raise SandboxError(f"Invalid domain: {value!r}")
    return domain


def _read_list(path: pathlib.Path) -> list[str]:
    if not path.is_file():
        return []
    domains: list[str] = []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        domains.append(line)
    return domains


def read_egress_list(workspace: pathlib.Path, mode: str) -> list[str]:
    return _read_list(egress_list_path(workspace, mode))


def read_allowlist(workspace: pathlib.Path) -> list[str]:
    return read_egress_list(workspace, "allowlist")


def read_denylist(workspace: pathlib.Path) -> list[str]:
    return read_egress_list(workspace, "denylist")


def render_squid_conf(domains: list[str], mode: str = "allowlist") -> str:
    label = "denylist" if mode == "denylist" else "allowlist"
    lines = [
        f"# Generated by sandbox-code. Edit the {label} instead of this file.",
        "http_port 3128",
        "cache deny all",
        "acl SSL_ports port 443",
        "acl Safe_ports port 80 443",
        "acl CONNECT method CONNECT",
        "acl all src all",
    ]
    if mode == "denylist":
        if domains:
            lines.append("acl blocked dstdomain " + " ".join(domains))
        lines.extend([
            "http_access deny CONNECT !SSL_ports",
            "http_access deny !Safe_ports",
        ])
        if domains:
            lines.append("http_access deny CONNECT blocked")
            lines.append("http_access deny blocked")
        lines.extend([
            "http_access allow all",
            "access_log /var/log/squid/access.log",
            "",
        ])
        return "\n".join(lines)

    if domains:
        lines.append("acl allowed dstdomain " + " ".join(domains))
    lines.extend([
        "http_access deny CONNECT !SSL_ports",
        "http_access deny !Safe_ports",
    ])
    if domains:
        lines.append("http_access allow CONNECT allowed")
        lines.append("http_access allow allowed")
    lines.extend([
        "http_access deny all",
        "access_log /var/log/squid/access.log",
        "",
    ])
    return "\n".join(lines)


def write_squid_conf(workspace: pathlib.Path, domains: list[str] | None = None,
                     mode: str = "allowlist") -> pathlib.Path:
    directory = sb_dir(workspace)
    directory.mkdir(parents=True, exist_ok=True)
    if domains is None:
        domains = read_egress_list(workspace, mode)
    path = squid_conf_path(workspace)
    path.write_text(render_squid_conf(domains, mode))
    return path


def write_egress_list(workspace: pathlib.Path, mode: str, domains: list[str]) -> pathlib.Path:
    directory = sb_dir(workspace)
    directory.mkdir(parents=True, exist_ok=True)
    normalised: list[str] = []
    for domain in domains:
        item = normalise_domain(domain)
        if item not in normalised:
            normalised.append(item)
    path = egress_list_path(workspace, mode)
    body = [
        f"# sandbox-code egress {mode}",
        "# One domain per line; a leading dot matches subdomains.",
        *normalised,
        "",
    ]
    path.write_text("\n".join(body))
    write_squid_conf(workspace, normalised, mode)
    return path


def write_allowlist(workspace: pathlib.Path, domains: list[str]) -> pathlib.Path:
    return write_egress_list(workspace, "allowlist", domains)


def write_denylist(workspace: pathlib.Path, domains: list[str]) -> pathlib.Path:
    return write_egress_list(workspace, "denylist", domains)


def update_egress_list(workspace: pathlib.Path, mode: str, domains: list[str]) -> list[str]:
    existing = read_egress_list(workspace, mode)
    for domain in domains:
        item = normalise_domain(domain)
        if item not in existing:
            existing.append(item)
    write_egress_list(workspace, mode, existing)
    return existing


def update_allowlist(workspace: pathlib.Path, domains: list[str]) -> list[str]:
    return update_egress_list(workspace, "allowlist", domains)


def update_denylist(workspace: pathlib.Path, domains: list[str]) -> list[str]:
    return update_egress_list(workspace, "denylist", domains)
