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
The server SHALL expose `/api/info` as the health endpoint. The Compose service MUST define a health check that uses the configured password, and `run` and `run server` MUST wait for it before starting the TUI or printing connection details.

#### Scenario: Healthy server
- **WHEN** the server is ready
- **THEN** the health check succeeds and the selected `run` mode starts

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
The host OpenCode config directory SHALL be the runtime source of truth and
SHALL be mounted at `/home/ubuntu/.config/opencode`. The image MUST NOT ship its
own config payload. `init`, `build`, and `run` SHALL seed missing files from the
repository defaults without overwriting existing files. With `--config-ro` or
`--hardened`, the mount MUST be read-only so the agent cannot change global
configuration.
#### Scenario: Writable default
- **WHEN** the project runs without hardening flags
- **THEN** the config mount is writable

#### Scenario: Read-only isolated
- **WHEN** the project runs with `--hardened`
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
`status` and `run server` SHALL print the server URL, password, a client invocation example, and the web UI URL. `run` in TUI mode SHALL NOT print them. The sandbox SHALL NOT provide pairing, QR, or client-connection commands.

#### Scenario: Connection details
- **WHEN** the server is healthy and `status` or `run server` reports success
- **THEN** the CLI prints the URL, password, and `opencode --server` example

#### Scenario: CLI mode omits connection details
- **WHEN** `run` attaches the TUI
- **THEN** the CLI does not print the server URL, password, or client example

#### Scenario: No pairing command
- **WHEN** the user looks for a pairing command
- **THEN** no such command exists in the CLI

### Requirement: Server logs
The server process SHALL write logs that are available through `sandbox-code logs`. The CLI SHALL support following logs without restarting the service.

#### Scenario: Follow logs
- **WHEN** the user runs `sandbox-code logs -f`
- **THEN** server output is streamed until interrupted

### Requirement: In-container TUI client
The sandbox SHALL support an OpenCode TUI client running inside the `opencode` container and connecting to the project server at `http://127.0.0.1:4096` with the configured password. The client MUST use `/workspace` and the existing config and per-project data mounts. It MUST be a client of the existing server, not a second server or background service. The host MUST NOT need OpenCode installed.

#### Scenario: TUI renders in the terminal
- **WHEN** the user attaches the in-container TUI
- **THEN** the TUI renders in the terminal and connects to the project server

#### Scenario: No second server
- **WHEN** the in-container TUI connects
- **THEN** the project server remains the only OpenCode server for the project

#### Scenario: Shared state
- **WHEN** the TUI creates or resumes a session
- **THEN** it uses `/workspace` and the project data directory, and the session is visible to the server's other clients

#### Scenario: Multiple clients
- **WHEN** two TUI clients attach to the same project server
- **THEN** both connect without creating a second server or a second data store
