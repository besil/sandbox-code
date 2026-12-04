# Design

## Context

The repository currently generates `.sandbox-code/sandbox-run.sh` from `sandbox-code.py` and runs an interactive OpenCode TUI with `docker run`. The container is persistent, the workspace is mounted at `/workspace`, and configuration/data live under `~/.config/sandbox-code/`. There is no server mode, no Compose file, no port publication, and no egress isolation. See `proposal.md` for motivation.

The target is a per-project, always-on OpenCode server for unsupervised agents. Clients are external to this repository; they connect to the printed URL with the printed password. OpenSpec is initialized in this repository, and this change introduces the first set of capability specs.

Constraints:

- `sandbox-code.py` remains Python standard library only.
- Docker Compose is the runtime; no host-side orchestration service.
- The design must work on macOS (Docker Desktop) and Linux.
- The isolated network profile uses Docker 29+ gateway isolation where available and degrades with a warning elsewhere.
- Client pairing, TUI management, and client-specific workflows are out of scope.

## Goals / Non-Goals

**Goals:**

- Generate a local, inspectable per-project Compose stack.
- Run `opencode serve` detached with a stable password and health-checked startup.
- Keep only the project at `/workspace`, plus config and per-project data.
- Offer a default LAN-accessible stack and an opt-in isolated stack.
- Make the isolated stack's egress explicit and allowlist-driven.
- Bake OpenCode and OpenSpec into the image and remove runtime OpenSpec installs.
- Remove the old command tree and runner so there is one lifecycle to maintain.

**Non-Goals:**

- Client management: no pairing, QR, connect, TUI, or mobile-specific logic.
- Host-level firewall management or kernel-hard isolation; Docker remains the boundary.
- A single server hosting multiple projects; each project gets its own stack.
- Protecting against an agent that edits `.sandbox-code/docker-compose.yml`; the Compose file is trusted input.
- Automatic DNS filtering; this is documented as an optional hardening step.
- A Compose checksum guard.

## Decisions

### Per-project Compose, generated locally

`init` writes `.sandbox-code/docker-compose.yml`, `.env`, and `entrypoint.sh` in the project. This matches the requested workflow, keeps the stack inspectable, and allows direct `docker compose -f .sandbox-code/docker-compose.yml up`.

**Alternative:** keep the generated `sandbox-run.sh` and add `docker run -d -p`. Rejected: no declarative file, harder lifecycle, and the user explicitly asked for Compose.

**Alternative:** generate the Compose file outside the workspace. Rejected: the user wants a project-local Compose file. The trust trade-off is documented.

### `run` maps to `up -d --wait`

The server is a service, so `run` starts it detached, waits for the health check, prints connection details, and returns. `--foreground` follows logs; `--no-wait` skips the health wait.

**Alternative:** `opencode run`/`docker compose run`. Rejected: one-off containers do not publish ports by default and do not persist as a server.

**Alternative:** foreground `docker compose up` by default. Rejected: closing the terminal would stop the service, which conflicts with unsupervised remote work.

### Keep `/workspace`; no host-path mirroring

The workspace stays at `/workspace`, consistent with the existing design. A host TUI connecting bare with `opencode --server` sends its host directory, the container cannot resolve it, and the TUI falls back to `/workspace`. This was verified on OpenCode 2.4.1.

**Alternative:** mirror the host path inside the container. Rejected: unnecessary for the TUI, adds host-specific paths, and complicates scripts that assume `/workspace`.

