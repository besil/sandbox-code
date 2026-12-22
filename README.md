# sandbox-code

Dockerised OpenCode sandbox for a single project. Each project gets its own Docker Compose stack, the project is mounted at `/workspace`, and OpenCode listens on port 4096. `run` attaches the OpenCode TUI inside the sandbox by default; `run server` exposes the printed URL and password for external clients. No host OpenCode install is required for the TUI.

This repository intentionally does **not** manage external clients: there is no pairing command, QR code, or mobile-specific workflow. The sandbox and the OpenCode runtime are the product; `run` attaches a TUI client inside the sandbox rather than managing a host client.

## Requirements

- Docker with the Compose plugin.
- Docker 29+ for the proxy modes' hardened gateway mode. Older daemons work with a warning and a weaker network boundary.
- A client: the in-container TUI (`run`), a web browser, or an OpenCode client on the machine you connect from.

## Quick start

```bash
cd ~/Developer/myapp

sandbox-code init
sandbox-code build            # optional; run builds on first use
sandbox-code run              # attaches the in-container TUI; stops on exit
sandbox-code run server       # or run the server: prints details, follows logs
sandbox-code run server -d    # or start the server in the background
```

`run` starts the stack, waits for `/api/info`, and attaches the OpenCode TUI inside the `opencode` container. The TUI connects to the sandbox server over loopback, so the host needs only Docker. It requires an interactive terminal on stdin and stdout, and it stops the stack when the TUI exits. Use `--bind 127.0.0.1` for TUI-only projects so the server is not published on the LAN.

`run server` starts the same stack, waits for health, prints the connection details, and follows the Compose logs. Press Ctrl-C to stop the server. `run server -d` starts it in the background and returns immediately. Use `run server` from scripts, CI, or a non-interactive terminal.

The default password is `sandbox-code`; pass `--password <secret>` to `init` to change it.

`run server` output:

```
Server:    http://127.0.0.1:4096
           http://192.168.1.20:4096
Password:  sandbox-code
Client:    OPENCODE_PASSWORD=sandbox-code opencode --server http://127.0.0.1:4096
Web UI:    http://127.0.0.1:4096
Logs:      streaming (Ctrl-C stops the server)
Stop:      sandbox-code stop
```

Connect from the host:

```bash
OPENCODE_PASSWORD=<password> opencode --server http://127.0.0.1:4096
```

Or open the web UI in a browser and authenticate with the password.

## API keys

Provider API keys are stored once per host:

```
~/.sandbox-code/config/opencode.env
```

Mode `0600`, one `KEY=VALUE` per line:

```dotenv
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
DEEPSEEK_API_KEY=...
OPENROUTER_API_KEY=...
```

- `sandbox-code init` creates and seeds it from the host environment.
- `sandbox-code run` refreshes keys that are present in the host environment.
- Keys already in the file but absent from the shell are preserved.
- Every generated Compose file includes it after `.sandbox-code/.env`, so the global value wins on duplicates.
- Project `.env` contains no provider API keys.
- Existing project keys are migrated once on the next `init`/`run`.

Existing projects generated before this behavior need:

```bash
sandbox-code init --force
```

to regenerate the Compose file with the global `env_file` entry.

## Commands

| Command | Description |
|---|---|
| `init` | Generate `.sandbox-code/docker-compose.yml`, `.env`, and `entrypoint.sh` |
| `build` | Build the image, pull proxy-mode images, validate the Compose file |
| `run` | Start the stack, wait for health, and attach the in-container TUI (default command); requires an interactive terminal |
| `run server` | Start the stack, wait for health, print connection details, and follow logs; `-d`/`--detach` returns after startup |
| `stop` | Stop the stack; `--down` removes the containers |
| `logs` | Stream logs; `-f` follows, `--tail N`, `--service NAME` |
| `status` | Show container state, health, URLs, password, egress list size |
| `features` | Show enabled project features (SSH, GitHub, no-git, hardening, egress mode, init, OpenSpec) |
| `clean` | Remove the stack and generated files; keeps `sandbox-init.sh` |
| `reset` | Delete `~/.sandbox-code` (config, OpenCode config/data, mirrors, global env) |
| `version` | Print the image's OpenCode and OpenSpec versions |

