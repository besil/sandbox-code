# Proposal

## Why

`sandbox-code` currently runs as a standalone Compose project. A typical local
development environment already has a host Docker Compose stack — Postgres,
RabbitMQ, a web application, workers — and the OpenCode agent needs to work
inside that environment: inspect the database directly, call the web API,
inspect queues, and edit the shared workspace.

The goal is a generic integration: the host project keeps its own Compose file,
includes the sandbox fragment, and the agent joins the project network and
source tree without language-specific assumptions. Infrastructure lifecycle
changes (restart, recreate, rebuild, logs) remain host-side actions performed by
the human.

## What Changes

- Choose fragment mode automatically: when a root `docker-compose.yml`,
  `docker-compose.yaml`, `compose.yaml`, or `compose.yml` exists, `init` omits
  the top-level Compose `name`, so `.sandbox-code/docker-compose.yml` can be
  included by the host project:

  ```yaml
  include:
    - path: .sandbox-code/docker-compose.yml
  ```

  `--fragment` and `--standalone` remain explicit overrides. A project without
  a root host Compose file keeps the current standalone output. `init` never
  modifies the host Compose file.

- The included `opencode` service joins the host project's default network (or
  a configured project network), mounts the project source at `/workspace`, and
  receives the project environment through `env_file` / `environment`.
- The agent can reach services by Compose DNS name: for example
  `postgres:5432`, `rabbitmq:5672`, `rabbitmq:15672`, and `web:<port>`.
  Generic clients are installed in `sandbox-init.sh`
  (`postgresql-client`, `amqp-tools`, `curl`, `jq`, or project-specific tools).
- Host-side lifecycle uses plain `docker compose` (`up`, `down`, `restart`,
  `logs`, `ps`). The agent has no service-control API and no Docker socket;
  restarts, rebuilds, and logs are performed by the human. No `sandbox-code
  dev` command group is introduced.
- Keep standalone mode (`sandbox-code run`) for projects without a host Compose
  file.
- Document generic examples: Postgres, RabbitMQ, and any HTTP web application.
  State the default proxy caveat: integrated development uses the default
  project network; proxy egress modes (`--egress allowlist|denylist`) do not
  share the host project network.
- Keep the workspace writable; keep `.sandbox-code` read-only inside the
  container.

## Capabilities

### New Capabilities

- `dev-environment-access`: The sandbox joins the host project network, receives
  its environment, shares the source, and lets the agent inspect Postgres,
  RabbitMQ, the web API, and other network services. Defines the boundaries:
  no Docker socket, no service-control API, no host filesystem beyond the
  configured mounts.

### Modified Capabilities

- `project-compose`: Fragment mode; include-friendly Compose generation;
  network, environment, and source integration with the host project Compose
  file.
- `sandbox-cli`: auto-detected fragment mode with `--fragment` / `--standalone`
  overrides; standalone `run` / `stop` behavior remains. No `dev` command group.

## Open Questions

- How should custom project networks (non-default) be declared or attached?
- Should the sandbox use the project's web image for toolchain parity later, or
  keep installing generic clients in `sandbox-init.sh`?

## Impact

- **Code:** `sandboxcode/compose.py`, `init_cmd.py`, `cli.py`, `runtime.py`;
  tests; README and AGENTS documentation.
- **CLI:** automatic fragment detection with `--fragment`/`--standalone`
  overrides. No scaffold flag, no control flag, and no `dev` command group.
- **Compose:** the host project must use `include` (Compose v2.20+); default
  network sharing and environment overrides.
- **Security:** the agent receives dev database/broker credentials and write
  access to the project source; use dev-only credentials. The OpenCode
  container has no Docker socket and no service-control API.
- **Compatibility:** standalone `sandbox-code run` remains; integrated mode
  uses the host Compose lifecycle.
