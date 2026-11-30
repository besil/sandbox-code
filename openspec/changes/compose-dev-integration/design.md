# Design

## Context

`sandbox-code` currently runs as a standalone Compose stack generated in
`.sandbox-code/docker-compose.yml`. It has no knowledge of the host project's
development services. The host project, in turn, already has a Compose file
with Postgres, RabbitMQ, a web application, and workers.

The change adds an integrated mode: the host project includes the sandbox
fragment, the OpenCode service joins the project network, and a restricted
control service lets the agent restart, recreate, and rebuild host services.
There is no language-specific assumption; Postgres and RabbitMQ are examples,
not requirements.

## Goals / Non-Goals

**Goals:**

- Make `.sandbox-code/docker-compose.yml` includable by a host Compose project.
- Give the agent the project network, source, and environment.
- Let the agent inspect the database, broker, web API, and other network
  services with generic clients.
- Let the agent restart, recreate, and rebuild services through a narrow,
  authenticated control API.
- Keep the raw Docker socket out of the OpenCode container.
- Keep standalone mode working for projects without a host Compose file.

**Non-Goals:**

- A `sandbox-code dev` command group. Host lifecycle is plain Docker Compose.
- Arbitrary Docker API access, `exec` into other containers, `down -v`, volume
  deletion, or host mounts through the control service.
- Language-specific toolchains or project images. Clients are installed by
  `sandbox-init.sh`.
- Proxy egress integration with the host project network. Proxy egress modes
  remain standalone.
- Automatic modification of the host Compose file. `init` prints the include
  snippet; the user applies it.

## Decisions

### Compose include with fragment mode

`init` detects `docker-compose.yml` or `compose.yaml` in the project root. If
found and `--standalone` is not supplied, it writes a fragment without the
top-level `name`. `--fragment` forces fragment mode; `--standalone` forces the
current standalone output. The user adds:

```yaml
include:
  - path: .sandbox-code/docker-compose.yml
```

**Alternative:** multiple `-f` files. Rejected: the host Compose file would not
be self-contained and the include relationship would not be declarative.

**Alternative:** `extends`. Rejected: it does not compose top-level networks,
volumes, and services as cleanly as `include`.

### Control service on by default, opt-out

Integrated mode generates `sandbox-control` unless `--no-control` is supplied.
The agent gets `SANDBOX_CONTROL_URL` and `SANDBOX_CONTROL_TOKEN`. The control
service is the only container with the Docker socket.

**Alternative:** host-side `sandbox-code restart` only. Rejected by the user:
the agent should be autonomous.

**Alternative:** raw Docker socket in `opencode`. Rejected: it removes the
sandbox boundary and allows arbitrary host control.

### Separate internal control network

`opencode` joins the host project's default network and an internal
`sandbox-control` network. `sandbox-control` joins only the internal control
network. The control service does not publish host ports. This keeps the
control API away from the web app and other project services.

**Alternative:** control service on the project network. Rejected: every
project service could reach the control API; token auth would be the only
barrier.

### Fixed control API with allowlisted actions

The control API exposes:

- `GET /services`
- `GET /logs/{service}?tail=N`
- `POST /restart/{service}`
- `POST /recreate/{service}`
- `POST /rebuild/{service}`

`opencode` and `sandbox-control` are excluded. Service names are validated
against `docker compose config --services`. Commands are fixed argument arrays,
never shell strings. `down`, `rm`, volume deletion, `exec`, and arbitrary
Docker commands are rejected.

**Alternative:** a generic Docker socket proxy. Rejected for the MVP: it is
broader than needed and harder to constrain to project services.

### Recreate vs rebuild

`recreate` runs `up -d --force-recreate <service>` using the current image.
`rebuild` runs `up -d --build <service>` and is rejected when the service has no
`build` section. This distinguishes “restart the process” from “rebuild the
image after a Dockerfile or dependency change.”

**Alternative:** always rebuild. Rejected: slow and surprising for a simple
code change.

### Host-side lifecycle stays Docker Compose

There is no `sandbox-code dev` command. The host uses:

```bash
docker compose up -d
docker compose restart web
docker compose logs -f web
docker compose down
```

Standalone `sandbox-code run/stop/logs/status` remain for projects without a
host Compose file. Integrated mode uses the host project's Compose lifecycle.

**Alternative:** `sandbox-code dev` wrapper. Rejected by the user: unnecessary
abstraction.

### Token generation and project identity

`init` generates `SANDBOX_CONTROL_TOKEN` into `.sandbox-code/.env` (0600). Both
`opencode` and `sandbox-control` receive it through the environment. The
control service runs `docker compose -f /workspace/docker-compose.yml` from
`/workspace`; the host compose must use the default project name or set `name:`
/ `COMPOSE_PROJECT_NAME` so the controller targets the same stack.

### Control service implementation

A small service in the `sandbox-code` repository (`control/`) with:

- a Dockerfile based on an image that provides Docker CLI + Compose plugin;
- a Python standard-library HTTP server (no third-party dependencies);
- fixed command arrays, timeouts, bounded output, constant-time token check;
- a read-only mount of the host project root for the Compose file and env files.

The fragment builds the control image from the `sandbox-code` repository and
tags it locally. The exact base image and CLI installation are implementation
details verified by the build task.

### Generic toolchain

The integration does not assume Python, Node, Java, or any runtime. The agent
installs clients in `.sandbox-code/sandbox-init.sh`:

```bash
apt-get update
apt-get install -y --no-install-recommends postgresql-client amqp-tools
```

Project-specific runtimes or images are a separate concern and are not part of
this change.

## Risks / Trade-offs

- **Docker socket in the control service is root-equivalent** → The control
  service is the trusted boundary. Keep the API minimal, validate service
  names, use fixed commands, and never expose the socket to `opencode`.
- **Token readable by the agent** → The token is scoped to the control API and
  the agent already has source and dev credentials. Rotate it if needed.
- **Wrong Compose project name** → The controller may target a different stack.
  Document `name:` / `COMPOSE_PROJECT_NAME`; validate with `docker compose ps`
  during integration testing.
- **Auto-detection can surprise** → `--standalone` forces the existing behavior;
  `--fragment` forces fragment mode.
- **Rebuild can execute Dockerfiles** → The project source is trusted input;
  rebuild is limited to services with a `build` section.
- **Service restarts can disrupt stateful services** → Use dev-only database and
  broker credentials; exclude sandbox services from control.
- **Compose `include` requires v2.20+** → Document the minimum version.
- **Proxy egress modes do not share the host network** → Reject the
  combination.
- **Control service image drift** → Build it from the sandbox-code repository
  and validate the Compose CLI during integration tests.
- **Logs may contain secrets** → The agent already has access to the dev
  environment; logs are bounded and read-only.

## Migration Plan

1. Existing standalone projects continue to work; `init --force --standalone`
   preserves the old output.
2. For an integrated project, run `init --fragment` (or let auto-detection
   choose it) and add the `include` snippet to the host Compose file.
3. Add project environment and network overrides to the `opencode` service.
4. Run `docker compose up -d`; verify `opencode` and `sandbox-control` start.
5. Use the control API to restart/recreate a non-hot-reload service and verify
   logs and service discovery.
6. Roll back by removing the `include` and the `.sandbox-code` fragment;
   standalone mode remains available.

## Open Questions

These are deferred and do not change the specs or task breakdown:

- Add `exec` into a service in a later change.
- Add start/stop of an individual service.
- Add a shared read-only log volume instead of control API log tails.
- Add a configurable service allowlist/denylist for stateful services.
- Add token rotation tooling.
- Support a project-specific sandbox image for toolchain parity.