`sandbox-code` with no subcommand behaves as `run`, so it attaches the TUI. `sandbox-code pair` is not a command.

## Inspecting features

`features` prints the project configuration without starting or stopping the
stack:

```bash
sandbox-code features -w ~/Developer/myapp
```

```text
Project:     /Users/besil/Developer/myapp
Container:   sandbox-code-myapp-1a2b3c4d
Image:       sandbox-code:latest
Bind:        0.0.0.0:4096

SSH:         disabled
GitHub:      disabled
No-git:      enabled
Hardened:    disabled
Egress:      direct
Init:        enabled  (…/.sandbox-code/sandbox-init.sh)
OpenSpec:    disabled
Egress list: none (direct)

Data:        ~/.sandbox-code/opencode/data/projects/1a2b3c4d
Config:      ~/.sandbox-code/opencode/config
```

With a proxy egress mode, `Egress list` shows the count and path, for example:

```text
Egress:      allowlist
Egress list: 2 domains (…/.sandbox-code/allowlist.txt)
```

It works while the stack is stopped and does not require a Docker daemon.

## `init`

`init` must be run in a project directory (or with `-w PATH`). It refuses `/`, `$HOME`, and ancestors of `$HOME` unless `--force` is supplied.

| Option | Description |
|---|---|
| `-w, --workspace PATH` | Project directory (default: current directory) |
| `--force` | Overwrite generated files and allow a refused project root |
| `--fragment` | Force fragment mode (includable by a host Compose project) |
| `--standalone` | Force standalone mode even when a root host Compose file exists |
| `--port N` | Host port (default: 4096) |
| `--bind ADDR` | `0.0.0.0` (default), `127.0.0.1`, `lan`, `tailscale`, or an IPv4 address |
| `--password VALUE` | Fixed server password (default: `sandbox-code`) |
| `--egress MODE` | Egress policy: `direct` (default), `allowlist`, or `denylist` |
| `--allow DOMAIN` | Add an allowlist domain (repeatable; `--egress allowlist` only) |
| `--deny DOMAIN` | Add a denylist domain (repeatable; `--egress denylist` only) |
| `--hardened` | Read-only config, resource limits, no SSH/GitHub, isolated gateway mode |
| `--ssh` | Mount `~/.ssh` read-only. **SECURITY: exposes private keys** |
| `--github` | Mount `~/.ssh` read-only and `~/.config/gh` writable. **SECURITY: exposes GitHub credentials** |
| `--openspec` | Run `openspec init --tools opencode` once on first start |
| `--no-git` | Hide the real `.git` behind a disposable repository |
| `--no-init` | Do not create or run `.sandbox-code/sandbox-init.sh` |
| `--init-template` | Compatibility flag; `init` creates the script automatically |
| `--config-ro` | Mount the shared config read-only (implied by `--hardened`) |
| `--data-dir PATH` | Per-project OpenCode data directory |
| `--config-dir PATH` | Shared OpenCode config directory |
| `--memory SIZE` | Container memory limit |
| `--cpus N` | Container CPU limit |
| `--pids-limit N` | Container PID limit |
| `--image TAG` | Sandbox image tag (default: `sandbox-code:latest`) |
| `--opencode-version V` | OpenCode version baked into the image |
| `--openspec-version V` | OpenSpec version baked into the image |

Behavior:

- Generated files are refused if they already exist unless `--force` is used.
- `init` selects **fragment mode automatically** when a root
  `docker-compose.yml`, `docker-compose.yaml`, `compose.yaml`, or `compose.yml`
  exists. A project with no root host Compose file stays standalone. Override
  files and Compose files in subdirectories do not trigger fragment mode.
  Use `--standalone` to force the standalone output.
- `init` never modifies an existing host Compose file; it prints the `include`
  snippet to add. Fragment mode rejects `--egress allowlist|denylist`.
- Converting a running standalone project to fragment mode is refused until
  `sandbox-code stop --down` has run.
