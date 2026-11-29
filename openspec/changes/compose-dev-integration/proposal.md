# Proposal

## Why

`sandbox-code` currently runs as a standalone Compose project. A typical local
development environment already has a host Docker Compose stack — Postgres,
RabbitMQ, a web application, workers — and the OpenCode agent needs to work
inside that environment: inspect the database directly, call the web API,
inspect queues, edit the shared workspace, and restart services that do not
hot-reload. The standalone model isolates the agent from those services.

The goal is a generic integration: the host project keeps its own Compose file,
includes the sandbox fragment, and the agent joins the project network and
source tree without language-specific assumptions.

## What Changes

- Add a fragment mode to `init` (`--fragment`) that omits the top-level Compose
  `name`, so `.sandbox-code/docker-compose.yml` can be included by the host
  project:

  ```yaml
  include:
    - path: .sandbox-code/docker-compose.yml
  ```

- The included `opencode` service joins the host project's default network (or
  a configured project network), mounts the project source at `/workspace`, and
  receives the project environment through `env_file` / `environment`.
- The agent can reach services by Compose DNS name: for example
  `postgres:5432`, `rabbitmq:5672`, `rabbitmq:15672`, and `web:<port>`.
  Generic clients are installed in `sandbox-init.sh`
  (`postgresql-client`, `amqp-tools`, `curl`, `jq`, or project-specific tools).
- Add a `sandbox-code dev` command group for the host project Compose file:
  `up`, `down`, `restart [service]`, `logs [service]`, `ps`, and optionally
  `watch`.
- Provide a restart path for services that do not hot-reload (`web`), both from
  the host (`sandbox-code dev restart web`) and, if required, from the agent
  through an optional restricted control sidecar exposing only allowlisted
  restart/log actions. The raw Docker socket is not mounted into the OpenCode
  container.
- Document generic examples: Postgres, RabbitMQ, and any HTTP web application.
  State the default/isolated caveat: integrated development uses the default
  project network; `--isolated` does not share the host project network.
- Keep the workspace writable; keep `.sandbox-code` read-only inside the
  container.
- Preserve standalone mode (`sandbox-code run`) for projects without a host
  Compose file.

## Capabilities

### New Capabilities

- `dev-environment-access`: The sandbox joins the host project network, receives
  its environment, shares the source, and lets the agent inspect Postgres,
  RabbitMQ, the web API, and other network services. Defines the boundaries:
  no Docker control socket, no host filesystem beyond the configured mounts.
- `dev-service-control`: Host-side and optionally agent-triggered
  start/restart/logs/watch of host project services, including the restricted
  sidecar model for autonomous restarts.

### Modified Capabilities

- `project-compose`: Fragment mode; include-friendly Compose generation;
  network, environment, and source integration with the host project Compose
  file.
- `sandbox-cli`: `init --fragment`; `dev` command group; standalone `run` /
  `stop` behavior remains.

## Open Questions

- Should `init` auto-detect `docker-compose.yml` / `compose.yaml` and default to
  fragment mode, or require `--fragment`?
- Should `sandbox-code dev` wrap Docker Compose or only print the commands?
- Is a host-side restart command enough, or must the agent trigger restarts
  autonomously? If autonomous, is the restricted control sidecar acceptable?
- Should logs be exposed through a shared volume, the control sidecar, or only
  host-side `sandbox-code dev logs`?
- How should custom project networks be declared or attached (`--network`,
  `networks:` override)?
- Should integrated mode support `--isolated` at all, or explicitly reject it?
- Should the sandbox use the project's web image for toolchain parity, or
  install generic clients in `sandbox-init.sh`?
- What is the minimum safe privilege for the control sidecar: restart only,
  logs only, or both?

## Impact

- **Code:** `sandboxcode/compose.py`, `init_cmd.py`, `cli.py`, `runtime.py`;
  tests; README and AGENTS documentation.
- **CLI:** new `init --fragment`; new `dev` command group.
- **Compose:** the host project must use `include` (Compose v2.20+); default
  network sharing and environment overrides.
- **Security:** the agent receives dev database/broker credentials and write
  access to the project source; use dev-only credentials. The optional control
  sidecar is privileged and must expose only allowlisted actions. The raw
  Docker socket is not mounted into the sandbox.
- **Compatibility:** standalone `sandbox-code run` remains; integrated mode
  uses the host Compose lifecycle.
