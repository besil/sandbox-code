# Spec Delta

## MODIFIED Requirements

### Requirement: Client connection information
`status` SHALL print the server URL, password, a client invocation example, and the web UI URL. In server mode, `run` SHALL print the same connection details. In CLI mode, `run` SHALL NOT print them. The sandbox SHALL NOT provide pairing, QR, or external client-connection commands.

#### Scenario: Connection details
- **WHEN** the server is healthy and `status` or a server-mode `run` reports success
- **THEN** the CLI prints the URL, password, and `opencode --server` example

#### Scenario: CLI mode omits connection details
- **WHEN** `run --cli` starts
- **THEN** the CLI does not print the server URL, password, or client example

#### Scenario: No pairing command
- **WHEN** the user looks for a pairing command
- **THEN** no such command exists in the CLI

## ADDED Requirements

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