- `init` copies `templates/sandbox-init.sh` to `.sandbox-code/sandbox-init.sh` by default. The template is fully commented, so it does nothing until you uncomment a section. `--no-init` skips creating/running it; an existing script is never overwritten.
- The password, port, and bind from an existing `.env` are preserved on `--force` unless overridden.
- New projects default to the password `sandbox-code`; `init` warns while the default is in use.
- `init --allow <domain>` or `init --deny <domain>` on an existing project updates **only** the active egress list; the Compose and environment files are untouched.
- The default bind is `0.0.0.0` and `init`/`run` warn that the server is reachable on the LAN over plain HTTP.
- `--hardened` is mutually exclusive with `--ssh`/`--github`.
- Changing `--egress` mode requires `--force`; `--allow` and `--deny` are mutually exclusive.

## Generated files

All generated project files live in `.sandbox-code/`:

| File | Purpose |
|---|---|
| `docker-compose.yml` | The full stack, or an includable fragment when a root host Compose file exists |
| `.env` | Password, bind, port, mode flags (mode 0600) |
| `entrypoint.sh` | Runs the init script and OpenSpec setup, then `opencode serve` |
| `sandbox-init.sh` | Created from the template by default; edit it for project dependencies |
| `allowlist.txt` | Allowlist mode: allowed domains (created with `--egress allowlist`) |
| `denylist.txt` | Denylist mode: blocked domains (created with `--egress denylist`) |
| `squid.conf` | Generated Squid config for the active proxy mode |

`init` adds `.sandbox-code/*` and `!.sandbox-code/sandbox-init.sh` to `.gitignore`.

Generated Compose project and container names use lowercase letters, digits,
hyphens, and underscores. Dots, spaces, Unicode, and other unsupported
characters become hyphens, leading and trailing separators are removed, and the
descriptive part is capped at 48 characters. The full-path hash remains in the
name for uniqueness and is used alone when no descriptive characters remain.
For example, a folder named `foo.bar` gets a Compose project name such as
`sandbox-code-foo-bar-16d7e5a7`.

Projects initialized with an older version whose generated identifier contains
unsupported characters must be recreated: remove the generated
`.sandbox-code` files, preserve any customized `sandbox-init.sh`, and run
`init` again. Existing generated stacks are not migrated.

Proxy egress modes keep their list in `.sandbox-code/allowlist.txt` or
`.sandbox-code/denylist.txt` and generate `.sandbox-code/squid.conf`. The whole
`.sandbox-code` directory is mounted read-only inside the container, so the
agent can read these files but cannot change them. The host remains
authoritative: edit them on the host and restart the proxy to reload Squid.

## Runtime

The Compose service runs:

```bash
opencode serve --hostname 0.0.0.0 --port 4096
```

- The project is mounted at `/workspace` and is the server's working directory.
- The shared config is mounted at `/home/ubuntu/.config/opencode`.
- Each project has its own data directory at `/home/ubuntu/.local/share/opencode`, so sessions and credentials are isolated between projects.
- The server password comes from `OPENCODE_PASSWORD`; clients use HTTP Basic auth (user `opencode`).
- A Compose health check polls `/api/info`. `run` and `run server` also poll it from the host so the printed URL is ready.
- `stop` preserves the container and its init-installed packages. `clean` removes the stack but keeps `sandbox-init.sh`; `clean --purge-data` also deletes the project's sessions.

`run` keeps that server and attaches a second process inside the same container:

```bash
docker compose exec -it -w /workspace opencode opencode --server http://127.0.0.1:4096
```

The TUI uses the same `/workspace`, config, per-project data, and password. It is a client of the existing server, not a second server, so the host needs only Docker. The stack stops when the TUI exits.

The entrypoint runs `.sandbox-code/sandbox-init.sh` as root when it exists and its content hash changed. Every project gets this file from the template by default; it is fully commented, so it is a no-op until edited. `--no-init` skips creating/running it. Init failures prevent the server from starting.

### Adding project dependencies

