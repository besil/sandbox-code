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

### Requirement: Default network stack
Without a proxy egress mode, the generated stack SHALL contain `opencode` on the default bridge network and publish `${SANDBOX_BIND}:${SANDBOX_PORT}:4096`. In integrated mode it SHALL also contain `sandbox-control` on an internal control network unless `--no-control` is used. The default bind address SHALL be `0.0.0.0` and the default port SHALL be `4096`.

#### Scenario: Default exposure
- **WHEN** the project is initialized without `--bind` or `--port`
- **THEN** the Compose file publishes `0.0.0.0:4096:4096`

#### Scenario: Integrated control network
- **WHEN** the project is initialized in integrated mode without `--no-control`
- **THEN** the fragment defines an internal control network and attaches `sandbox-control` to it

#### Scenario: Proxy egress
- **WHEN** the project is initialized with `--egress allowlist` or `--egress denylist`
- **THEN** the Compose file contains the proxy stack and no direct port on `opencode`

## ADDED Requirements

### Requirement: Fragment Compose output
In fragment mode, the generated Compose file SHALL omit the top-level `name`, attach `opencode` to the host project's default network and the internal control network, and include `sandbox-control` unless `--no-control` is supplied.

#### Scenario: Host project owns the project name
- **WHEN** the host project includes `.sandbox-code/docker-compose.yml`
- **THEN** the effective Compose project name comes from the host project, not the fragment

#### Scenario: OpenCode networks
- **WHEN** the fragment is included by the host project
- **THEN** `opencode` can reach host services on the default network and `sandbox-control` on the internal control network

### Requirement: Control service definition
The fragment SHALL define `sandbox-control` with the Docker socket, the project root mounted read-only, `SANDBOX_CONTROL_TOKEN`, and only the internal control network. It MUST NOT publish host ports.

#### Scenario: Control service mounts
- **WHEN** the host project starts the integrated stack
- **THEN** `sandbox-control` can access the Docker socket and the host Compose file but cannot modify the project source

#### Scenario: Control service isolation
- **WHEN** the host project inspects `sandbox-control`
- **THEN** it has no published host port and is reachable only from `opencode`

### Requirement: Control environment
The fragment SHALL pass `SANDBOX_CONTROL_URL` and `SANDBOX_CONTROL_TOKEN` to `opencode` when the control service is enabled.

#### Scenario: Agent control variables
- **WHEN** the control service is enabled
- **THEN** `opencode` has the control URL and token in its environment
