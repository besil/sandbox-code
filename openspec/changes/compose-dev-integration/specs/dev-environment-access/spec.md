# Spec Delta

## Purpose

Lets the OpenCode agent work inside the host project's Docker Compose network with the same source, environment, and service access as a developer.

## ADDED Requirements

### Requirement: Host project network
The generated fragment SHALL attach `opencode` to the host project's default network. The host Compose file MAY attach it to additional project networks. The agent MUST be able to reach host services by their Compose service names.

#### Scenario: Database and broker reachable
- **WHEN** the host project runs Postgres and RabbitMQ in the same Compose project
- **THEN** the agent can connect to `postgres:5432` and `rabbitmq:5672` from inside the sandbox

#### Scenario: Web API reachable
- **WHEN** the host project runs a web service named `web` on port 8080
- **THEN** the agent can call `http://web:8080` from inside the sandbox

### Requirement: Project environment
The host project Compose file SHALL pass project environment variables to `opencode`. The agent MUST receive the database, broker, and web API connection settings needed by the project.

#### Scenario: Environment variables available
- **WHEN** the host project defines `DATABASE_URL`, `AMQP_URL`, and `WEB_API_URL` for `opencode`
- **THEN** those variables are present in the agent's shell environment

### Requirement: Shared workspace
The fragment SHALL mount the project root at `/workspace` and keep `.sandbox-code` read-only inside the container. Source edits made by the agent MUST be visible to host services that bind-mount the same project directory.

#### Scenario: Source edits visible
- **WHEN** the agent modifies a file under `/workspace`
- **THEN** the host service mounting the project root sees the change

#### Scenario: Sandbox metadata immutable
- **WHEN** the agent attempts to write to `/workspace/.sandbox-code`
- **THEN** the write fails with a read-only filesystem error

### Requirement: Generic service inspection
The agent SHALL be able to inspect network services with generic tools installed by `sandbox-init.sh`, such as database clients, AMQP clients, and HTTP clients. The integration MUST NOT require a language-specific runtime.

#### Scenario: Database inspection
- **WHEN** the agent runs a Postgres client against `DATABASE_URL`
- **THEN** it can list tables and query data

#### Scenario: Broker inspection
- **WHEN** the agent calls the RabbitMQ management API or uses an AMQP client
- **THEN** it can inspect queues, exchanges, and messages

### Requirement: Access boundaries
The `opencode` container MUST NOT receive the Docker socket, a service-control API, or host filesystem paths beyond the project, config, and data mounts. Container lifecycle actions and logs are host-side `docker compose` operations performed by the human, not by the agent.

#### Scenario: No Docker socket
- **WHEN** the agent inspects `/var/run/docker.sock`
- **THEN** the socket is absent

#### Scenario: No service control
- **WHEN** the agent looks for a restart, rebuild, or logs API
- **THEN** none exists in the sandbox

#### Scenario: Human drives lifecycle
- **WHEN** a service does not hot-reload after a source edit
- **THEN** the human restarts or rebuilds it with `docker compose`
