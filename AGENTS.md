# AGENTS.md

## Repo overview

Dockerised OpenCode sandbox. Each project gets a generated Docker Compose stack
that runs `opencode serve` with the project at `/workspace`. Clients connect
remotely with the printed URL and password, or use `run` to attach the
in-container TUI. This repo does not manage external clients or pairing.

There is no build/lint pipeline. Tests use Python's stdlib `unittest`.

## Repo layout

```
sandbox-code              # bash exec wrapper
sandbox-code.py           # thin Python entrypoint -> sandboxcode.cli
sandboxcode/              # implementation (stdlib only)
  cli.py                  # argparse command surface and dispatch
  init_cmd.py             # `init`: resolve options and write project files
  compose.py              # Compose YAML, entrypoint, egress stack rendering
  runtime.py              # build/run/stop/logs/status/clean/reset/version
  helpers.py              # paths, env files, ports, Docker, health, allowlist
  constants.py            # paths, defaults, API key names
tests/                    # unittest suites (helpers, init, isolated, runtime)
config/                   # seeded OpenCode config + egress templates
  opencode.jsonc          # models, OpenSpec plugin, unsupervised permissions
  cli.json
  firewall/               # legacy Linux firewall config (not used by runtime)
templates/
  sandbox-init.sh         # project init template, copied by `init` by default
openspec/                 # OpenSpec specs and changes
```

## Architecture

```
sandbox-code -> sandbox-code.py -> sandboxcode.cli
  init  -> .sandbox-code/{docker-compose.yml,.env,entrypoint.sh}
  build -> docker compose build / pull / config -q
  run        -> up -d --wait + /api/info poll + exec -it opencode TUI
  run server -> up -d --wait + /api/info poll + details + logs -f
```

- `init` resolves the project root and writes a **local** Compose stack. The
  Compose file is trusted input; it controls host mounts and network isolation.
- `init` selects **fragment mode** automatically when a root
  `docker-compose.yml`/`.yaml` or `compose.yaml`/`.yml` exists: the generated
  file omits the top-level `name`, joins the host project's `default` network,
  and is included by the host project with `include:`. `--standalone` forces
  the old output; `--fragment` forces a fragment. Override files and
  subdirectories do not trigger detection. `init` never edits the host Compose
  file; it prints the snippet.
- Fragment mode gives the agent the project network, the shared source at
  `/workspace`, and the project environment. It deliberately adds **no service
  lifecycle control**: no Docker socket, no control API, no token. Restarts,
  rebuilds, and logs are host-side `docker compose` actions performed by the
  human.
- `run`/`stop`/`logs`/`status` detect fragment mode and operate on the host
  project (`docker compose -f <host>`); `stop` targets only `opencode`, leaving
  app services running. `run` warns when a standalone project has gained a root
  host Compose file, because `init --force` would convert it.
- `run` starts the stack detached, waits for health, then attaches the
  in-container TUI with `docker compose exec -it ... opencode --server
  http://127.0.0.1:4096`. The TUI is a client of the same server, so the host
  needs only Docker. It requires an interactive TTY and stops the stack when
  the TUI exits.
- `run server` starts the same stack, waits for health, prints connection
  details, then follows logs. `-d` returns after startup; Ctrl-C stops the
  stack. It is not `docker compose run` (one-off containers do not publish
  ports or persist as a server).
- The server always runs as `opencode serve --hostname 0.0.0.0 --port 4096`
  inside the container.
- The project is mounted at `/workspace`. Do not add host-path mirroring: a
  host TUI connecting bare falls back to `/workspace`, which is the supported
  client path.

## Commands

| Command | Notes |
|---|---|
| `init` | Generates project files; refuses overwrite without `--force` |
| `build` | Image build, auxiliary image pulls, Compose validation; no start. Fragment mode builds only `opencode` |
| `run` | Attach the in-container TUI (default); requires a TTY; stops the stack on exit; `--timeout`. Fragment mode starts the host project but stops only the sandbox on exit |
| `run server` | Start, wait for health, print details, follow logs; `-d`/`--detach` returns after startup; `--timeout` |
| `stop` | `docker compose stop`; `--down` removes containers. Fragment mode targets only `opencode` |
| `logs` | `-f`, `--tail`, `--service`; fragment mode defaults to `opencode` |
| `status` | Compose state, `/api/info` health, URL, password, egress list size |
| `features` | Enabled project features: mode, SSH, GitHub, no-git, hardening, egress mode, init script, OpenSpec, egress list |
| `clean` | Remove stack + generated files; keeps `sandbox-init.sh`; `--purge-data` |
| `reset` | Remove `~/.sandbox-code`; requires `--yes` in non-interactive use |
| `version` | Runs `opencode --version` and `openspec --version` in the image |