Edit `.sandbox-code/sandbox-init.sh` and uncomment the section you need, or add your own commands. The script runs as root before the server starts. Use `sudo -u ubuntu` for project tooling so the workspace does not get root-owned files:

```bash
sudo -u ubuntu bash -lc 'cd /workspace && npm ci'
```

With `--egress allowlist`, package domains must be allowlisted before the script runs:

```bash
sandbox-code init --allow archive.ubuntu.com \
  --allow security.ubuntu.com \
  --allow deb.nodesource.com \
  --allow registry.npmjs.org
```

`.sandbox-code` is mounted read-only inside the container, so the init script cannot write there; use `/workspace` or the project data directory.

The content-hash marker lives in the project's data directory. If a container is recreated with the same script content, the init step is skipped; remove `<data-dir>/.init-done` (printed by `sandbox-code status`) or change the script to force a re-run.

The seeded OpenCode configuration allows `.env`/`.env.*` reads and denies the `question` tool, so an unsupervised agent does not wait for a client to approve common actions or answer a question.

## Default networking

Without a proxy egress mode (`--egress direct`, the default), the stack is a single service on the default bridge network:

```yaml
ports:
  - "0.0.0.0:4096:4096"
```

This is simple and works for LAN clients, but the container can reach your LAN and the server is plain HTTP. Use `--bind 127.0.0.1` with an SSH tunnel, or bind a Tailscale address, when the network is not trusted.

`run` (the TUI) does not need the published port because the TUI connects over loopback, but the stack still publishes it as configured. For TUI-only projects, initialize with `--bind 127.0.0.1` so the server is not exposed on the LAN.

## Integrated development

If the project already has a root Compose file, `init` generates an **includable
fragment** instead of a standalone stack. Add the `include` block that `init`
prints:

```bash
cd ~/Developer/myapp
sandbox-code init
```

Add to `docker-compose.yml`:

```yaml
include:
  - path: .sandbox-code/docker-compose.yml

services:
  opencode:
    environment:
      DATABASE_URL: postgresql://postgres:dev@postgres:5432/app
      AMQP_URL: amqp://guest:guest@rabbitmq:5672/
      WEB_API_URL: http://web:8080
```

`include` merges the fragment into the same project, so service overrides in the
host file apply to `opencode` (or use an `env_file`).

Start everything with plain Compose:

```bash
docker compose up -d
docker compose logs -f opencode
```

The agent joins the host project's default network, so it reaches services by
Compose name:

```bash
psql "$DATABASE_URL"                 # postgres:5432
curl http://web:8080/health
amqp-tools ...                       # rabbitmq:5672 / rabbitmq:15672
```

Install the clients you need in `.sandbox-code/sandbox-init.sh`
(`postgresql-client`, `amqp-tools`, `curl`, `jq`, or project-specific tools).
The source tree is shared at `/workspace`; services that bind-mount the project
see agent edits immediately. Services that bake sources into an image need you
to rebuild them:

```bash
docker compose up -d --build web
```

The fragment adds **no service-control API and no Docker socket**. The agent can
reach services and edit the shared source, but lifecycle actions stay with you:

```bash
docker compose restart web
docker compose logs -f web
docker compose up -d --build web
```

Security notes:

- The `opencode` container never receives `/var/run/docker.sock`.
- Use dev-only database and broker credentials. The agent can read `.env` and
  the project source.
- `include` requires Compose v2.20+.
- Proxy egress modes cannot be combined with fragment mode.

The host lifecycle is plain Compose (`up`, `down`, `restart`, `logs`, `ps`).
`sandbox-code run`, `stop`, `logs`, and `status` remain available and, in
fragment mode, operate on the host project; `stop` only targets `opencode`,
leaving app services running.

### New project

A blank project starts standalone. Add a root `docker-compose.yml` when the
project needs services, then convert:

```bash
sandbox-code init                  # standalone
# add docker-compose.yml with postgres/rabbitmq/web ...
sandbox-code stop --down
sandbox-code init --force          # auto-detects -> fragment
# add the printed include: block
docker compose up -d
```

Sessions survive the conversion because the data directory is keyed by
workspace path.