**Known limitation:** passing a directory to `opencode --server` still resolves client-side (issue #47665), and `opencode run --server` from a host-only cwd fails (issue #52394). The docs describe the bare-TUI workflow; the sandbox does not wrap clients.

### Default stack: one service on the bridge network

The default is one service, `ports: ${SANDBOX_BIND}:${SANDBOX_PORT}:4096`, bind `0.0.0.0`, port `4096`. This is the simplest path for LAN clients. The CLI warns about plain HTTP and LAN exposure.

**Alternative:** bind `127.0.0.1` by default. Rejected for this project's remote-client goal; users can pass `--bind 127.0.0.1` explicitly.

### Isolated stack: internal network + egress proxy + port-forwarder

`internal: true` alone breaks model access, package installs, and port publication. The isolated profile therefore uses three services:

- `opencode` on an internal-only network.
- `egress-proxy` (Squid) dual-homed; the only outbound path, with a domain allowlist.
- `port-forward` (socat) dual-homed; publishes the host port and forwards to `opencode:4096`.

The internal network uses `gateway_mode_ipv4: isolated` where supported to remove the bridge address and block host-service access through the gateway. Otherwise it falls back to `internal: true` with a warning.

**Alternative:** `internal: true` only. Rejected: no models, no package installs, no published port.

**Alternative:** a host-side proxy. Rejected: the stack would depend on host software and the bridge gateway; a dual-homed container is self-contained.

**Alternative:** gVisor/Kata. Deferred; can be added as a runtime option later.

### Empty allowlist by default

`--isolated` generates an empty Squid allowlist. `init`/`run` warn that the agent cannot reach a model until domains are added. `init --allow <domain>` adds entries; on an existing project it updates only the allowlist. The allowlist and generated Squid config live in `.sandbox-code/`; the container mounts `.sandbox-code` read-only.

**Alternative:** seed provider/package domains. Rejected by the user: explicit allowlisting is the point of the profile.

### Project-local egress files with a read-only metadata mount

The allowlist and `squid.conf` live in `.sandbox-code` for visibility and convenience. The `opencode` service mounts `.sandbox-code` read-only at `/workspace/.sandbox-code`, so the agent can read the list and config but cannot modify them, the Compose file, `entrypoint.sh`, `sandbox-init.sh`, or `.env`. The host-side `init --allow` workflow remains authoritative.

**Alternative:** keep the allowlist outside the workspace. Rejected by the user: the list should live with the project.
**Alternative:** rely on Unix ownership or permissions. Rejected: the agent has passwordless sudo, and the Compose/init files are writable, so permissions alone are not a boundary.
**Alternative:** no read-only mount. Rejected: an agent could widen its own egress and alter the stack.

Trade-off: read access remains. The agent can read `.env`, but it already receives those values in its environment. The mount protects writes, not confidentiality. A container with `CAP_SYS_ADMIN` could remount; the default Docker capabilities do not grant it. The init script cannot write into `.sandbox-code`; use `/workspace` or the project data directory.

### Per-project data, shared config

Each project gets `~/.config/sandbox-code/opencode-data/projects/<hash>` mounted at `/home/ubuntu/.local/share/opencode`. The shared config is mounted at `/home/ubuntu/.config/opencode`, read-write by default and read-only with `--config-ro` or `--isolated`. This keeps sessions isolated while avoiding per-project config duplication.

**Alternative:** shared global data. Rejected: concurrent servers on one SQLite database are unsafe.

**Alternative:** per-project config. Deferred; the read-only shared config covers the isolation goal.

### Unsupervised permissions

The seeded `config/opencode.jsonc` allows `.env`/`.env.*` reads and denies `question`. OpenCode's default policy already allows other tools, so this removes the common stalls without granting broader access.

**Alternative:** leave defaults. Rejected: `.env` reads and questions would wait for a client.

### Bake OpenSpec into the image

The Dockerfile installs `@opencode/cli` and `@fission-ai/openspec` at build-arg versions. `--openspec` only runs `openspec init --tools opencode` once per project. This removes the runtime network install and makes the CLI available offline.

**Alternative:** runtime `npm install -g`. Rejected: slower, network-dependent, and already replaced by the image.

### Secrets in `.env`, API keys refreshed on run

`init` generates/preserves the password and writes `.env` with mode 0600. New projects default to the known value `sandbox-code`; `init`, `run`, and `status` warn while it is in use. `run` refreshes API-key entries from the current shell while preserving password/port/bind. This keeps the local file authoritative and avoids stale keys.

**Alternative:** a central env file. Rejected: the project-local Compose file should own its environment; the file is gitignored.

### Remove the old command tree and host firewall

`project`, `host network`, `sandbox-run.sh`, `sandbox-cmd`, `run --bash`, `--new-session`, and the generated nft/iptables scripts are removed. The new isolation model does not depend on host firewall tooling, which also removes the macOS limitation.

**Alternative:** keep the old commands for interactive use. Rejected: the repository focuses on the server; carrying two lifecycles creates drift.

## Risks / Trade-offs

- **Host-side Compose edits** → The Compose file is trusted input; the container mounts `.sandbox-code` read-only, so the agent cannot modify it. No checksum guard is needed for in-container edits. Review host-side edits before restarting an unsupervised agent.
- **Read access to `.sandbox-code`** → The agent can read the allowlist and `.env`; the mount protects writes, not confidentiality. Keep secrets that must not be read outside the workspace.
- **Init scripts writing `.sandbox-code`** → The read-only mount blocks such writes. Init scripts must write project files under `/workspace` or the OpenCode data directory instead.
- **Empty allowlist blocks the agent** → `init`/`run` warn; the Squid log shows denied domains; `--allow` updates the list.
- **DNS is not filtered** → The internal network blocks traffic but DNS resolution may still leave the sandbox. Documented as a limitation; an optional dnsmasq sidecar can be added later.
- **Docker gateway mode unsupported** → Fallback to `internal: true` leaves the bridge gateway reachable from host services. `init` warns.
- **Compose recreation loses init-installed packages** → Changing the Compose configuration recreates the container; the init hash marker may cause the install to be skipped. Mitigation: `clean`/`init` flow or a documented `--reinstall` step in implementation; the design keeps the marker in per-project data.
- **Port-forwarder is a single inbound path** → Health-checked startup; restart policy documented. The OpenCode server itself remains internal-only.
- **Plain HTTP on LAN** → Password-protected but interceptable. The docs recommend `--bind 127.0.0.1` with an SSH tunnel or a Tailscale address for remote use.
- **Host client version skew** → `version`/`status` report the image version; the docs recommend matching the host client.
- **Squid config/image issues** → `build` pulls the proxy image and validates Compose; proxy logs are available via `logs --service egress-proxy`.
- **`opencode run --server` from a host-only cwd** → Known OpenCode issue; the bare TUI works and is the documented client path.

## Migration Plan

1. Stop and remove the old container for each project (`docker rm -f sandbox-code-<folder>`), or use the new `clean` after initializing.
2. Run `sandbox-code init` with the desired flags to generate `.sandbox-code/{docker-compose.yml,.env,entrypoint.sh,sandbox-init.sh}` and, for isolated projects, the local `allowlist.txt` and `squid.conf`.
3. Run `sandbox-code build` to build the image and pull auxiliary images.
4. Run `sandbox-code run` and connect with the printed URL/password.
5. Existing global config is preserved; if it already exists, the new permission rules must be added manually (or the config reset).
6. For isolated projects, re-add domains with `sandbox-code init --allow <domain>`; the new list lives in `.sandbox-code`. `clean` removes the legacy `~/.config/sandbox-code/serve/<hash>` directory.
7. Roll back by reverting the repository; no project data migration is required. Old generated files remain harmless until removed.

## Open Questions

None that affect the specs, approach, or task breakdown. DNS filtering, gVisor, and a local-model sidecar are deferred enhancements.