No subcommand means `run`, which attaches the TUI. There is deliberately no
`pair`, `connect`, `project`, or `host` command.

## Generated project files

```
.sandbox-code/
  docker-compose.yml   # standalone stack, or includable fragment in integrated mode
  .env                 # 0600: password, bind, port, mode flags
  entrypoint.sh        # init script + openspec init + exec opencode serve
  sandbox-init.sh      # created from the template by default; --no-init skips it
  allowlist.txt        # allowlist mode domains
  denylist.txt         # denylist mode domains
  squid.conf           # generated Squid config for the active proxy mode
```

Host state:

```
~/.sandbox-code/
  config/opencode.env              # global API keys (0600)
  opencode/config/                 # shared OpenCode config, seeded once
  opencode/data/projects/<hash>/   # per-project sessions/credentials/markers
  gitmirror/                       # disposable --no-git repos
```

## Default vs proxy networking

Default (`--egress direct`): one service on the bridge network, published as
`${SANDBOX_BIND}:${SANDBOX_PORT}:4096`; bind defaults to `0.0.0.0`, port 4096.
The CLI warns about plain HTTP and LAN exposure.

`--egress allowlist` or `--egress denylist`: three services.

- `opencode` on an `internal: true` network, no published ports.
- `egress-proxy` (`ubuntu/squid`) dual-homed; the only outbound path.
  `.sandbox-code/allowlist.txt` or `.sandbox-code/denylist.txt` holds the
  active list, and `init --allow`/`--deny` adds entries. Allowlist mode is
  **empty by default** and blocks all egress until populated; denylist mode is
  empty by default and allows all egress. `.sandbox-code` is mounted read-only
  in the container, so the agent can read but not edit the list.
- `port-forward` (`alpine/socat`) dual-homed; publishes the host port and
  forwards to `opencode:4096`.
- `gateway_mode_ipv4: isolated` is used on Docker 29+; otherwise `init` warns
  and falls back to `internal: true`.
- `--hardened` implies read-only config and default resource limits (8g / 4
  CPUs / 2048 PIDs), and rejects `--ssh`/`--github`.

`internal: true` alone is not used: it blocks model APIs and package installs,
and published ports do not work on an internal-only network. The dual-homed
proxy and forwarder are required.

## Image

- `Dockerfile` takes `OPENCODE_VERSION` and `OPENSPEC_VERSION` build args and
  installs both CLIs globally.
- There is no runtime OpenSpec npm install. `init --openspec` only adds a
  one-time `openspec init --tools opencode --scope project --no-animation`.
- `config/opencode.jsonc` allows `*.env`/`*.env.*` reads and denies `question`
  so unsupervised agents do not block waiting for a client.

## Python rules

- **Stdlib only.** No pip, poetry, uv, or external packages.
- `sandbox-code.py` is a thin entrypoint; implementation lives in
  `sandboxcode/`. Keep imports explicit and avoid circular imports.
- Use `pathlib.Path` for paths, `subprocess.run` for Docker/Compose, and
  `urllib.request` for health checks.
- Tests: `python3 -m unittest discover tests`. Add tests under `tests/` for new
  helper/compose/runtime behavior. Mock Docker calls; tests must not require a
  running daemon.

## Gotchas

- **Compose trust:** `.sandbox-code/` is mounted read-only inside the
  container. The agent can read the Compose file, egress lists, Squid config,
  init script, and `.env`, but cannot modify them. Host-side edits remain
  trusted input; review them before restarting an unsupervised agent. There is
  no checksum guard; the read-only mount is the in-container boundary.
- **Fragment detection:** fragment mode is chosen by a root host Compose file
  (`docker-compose.yml`/`.yaml`, `compose.yaml`/`.yml`). Override files and
  subdirectories do not count. `init` never edits the host file; it prints the
  `include:` snippet. `--standalone` forces the old output. Converting a running
  standalone project is refused until `sandbox-code stop --down`.
