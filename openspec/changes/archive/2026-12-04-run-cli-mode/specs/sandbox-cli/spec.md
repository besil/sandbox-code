# Spec Delta

## MODIFIED Requirements

### Requirement: Command surface
The CLI SHALL provide `init`, `build`, `run`, `stop`, `logs`, `status`, `features`, `clean`, `reset`, and `version`. With no subcommand, it SHALL behave as `run`. `run` SHALL support `--cli` to attach an in-sandbox TUI client. The CLI SHALL NOT provide client pairing or external client-connection commands.

#### Scenario: Default command
- **WHEN** the user runs `sandbox-code` with no subcommand in an initialized project
- **THEN** the CLI performs the `run` workflow

#### Scenario: Unknown client command
- **WHEN** the user runs `sandbox-code pair`
- **THEN** the CLI reports an unknown command and exits non-zero

#### Scenario: In-sandbox TUI
- **WHEN** the user runs `sandbox-code run --cli`
- **THEN** the CLI accepts the flag and attaches the OpenCode TUI inside the sandbox

### Requirement: Exit and output conventions
The CLI SHALL write diagnostic errors to stderr, write server connection details to stdout in server mode, and return a non-zero exit code on failure. In CLI mode it SHALL write start and exit status messages to stdout instead of server connection details.

#### Scenario: Error reporting
- **WHEN** a command fails
- **THEN** its diagnostic is written to stderr and the exit code is non-zero

#### Scenario: Server mode output
- **WHEN** `run` starts in server mode
- **THEN** the connection details are written to stdout

#### Scenario: CLI mode output
- **WHEN** `run --cli` starts
- **THEN** it writes a status message to stdout and does not print the server URL, password, or client example

## ADDED Requirements

### Requirement: Interactive CLI mode
`run --cli` SHALL start the Compose stack, wait for the OpenCode health check bounded by `--timeout`, then attach an in-container OpenCode TUI client. The TUI MUST connect to the existing server over loopback with the configured password and MUST use the existing workspace, config, and per-project data. The host MUST NOT need OpenCode installed.

#### Scenario: Attach the TUI
- **WHEN** the user runs `sandbox-code run --cli` from an interactive terminal
- **THEN** the stack becomes healthy and the OpenCode TUI is attached inside the running container

#### Scenario: No host install
- **WHEN** the host has Docker but no OpenCode binary
- **THEN** `run --cli` still starts the stack and renders the TUI

#### Scenario: Existing sandbox state
- **WHEN** the TUI starts
- **THEN** it uses `/workspace`, the shared config, and the project data directory

#### Scenario: Existing configuration
- **WHEN** `run --cli` starts the TUI
- **THEN** the TUI uses the project's configured model, agents, and permissions without extra arguments

#### Scenario: Health failure
- **WHEN** the stack does not become healthy within `--timeout`
- **THEN** the CLI prints recent logs and a remediation hint, and exits non-zero without attaching the TUI

### Requirement: CLI mode terminal constraints
`run --cli` MUST require an interactive terminal and MUST be mutually exclusive with `-d`/`--detach`. The CLI MUST reject an invalid combination before starting the stack.

#### Scenario: Non-interactive terminal
- **WHEN** `run --cli` is invoked without a TTY
- **THEN** the CLI exits non-zero with a diagnostic and does not start the TUI

#### Scenario: Detach conflict
- **WHEN** the user passes `--cli` with `-d` or `--detach`
- **THEN** the CLI rejects the combination before starting the stack

### Requirement: CLI mode exit lifecycle
When the TUI exits, including on Ctrl-C, the CLI MUST stop the Compose services. A normal or interrupt exit SHALL return 0; a non-zero TUI exit MUST be propagated.

#### Scenario: TUI exit stops the stack
- **WHEN** the TUI exits normally
- **THEN** the CLI stops the Compose services and returns 0

#### Scenario: Interrupt stops the stack
- **WHEN** the user presses Ctrl-C while the TUI is attached
- **THEN** the CLI stops the Compose services and returns 0

#### Scenario: TUI failure is propagated
- **WHEN** the TUI exits with a non-zero status
- **THEN** the CLI stops the Compose services and returns a non-zero status

### Requirement: CLI mode default-password warning
CLI mode SHALL retain the default-password warning because the server is still running.

#### Scenario: Default password warning
- **WHEN** the project uses the default password and `run --cli` starts
- **THEN** the CLI prints the default-password warning before attaching the TUI
