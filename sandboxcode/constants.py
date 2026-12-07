from __future__ import annotations

import pathlib

# Host-side persistent locations.
HOME = pathlib.Path.home()
SANDBOX_HOME = HOME / ".sandbox-code"
CONFIG_DIR = SANDBOX_HOME / "opencode" / "config"
GLOBAL_ENV_PATH = SANDBOX_HOME / "config" / "opencode.env"
DATA_ROOT = SANDBOX_HOME / "opencode" / "data" / "projects"
GITMIRROR_DIR = SANDBOX_HOME / "gitmirror"

# Recorded project paths under this root are stale; never read or create it.
LEGACY_SANDBOX_HOME = HOME / ".config" / "sandbox-code"
SSH_DIR = HOME / ".ssh"
GH_DIR = HOME / ".config" / "gh"

# Repository assets.
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_TEMPLATE_DIR = REPO_ROOT / "config"
TEMPLATES_DIR = REPO_ROOT / "templates"

# Per-project generated files.
SANDBOX_DIR = ".sandbox-code"
COMPOSE_FILE = "docker-compose.yml"
ENV_FILE = ".env"
ENTRYPOINT_FILE = "entrypoint.sh"
INIT_SCRIPT = "sandbox-init.sh"
INIT_SCRIPT_REL = f"{SANDBOX_DIR}/{INIT_SCRIPT}"

DEFAULT_PORT = 4096
DEFAULT_BIND = "0.0.0.0"
DEFAULT_PASSWORD = "sandbox-code"
SERVER_PORT = 4096
DEFAULT_PROXY_IMAGE = "ubuntu/squid:latest"
DEFAULT_FORWARD_IMAGE = "alpine/socat:latest"

EGRESS_MODES = ("direct", "allowlist", "denylist", "internet-only")
EGRESS_PROXY_MODES = ("allowlist", "denylist", "internet-only")
EGRESS_LIST_MODES = ("allowlist", "denylist")
DEFAULT_MASK = ".git"

API_KEY_VARS = [
    "DEEPSEEK_API_KEY",
    "ZAI_API_KEY",
    "OPENROUTER_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "OPENCODE_API_KEY",
]
