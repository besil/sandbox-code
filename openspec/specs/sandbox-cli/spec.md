# sandbox-cli Specification

## Purpose

Defines the command-line surface and lifecycle for initializing, building, running, inspecting, and cleaning a per-project OpenCode sandbox.

## Requirements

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

### Requirement: Features inspection
`sandbox-code features` SHALL print the enabled project options without starting or stopping the stack. It SHALL report SSH, GitHub, no-git, masks, hardening, egress mode, publish state, init-script state, OpenSpec, bind/port, image, data/config paths, and the active egress list count when a list mode is used. It MUST require an initialized project.

#### Scenario: Default project
- **WHEN** the user runs `sandbox-code features` in an initialized project
- **THEN** it prints the enabled and disabled features without invoking Docker

#### Scenario: Isolated project
- **WHEN** a legacy project has `SANDBOX_ISOLATED=1` and no `SANDBOX_EGRESS_MODE`
- **THEN** `features` reports allowlist egress and the allowlist count and path

#### Scenario: Allowlist project
- **WHEN** the project uses allowlist egress
- **THEN** it prints `Egress: allowlist` and the allowlist count/path

#### Scenario: Denylist project
- **WHEN** the project uses denylist egress
- **THEN** it prints `Egress: denylist` and the denylist count/path

#### Scenario: Direct egress
- **WHEN** the project uses `--egress direct`
- **THEN** it prints `Egress: direct` and no active proxy list

#### Scenario: Uninitialized project
- **WHEN** `.sandbox-code/docker-compose.yml` is missing
- **THEN** the command exits non-zero and instructs the user to run `sandbox-code init`

### Requirement: Initialized project required
`run`, `build`, `stop`, `logs`, `status`, and `clean` SHALL require an initialized project containing `.sandbox-code/docker-compose.yml`. If it is missing, the CLI SHALL exit non-zero and instruct the user to run `sandbox-code init`.

#### Scenario: Run before init
- **WHEN** the user runs `sandbox-code run` in a directory without `.sandbox-code/docker-compose.yml`
- **THEN** the CLI prints an error naming `sandbox-code init` and exits non-zero

### Requirement: Project root safety
`init` and `run` SHALL resolve the project root from the current directory or `-w PATH`. They MUST refuse to run when the root is the filesystem root, the user's home directory, or an ancestor of the user's home directory, unless `--force` is supplied.

#### Scenario: Refuse home directory
- **WHEN** the user runs `sandbox-code init` with the project root equal to `$HOME`
- **THEN** the CLI refuses, explains the risk, and exits non-zero

#### Scenario: Forced unusual root
- **WHEN** the user passes `--force` with an otherwise refused root
- **THEN** the CLI proceeds and records the resolved root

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
- **THEN** the CLI prints recent logs, stops the Compose services, and exits non-zero without attaching the TUI

#### Scenario: Detached health failure
- **WHEN** the stack does not become healthy within the configured timeout and `run server -d` was used
- **THEN** the CLI prints the same diagnostic, stops the services, and exits non-zero without following logs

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

### Requirement: Build lifecycle
`sandbox-code build` SHALL build the sandbox image, pull any auxiliary images required by the project configuration, validate the Compose file, and ensure required host directories exist. It SHALL NOT start the OpenCode service.

#### Scenario: Isolated build
- **WHEN** the project uses the isolated profile
- **THEN** `build` also pulls the egress proxy and port-forwarder images

#### Scenario: Compose validation failure
- **WHEN** the generated Compose file is invalid
- **THEN** `build` reports the validation error and exits non-zero

### Requirement: Stop and clean
`sandbox-code stop` SHALL stop the Compose services while preserving containers and per-project data. `sandbox-code clean` SHALL remove the services and generated files while preserving a user-authored `sandbox-init.sh`, unless `--purge-data` is supplied.

#### Scenario: Stop preserves state
- **WHEN** the user runs `sandbox-code stop`
- **THEN** containers are stopped and a later `run` resumes them without reinstalling init-script dependencies

#### Scenario: Clean preserves init script
- **WHEN** the user runs `sandbox-code clean`
- **THEN** generated Compose, environment, and entrypoint files are removed and `sandbox-init.sh` is kept

#### Scenario: Clean empty directory
- **WHEN** `clean` finishes and no user files remain in `.sandbox-code`
- **THEN** the empty `.sandbox-code` directory is removed

### Requirement: Status and logs
`sandbox-code status` SHALL report service state, health, server URL, password, and allowlist size when isolation is enabled. `sandbox-code logs` SHALL stream logs and support a service selector.

#### Scenario: Status output
- **WHEN** the user runs `sandbox-code status`
- **THEN** the CLI prints the container state and healthy or unhealthy result

#### Scenario: Proxy logs
- **WHEN** the user runs `sandbox-code logs --service egress-proxy`
- **THEN** the CLI streams only the proxy logs

### Requirement: Version reporting
`sandbox-code version` SHALL print the OpenCode version available in the sandbox image and, when installed, the OpenSpec version.

#### Scenario: Version output
- **WHEN** the user runs `sandbox-code version`
- **THEN** the CLI prints both versions without starting the Compose stack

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

### Requirement: Egress CLI options
`init` SHALL expose `--egress direct|allowlist|denylist|internet-only`,
`--allow DOMAIN`, `--deny DOMAIN`, `--mask PATH`, `--no-mask PATH`,
`--no-publish`, and `--hardened`. `--allow` and `--deny` SHALL be mutually
exclusive and mode-specific. `--egress direct` and `--egress internet-only` MUST
reject list flags. `init` SHALL NOT expose `--isolated`.

#### Scenario: Egress mode selection
- **WHEN** the user passes `--egress denylist`
- **THEN** the project is configured for denylist egress

#### Scenario: Internet-only selection
- **WHEN** the user passes `--egress internet-only`
- **THEN** the project uses the proxy with private-network ACLs and no domain list

#### Scenario: Invalid list flag
- **WHEN** the user passes `--allow` with denylist mode
- **THEN** `init` rejects the command before writing files

#### Scenario: Masking
- **WHEN** the user passes `--mask PATH` or `--no-mask PATH`
- **THEN** the generated stack masks or unmasks that workspace-relative path

#### Scenario: TUI-only
- **WHEN** the user passes `--no-publish`
- **THEN** the generated stack omits the host port and port-forwarder

#### Scenario: Deprecated isolated flag
- **WHEN** the user passes `--isolated`
- **THEN** the CLI reports an unknown argument and exits non-zero

### Requirement: Global env lifecycle
`init` SHALL seed the global API key file and `run` SHALL refresh it. Both
commands SHALL migrate known provider API keys from the project `.env` into the
global file and remove them from the project file.

#### Scenario: Init seeds global env
- **WHEN** the user runs `init` with provider keys in the host environment
- **THEN** `~/.sandbox-code/config/opencode.env` contains those keys

#### Scenario: Run refreshes global env
- **WHEN** the host environment contains a new key value
- **THEN** `run` writes the new value to the global env file

#### Scenario: Project keys migrated
- **WHEN** the project `.env` contains a provider API key
- **THEN** `init` or `run` moves it to the global file and removes it from the project file

#### Scenario: No project key duplication
- **WHEN** the migration finishes
- **THEN** the project `.env` contains only sandbox settings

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
TUI mode SHALL retain the default-password warning because the server is still running.

#### Scenario: Default password warning
- **WHEN** the project uses the default password and `run` starts the TUI
- **THEN** the CLI prints the default-password warning before attaching the TUI
