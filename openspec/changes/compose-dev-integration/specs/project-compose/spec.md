# Spec Delta

## MODIFIED Requirements

### Requirement: Compose project identity
The generated Compose file SHALL set a project `name` and a `container_name` in standalone mode. In fragment mode it MUST omit the top-level `name` so the host project owns the Compose project name, while keeping a unique `container_name`.

#### Scenario: Two projects
- **WHEN** two different projects are initialized and run
- **THEN** their Compose projects, containers, host ports, and data directories do not collide

#### Scenario: Fragment mode
- **WHEN** the user initializes with `--fragment`
- **THEN** the generated Compose file has no top-level `name` and keeps a unique `container_name`

#### Scenario: Conversion collision
- **WHEN** a sandbox container using the path-derived `container_name` still exists and the project is re-initialized in a different mode
- **THEN** `init` refuses the mode change until the sandbox is stopped

### Requirement: Default network stack
Without a proxy egress mode, the generated stack SHALL contain `opencode` on the default bridge network and publish `${SANDBOX_BIND}:${SANDBOX_PORT}:4096`. The default bind address SHALL be `0.0.0.0` and the default port SHALL be `4096`.

#### Scenario: Default exposure
- **WHEN** the project is initialized without `--bind` or `--port`
- **THEN** the Compose file publishes `0.0.0.0:4096:4096`

#### Scenario: Proxy egress
- **WHEN** the project is initialized with `--egress allowlist` or `--egress denylist`
- **THEN** the Compose file contains the proxy stack and no direct port on `opencode`

## ADDED Requirements

### Requirement: Fragment Compose output
In fragment mode, the generated Compose file SHALL omit the top-level `name`, attach `opencode` to the host project's `default` network, and include no Docker socket, no control service, and no control environment variables.

#### Scenario: Host project owns the project name
- **WHEN** the host project includes `.sandbox-code/docker-compose.yml`
- **THEN** the effective Compose project name comes from the host project, not the fragment

#### Scenario: OpenCode network
- **WHEN** the fragment is included by the host project
- **THEN** `opencode` is attached to the `default` network and can reach host services by name

#### Scenario: No service control
- **WHEN** the generated fragment is inspected
- **THEN** it contains no `/var/run/docker.sock` mount, no control service, and no `SANDBOX_CONTROL_*` variables