## Proxy egress modes

`--egress allowlist` and `--egress denylist` generate three services:

```
host client ──published port──► port-forward (internal + egress)
                                      │
                                      ▼
                                 opencode (internal only)
                                      │
                                      ▼
                                 squid (internal + egress) ──► allowlist or denylist policy
```

- `opencode` is attached only to a network with `internal: true`; it has no default route and no published ports.
- `egress-proxy` (Squid) is dual-homed and is the only egress path.
  - **allowlist**: HTTPS `CONNECT` is allowed only to listed domains; everything else is denied. An empty list blocks all egress.
  - **denylist**: listed domains are denied; everything else is allowed. An empty list allows all egress.
- `port-forward` is dual-homed and publishes the host port, forwarding to `opencode:4096`.
- The internal network uses `gateway_mode_ipv4: isolated` on Docker 29+ so the container cannot reach host services through the bridge gateway. Older daemons fall back to `internal: true` and `init` warns.

Allowlist mode starts **empty**. Until you add a domain, the agent cannot reach a model:

```bash
sandbox-code init --egress allowlist --allow api.example.com
# or edit .sandbox-code/allowlist.txt
```

Denylist mode starts empty as well, which allows all egress. Add the domains to block:

```bash
sandbox-code init --egress denylist --deny bad.example.com
# or edit .sandbox-code/denylist.txt
```

Denylist mode is **weaker** than allowlist mode: any unlisted destination remains reachable. Use it as a policy filter, not as isolation.

Package installs run through the proxy too. If your init script needs apt or npm, add the relevant registries to the allowlist:

```bash
sandbox-code init --allow archive.ubuntu.com \
  --allow security.ubuntu.com \
  --allow registry.npmjs.org
```

Denied requests are recorded in the proxy's access log. `sandbox-code logs --service egress-proxy` shows proxy container output; the access log is `/var/log/squid/access.log` inside the proxy container.

DNS is not filtered by the default profile. The internal network blocks traffic, but name resolution may still leave the sandbox. A DNS-filtering sidecar is a deliberate future enhancement.

## Clients

The sandbox does not pair or manage external clients. Use `run` for the built-in TUI, or `run server` for the printed URL and password.

### No host OpenCode installed

```bash
sandbox-code run
```

This starts the stack and attaches the OpenCode TUI inside the sandbox. The host only needs Docker. The TUI connects to the sandbox server over loopback with the configured password; it is a client, not a second server.

`run` requires an interactive terminal on stdin and stdout. The stack stops when the TUI exits. For TUI-only projects, initialize with `--bind 127.0.0.1` so the server is not exposed on the LAN.

### Host terminal

```bash
OPENCODE_PASSWORD=<password> opencode --server http://127.0.0.1:4096
```