- **No service control:** fragment mode gives the agent the project network,
  shared source, and environment. It intentionally does **not** mount
  `/var/run/docker.sock`, expose a control API, or provide tokens. Restarts,
  rebuilds, and logs are host-side `docker compose` actions performed by the
  human. Do not add a Docker socket to `opencode` to "make the agent
  autonomous"; that removes the sandbox boundary.
- **Compose include:** fragment mode requires Compose v2.20+ and cannot be
  combined with proxy egress modes (`--egress allowlist|denylist`).
- **Egress list read access:** the agent can read
  `.sandbox-code/allowlist.txt`/`denylist.txt` and `.env`; the read-only mount
  protects writes, not confidentiality. Keep secrets that must not be read
  outside the workspace.
- **Host TUI:** connect with `opencode --server URL` **without a directory
  argument**. The client sends its host cwd; the container cannot resolve it
  and the TUI falls back to `/workspace`. Passing a host-only directory can
  fail (OpenCode #47665); `opencode run --server` from a host-only cwd fails
  with 500 (#52394).
- **In-container TUI:** `run` uses `docker compose exec -it` to run
  `opencode --server http://127.0.0.1:4096` in the running `opencode` container.
  It requires an interactive TTY on stdin and stdout, uses the configured
  model/agents, and stops the stack when the TUI exits. The host needs only
  Docker. `run server` and `run server -d` do not require a TTY. With
  `--hardened`, the read-only config mount may block TUI settings writes;
  sessions still work.
- **Empty allowlist:** allowlist projects cannot reach a model until
  `init --allow` adds the provider domain. Warnings appear in `init` and `run`.
- **Denylist weakness:** denylist mode blocks only listed domains; everything
  else remains reachable. Document it as a policy filter, not isolation.
- **Global API keys:** provider keys live in
  `~/.sandbox-code/config/opencode.env` (0600), not in project `.env`.
  `init` seeds it; `run` refreshes keys present in the host environment and
  preserves keys already in the file. Project `.env` keys are migrated once.
- **Default password:** new projects use `sandbox-code`. `init`, `run`, and
  `status` warn while it is in use; change it with `init --force --password
  <secret>`.
- **Gateway fallback:** without Docker 29+, the internal bridge gateway is
  reachable. This is warned at `init`; do not claim full host isolation.
- **DNS:** the proxy networks block traffic but do not filter DNS. A DNS
  sidecar is a future enhancement.
- **Init markers:** keyed by workspace + init-script path; the entrypoint
  re-runs when the script content changes. `clean` removes generated files but
  keeps `sandbox-init.sh` and (unless `--purge-data`) the project data.
- **Init template:** `init` copies `templates/sandbox-init.sh` to
  `.sandbox-code/sandbox-init.sh` by default. The template is fully commented.
  `--no-init` suppresses creation/execution; an existing script is preserved;
  `--init-template` is a compatibility alias.
- **Config seeding:** `~/.sandbox-code/opencode/config/` is copied once.
  Existing users do not receive new permission rules automatically.
- **Ports:** `init` rejects a port already in use. Two projects need distinct
  ports.
- **No host firewall:** the legacy nft/iptables scripts are not part of the
  runtime. Isolation is the internal network + Squid, not a host firewall.
- **macOS/Linux paths:** generated Compose uses absolute config/data paths and
  a relative `..:/workspace` mount. Re-init if the project or repo moves.
- **OpenSpec:** the repo uses OpenSpec. Planning artifacts live under
  `openspec/changes/`; apply a change before editing code. Archive after
  verification updates the main specs.

## Security

- The server is plain HTTP. The password protects the API but traffic can be
  intercepted; prefer loopback + SSH tunnel or a Tailscale address.
- `run` still starts and publishes the server as configured; the
  default-password and LAN warnings apply. Use `--bind 127.0.0.1` for TUI-only
  projects.
- `--ssh`/`--github` expose host credentials; do not use them for unsupervised
  runs on untrusted input.
- API keys in the container are readable by the agent. Use scoped keys.
- Docker is not a kernel-hard boundary. For hostile code, use a VM or
  gVisor/Kata.
