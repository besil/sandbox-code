# opencode-runtime Specification

## Purpose

Defines the OpenCode server runtime inside the sandbox: binding, authentication, health, workspace location, data persistence, unsupervised permissions, and image tooling.

## Requirements

### Requirement: Server binding and authentication
The sandbox SHALL run `opencode serve` bound to `0.0.0.0` on port 4096 inside the container and SHALL set a fixed `OPENCODE_PASSWORD`. The password MUST be required for HTTP API access and MUST be the same across restarts until changed.

#### Scenario: Authenticated request
- **WHEN** a client calls `/api/info` with the configured Basic credentials
- **THEN** the server returns a successful response

#### Scenario: Unauthenticated request
- **WHEN** a client calls `/api/info` without credentials
- **THEN** the server rejects the request

#### Scenario: Password persistence
- **WHEN** the container restarts
- **THEN** the password remains the value stored in the project environment file

### Requirement: Health reporting
The server SHALL expose `/api/info` as the health endpoint. The Compose service MUST define a health check that uses the configured password, and `run` MUST wait for it before reporting success.

#### Scenario: Healthy server
- **WHEN** the server is ready
- **THEN** the health check succeeds and `run` reports the connection details

#### Scenario: Unhealthy server
- **WHEN** the server fails to start
- **THEN** the health check fails and `run` reports an error with logs

### Requirement: Workspace location
The server SHALL use `/workspace` as its working directory and project location. The project root MUST be the only application directory mounted at `/workspace`.

#### Scenario: Default location
- **WHEN** a client connects without specifying a location
- **THEN** the server resolves the session to `/workspace`

#### Scenario: Host terminal fallback
- **WHEN** a host client connects bare with `opencode --server` and its local directory is not present in the container
- **THEN** the TUI falls back to `/workspace` and remains usable

### Requirement: Per-project data
Each project SHALL have its own OpenCode data directory mounted at `/home/ubuntu/.local/share/opencode`. Sessions and credentials from one project MUST NOT be visible to another project's server.

#### Scenario: Isolated sessions
- **WHEN** two projects run concurrently
- **THEN** each server sees only its own project's sessions

#### Scenario: Data survives restart
- **WHEN** a stopped project is started again
- **THEN** its sessions are still present

### Requirement: Shared config isolation
The shared OpenCode config directory SHALL be mounted at `/home/ubuntu/.config/opencode`. In isolated mode or with `--config-ro`, the mount MUST be read-only so the agent cannot change global configuration.

#### Scenario: Writable default
- **WHEN** the project runs without isolation flags
- **THEN** the config mount is writable

#### Scenario: Read-only isolated
- **WHEN** the project runs with `--isolated`
- **THEN** writes to the config directory fail

### Requirement: Unsupervised permissions
The seeded OpenCode configuration SHALL allow reads of `.env` and `.env.*` files and SHALL deny `question` permission requests. Other tool actions SHALL remain allow-by-default so an agent can work without a connected client.

#### Scenario: Env read
- **WHEN** an agent reads a `.env` file
- **THEN** the read is allowed without prompting

#### Scenario: Question denied
- **WHEN** an agent attempts to ask a question
- **THEN** the request is denied and the agent continues or fails without waiting

### Requirement: Image tooling
The sandbox image SHALL include the OpenCode CLI and the OpenSpec CLI at versions selected by build arguments. The OpenSpec CLI MUST be available without a runtime network install.

#### Scenario: OpenSpec available
- **WHEN** the container starts
- **THEN** `openspec --version` succeeds without installing anything

#### Scenario: Pinned versions
- **WHEN** the user builds with explicit OpenCode or OpenSpec versions
- **THEN** the image contains those versions

### Requirement: Client connection information
`run` and `status` SHALL print the server URL, password, a client invocation example, and the web UI URL. The sandbox SHALL NOT provide pairing, QR, or client-connection commands.

#### Scenario: Connection details
- **WHEN** the server is healthy
- **THEN** the CLI prints the URL, password, and `opencode --server` example

#### Scenario: No pairing command
- **WHEN** the user looks for a pairing command
- **THEN** no such command exists in the CLI

### Requirement: Server logs
The server process SHALL write logs that are available through `sandbox-code logs`. The CLI SHALL support following logs without restarting the service.

#### Scenario: Follow logs
- **WHEN** the user runs `sandbox-code logs -f`
- **THEN** server output is streamed until interrupted
