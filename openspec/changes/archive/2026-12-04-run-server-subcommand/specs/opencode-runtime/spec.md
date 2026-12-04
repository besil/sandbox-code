# Spec Delta

## MODIFIED Requirements

### Requirement: Health reporting
The server SHALL expose `/api/info` as the health endpoint. The Compose service MUST define a health check that uses the configured password, and `run` and `run server` MUST wait for it before starting the TUI or printing connection details.

#### Scenario: Healthy server
- **WHEN** the server is ready
- **THEN** the health check succeeds and the selected `run` mode starts

#### Scenario: Unhealthy server
- **WHEN** the server fails to start
- **THEN** the health check fails and `run` reports an error with logs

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
