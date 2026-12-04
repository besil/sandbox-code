# Spec Delta

## MODIFIED Requirements

### Requirement: Command surface
The CLI SHALL provide `init`, `build`, `run`, `stop`, `logs`, `status`, `features`, `clean`, `reset`, and `version`. With no subcommand, it SHALL behave as `run`. `run` SHALL accept an optional `server` subcommand. Without `server`, `run` SHALL attach the in-container OpenCode TUI. With `server`, `run` SHALL operate the server without attaching the TUI. The CLI SHALL NOT provide client pairing, connection, or host-client TUI commands.

#### Scenario: Default command
- **WHEN** the user runs `sandbox-code` with no subcommand in an initialized project
- **THEN** the CLI performs the `run` workflow

#### Scenario: In-sandbox TUI
- **WHEN** the user runs `sandbox-code run`
- **THEN** the CLI attaches the OpenCode TUI inside the sandbox

#### Scenario: Server subcommand
- **WHEN** the user runs `sandbox-code run server`
- **THEN** the CLI accepts the subcommand and runs the server workflow

#### Scenario: Unknown client command
- **WHEN** the user runs `sandbox-code pair`
- **THEN** the CLI reports an unknown command and exits non-zero

#### Scenario: Removed CLI flag
- **WHEN** the user runs `sandbox-code run --cli`
- **THEN** the CLI rejects the command as an unknown argument and exits non-zero before starting the stack

### Requirement: Run lifecycle
`sandbox-code run` SHALL start the Compose stack detached, wait for the OpenCode health check, and then attach the in-container TUI. `sandbox-code run server` SHALL start and wait the same way, print the connection details, and follow Compose logs; with `-d`/`--detach` it SHALL return after printing them. `--timeout` SHALL bound the health wait in every mode. Ctrl-C in either attached mode MUST stop the Compose services and exit 0.

#### Scenario: Successful start
- **WHEN** the stack starts and `/api/info` becomes healthy and the user runs `sandbox-code run` from an interactive terminal
- **THEN** the CLI attaches the in-container TUI

#### Scenario: Attached server
- **WHEN** the stack becomes healthy and the user runs `sandbox-code run server`
- **THEN** the CLI prints the connection details and follows the Compose logs

#### Scenario: Detached start
- **WHEN** the user runs `sandbox-code run server -d` and the stack becomes healthy
- **THEN** the CLI prints the connection details and returns without following logs, leaving the stack running

#### Scenario: Health failure
- **WHEN** the stack does not become healthy within the configured timeout
- **THEN** the CLI prints recent logs and a remediation hint, and exits non-zero without attaching the TUI

#### Scenario: Detached health failure
- **WHEN** the stack does not become healthy within the configured timeout and `run server -d` was used
- **THEN** the CLI prints the same diagnostic and exits non-zero without following logs

#### Scenario: Foreground mode
- **WHEN** the user runs `sandbox-code run --foreground` or `sandbox-code run -f`
- **THEN** the CLI rejects the command as an unknown argument and exits non-zero before starting the stack

#### Scenario: No-wait mode
- **WHEN** the user runs `sandbox-code run --no-wait`
- **THEN** the CLI rejects the command as an unknown argument and exits non-zero before starting the stack

#### Scenario: Detach without server
- **WHEN** the user runs `sandbox-code run -d` or `sandbox-code run --detach`
- **THEN** the CLI rejects the command before starting the stack

#### Scenario: Interrupt stops the stack
- **WHEN** the user presses Ctrl-C while `run server` is following logs
- **THEN** the CLI stops the Compose services and exits 0

### Requirement: Exit and output conventions
The CLI SHALL write diagnostic errors to stderr and return a non-zero exit code on failure. `status` and `run server` SHALL print the server URL, password, client example, and web UI URL to stdout. `run` in TUI mode SHALL NOT print those details; it SHALL print a start message and an exit hint.

#### Scenario: Error reporting
- **WHEN** a command fails
- **THEN** its diagnostic is written to stderr and the exit code is non-zero

#### Scenario: Server mode output
- **WHEN** `run server` starts successfully
- **THEN** the connection details are written to stdout

#### Scenario: CLI mode output
- **WHEN** `run` attaches the TUI
- **THEN** it writes a start message and does not print the server URL, password, client example, or web UI URL

### Requirement: Interactive CLI mode
`sandbox-code run` SHALL attach an in-container OpenCode TUI client to the existing project server. The TUI MUST connect over loopback with the configured password and MUST use `/workspace`, the shared config, and the per-project data. The host MUST NOT need OpenCode installed. The TUI MUST use the project's configured model, agents, and permissions without extra OpenCode arguments.

#### Scenario: Attach the TUI
- **WHEN** the user runs `sandbox-code run` from an interactive terminal
- **THEN** the stack becomes healthy and the OpenCode TUI is attached inside the running container

#### Scenario: No host install
- **WHEN** the host has Docker but no OpenCode binary
- **THEN** `run` still starts the stack and renders the TUI

#### Scenario: Existing sandbox state
- **WHEN** the TUI starts
- **THEN** it uses `/workspace`, the shared config, and the project data directory

#### Scenario: Existing configuration
- **WHEN** `run` starts the TUI
- **THEN** the TUI uses the project's configured model, agents, and permissions without extra arguments

#### Scenario: No second server
- **WHEN** the in-container TUI connects
- **THEN** the project server remains the only OpenCode server for the project

#### Scenario: Multiple clients
- **WHEN** two TUI clients attach to the same project server
- **THEN** both connect without creating a second server or a second data store

#### Scenario: Health failure
- **WHEN** the stack does not become healthy within `--timeout`
- **THEN** the CLI prints recent logs and a remediation hint, and exits non-zero without attaching the TUI

### Requirement: CLI mode terminal constraints
`sandbox-code run` without `server` MUST require an interactive terminal on stdin and stdout. It MUST reject a non-interactive invocation before starting the stack with a diagnostic that names `run server`. `run server` and `run server -d` MUST work without a terminal.

#### Scenario: Non-interactive terminal
- **WHEN** `run` is invoked without a TTY on stdin or stdout
- **THEN** the CLI exits non-zero with a diagnostic and does not start the stack or the TUI

#### Scenario: Non-interactive server
- **WHEN** `run server` or `run server -d` is invoked without a TTY
- **THEN** the CLI runs the server workflow without requiring a terminal

#### Scenario: Detach conflict
- **WHEN** the user runs `sandbox-code run -d` or `sandbox-code run --detach`
- **THEN** the CLI rejects the command before starting the stack

### Requirement: CLI mode default-password warning
TUI mode SHALL retain the default-password warning because the server is still running.

#### Scenario: Default password warning
- **WHEN** the project uses the default password and `run` starts the TUI
- **THEN** the CLI prints the default-password warning before attaching the TUI