Run the command **without a directory argument**. The client sends its current host directory to the server; the container cannot resolve it and the TUI falls back to `/workspace`. Passing a directory that exists only on the host is unreliable (OpenCode issue #47665), and `opencode run --server` from a host-only directory fails with a 500 (issue #52394). The bare TUI is the supported path.

Web UI: open `http://<host>:<port>` and sign in with the password.

Mobile/other clients: point them at the same URL and password. Pairing links are intentionally out of scope for this repository.

Keep the host client and the image's OpenCode version reasonably close; `sandbox-code version` reports the image versions.

## OpenSpec

The image installs both `@opencode/cli` and `@fission-ai/openspec`. `init --openspec` adds a one-time `openspec init --tools opencode --scope project --no-animation` step to the entrypoint, keyed by a marker in the project data directory. That creates `openspec/` and the project-scoped agent skills (`.agents/skills/`). The `opencode-2-openspec-plugin` configured in `config/opencode.jsonc` activates once the project contains OpenSpec files.

## Security

- The server is **plain HTTP**. The password protects API access, but traffic on an untrusted network can be intercepted. Prefer `--bind 127.0.0.1` with an SSH tunnel, or a Tailscale address.
- The default password is **`sandbox-code`**. It is a known value, so anyone who can reach the port can control the sandbox. Change it with `--password <secret>` (and re-run `init --force`), especially when binding to `0.0.0.0`.
- `run` still starts the server and publishes it as configured, so the default-password and LAN warnings apply. Use `--bind 127.0.0.1` for TUI-only projects.
- `--ssh` and `--github` deliberately punch holes in the sandbox. Do not combine them with unsupervised runs on untrusted input.
- The proxy egress modes reduce filesystem and network exposure but are not a kernel-hard boundary. For stronger isolation, run Docker inside a Linux VM or use a gVisor/Kata runtime.
- `.sandbox-code/` is **trusted project input** and is mounted read-only inside the container. The agent can read the Compose file, egress lists, Squid config, init script, and `.env`, but cannot modify them. Host-side edits remain trusted input; review them before restarting an unsupervised agent. The mount protects writes, not confidentiality.
- API keys in `~/.sandbox-code/config/opencode.env` and the container are readable by the agent. Use scoped keys and rotate them if a run is compromised.

## Data and reset

| Host path | Holds |
|---|---|
| `~/.sandbox-code/config/opencode.env` | Global API keys (mode 0600) |
| `~/.sandbox-code/opencode/config/` | Shared OpenCode config |
| `~/.sandbox-code/opencode/data/projects/<hash>/` | Per-project sessions, credentials, init markers |
| `<project>/.sandbox-code/` | Generated stack, egress lists, Squid config, init script |
| `~/.sandbox-code/gitmirror/` | Disposable `--no-git` repositories |

`sandbox-code clean` removes the stack and generated project files. `sandbox-code clean --purge-data` also removes the project's sessions. `sandbox-code reset` removes all host-side sandbox-code state.

### Moving from `~/.config/sandbox-code`

Host state now lives in `~/.sandbox-code`. The old path is not read, migrated, or cleaned automatically. Back up anything you need, remove the old directory, and re-initialize each project:

```bash
cp -a ~/.config/sandbox-code ~/sandbox-code-backup   # optional backup
rm -rf ~/.config/sandbox-code
sandbox-code init --force                            # in each project
```

## Migrating from the TUI-based version

The old version generated `.sandbox-code/sandbox-run.sh` and launched an interactive TUI. To migrate:

```bash
docker rm -f sandbox-code-<folder-name>   # old persistent container
sandbox-code init
sandbox-code build
sandbox-code run
```

Existing host state under `~/.config/sandbox-code` is not migrated; move it as described in "Moving from `~/.config/sandbox-code`" above. If `~/.sandbox-code` already exists, the new unsupervised permission rules are not applied automatically; add them manually or run `sandbox-code reset` and re-init.

## Troubleshooting

- **The agent cannot reach a model in allowlist mode** — the allowlist is empty or missing the provider domain. Add it with `sandbox-code init --allow <domain>`, then `sandbox-code run`.
- **Package installs fail during init** — add the package registry domains (`archive.ubuntu.com`, `security.ubuntu.com`, `registry.npmjs.org`, etc.) to the allowlist.
- **`run` or `run server` times out** — inspect `sandbox-code logs`, then `sandbox-code logs --service egress-proxy`. A failed init script also stops the server.
- **API keys are missing in a project** — they should be in `~/.sandbox-code/config/opencode.env`; run `sandbox-code run` to refresh, or add them to that file directly.
- **Port already in use** — re-run `init --force --port <free-port>` or stop the other process.
- **Docker 29+ warning** — the proxy stack falls back to `internal: true`; host services on the bridge gateway may be reachable. Upgrade Docker for `gateway_mode_ipv4: isolated`.
- **Host TUI opens the wrong project** — connect without a directory argument. The client falls back to `/workspace` when the host path is unavailable in the container.
- **Client/server version mismatch** — `sandbox-code version` prints the image versions; upgrade the host client to match.
- **`run` fails without a terminal** — the default mode attaches the TUI and requires an interactive TTY on stdin and stdout. Use `run server` or `run server -d` from scripts and CI.
- **TUI settings fail in `--hardened` mode** — the config mount is read-only; sessions still work.
