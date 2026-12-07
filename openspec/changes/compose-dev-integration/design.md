# Design

## Context

`sandbox-code` currently runs as a standalone Compose stack generated in
`.sandbox-code/docker-compose.yml`. It has no knowledge of the host project's
development services. The host project, in turn, already has a Compose file
with Postgres, RabbitMQ, a web application, and workers.

The change adds an integrated mode: the host project includes the sandbox
fragment, and the OpenCode service joins the project network, source tree, and
environment. The agent gets the same network access a developer has, but no
ability to change the infrastructure. There is no language-specific assumption;
Postgres and RabbitMQ are examples, not requirements.

## Goals / Non-Goals

**Goals:**

- Make `.sandbox-code/docker-compose.yml` includable by a host Compose project.
- Give the agent the project network, source, and environment.
- Let the agent inspect the database, broker, web API, and other network
  services with generic clients.
- Keep the raw Docker socket and any service-control API out of the sandbox.
- Keep standalone mode working for projects without a host Compose file.

**Non-Goals:**

- Agent-triggered restart, recreate, rebuild, or log access. Infrastructure
  lifecycle changes are host-side `docker compose` actions performed by the
  human.
- A Docker socket, a control container, tokens, or any lifecycle API.
- A `sandbox-code dev` command group. Host lifecycle is plain Docker Compose.
- Arbitrary Docker API access or `exec` into other containers.
- Language-specific toolchains or project images. Clients are installed by
  `sandbox-init.sh`.
- Proxy egress integration with the host project network. Proxy egress modes
  remain standalone.
- Automatic modification of the host Compose file. `init` prints the include
  snippet; the user applies it.

## Decisions

### Compose include with fragment mode

`init` detects a host Compose file only in the project root: `docker-compose.yml`,
`docker-compose.yaml`, `compose.yaml`, or `compose.yml`, in that order. Override
files (`docker-compose.override.yml`, `compose.override.yaml`) and Compose files
in subdirectories do not count, so a docs sample or an override-only project
stays standalone. If found and `--standalone` is not supplied, `init` writes a
fragment without the top-level `name`. `--fragment` forces fragment mode;
`--standalone` forces the current standalone output. Existence is enough for
mode selection; `build` already runs `docker compose config -q` and surfaces an
invalid host file. The user adds:

```yaml
include:
  - path: .sandbox-code/docker-compose.yml
```

**Alternative:** multiple `-f` files. Rejected: the host Compose file would not
be self-contained and the include relationship would not be declarative.

**Alternative:** `extends`. Rejected: it does not compose top-level networks,
volumes, and services as cleanly as `include`.

### Shared network, source, and environment

The fragment attaches `opencode` to the host project's `default` network, so
Compose DNS resolves project services by name (`postgres:5432`,
`rabbitmq:5672`, `web:8080`). The project root is mounted at `/workspace`, and
`.sandbox-code` stays read-only. Project settings reach the agent through the
host Compose file's `env_file`/`environment` entries on the `opencode` service.

Non-default or extra project networks are not attached automatically; the host
Compose file can add them to `opencode` explicitly. This is a documented
extension point, not automatic detection.

### No service-control service

The agent interacts with the application, not with Docker. There is no
`/var/run/docker.sock` mount, no control container, no token, and no
restart/recreate/rebuild/logs API. Those actions are performed by the human with
plain Compose:

```bash
docker compose restart web
docker compose up -d --build web
docker compose logs -f web
```

**Alternative:** a dedicated control container with the Docker socket, exposing
a narrow authenticated API. Rejected: it is still a root-equivalent privileged
container, and the user wants infrastructure changes to stay human-driven.

**Alternative:** mounting the raw Docker socket into `opencode`. Rejected: it
removes the sandbox boundary entirely.

### Host-side lifecycle stays Docker Compose

There is no `sandbox-code dev` command. The host uses:

```bash
docker compose up -d
docker compose restart web
docker compose logs -f web
docker compose down
```

Standalone `sandbox-code run/stop/logs/status` remain for projects without a
host Compose file. In fragment mode those commands operate on the host project;
`stop` targets only `opencode` so application services keep running.

**Alternative:** `sandbox-code dev` wrapper. Rejected by the user: unnecessary
abstraction.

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

- **Auto-detection can surprise** → A root Compose file may be unrelated to the
  sandbox. Scope detection to base filenames in the project root only, keep
  `--standalone` as the escape hatch, and make `init` print the chosen mode and
  the `include` snippet. An existing standalone project that gains a host
  Compose file is not converted until the user re-runs `init --force`; `run`
  and `status` warn about the pending conversion.
- **No lifecycle control means stale images** → The agent can edit source, but
  the host must rebuild or restart services that do not hot-reload. This is
  intentional; document it clearly.
- **Dev credentials are readable** → The agent can read `.env` and the project
  source. Use dev-only database and broker credentials.
- **Compose `include` requires v2.20+** → Document the minimum version.
- **Proxy egress modes do not share the host network** → Reject the
  combination.
- **Non-default networks are not joined automatically** → Document that the
  host Compose file must attach `opencode` to extra networks.

## Migration Plan

1. Existing standalone projects continue to work; `init --force --standalone`
   preserves the old output, and a project with no root host Compose file still
   initializes standalone.
2. Greenfield: initialize standalone, add a root host Compose file as the
   project grows, run `sandbox-code stop --down`, then
   `sandbox-code init --force`. Auto-detection switches to a fragment; add the
   printed `include` snippet to the host Compose file.
3. Switching modes while the sandbox container still exists is refused: both
   modes keep the same path-derived `container_name`, so the error directs the
   user to `sandbox-code stop --down` first.
4. Add project environment and network overrides to the `opencode` service.
5. Run `docker compose up -d`; verify `opencode` starts and reaches the project
   services by name.
6. Edit a source file and verify the host service sees it when it bind-mounts
   the project; the human rebuilds or restarts non-hot-reload services.
7. Roll back by removing the `include` and the `.sandbox-code` fragment;
   standalone mode remains available.

## Open Questions

These are deferred and do not change the specs or task breakdown:

- Add automatic attachment to non-default project networks.
- Support a project-specific sandbox image for toolchain parity.
