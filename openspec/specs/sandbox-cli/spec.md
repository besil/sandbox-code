# sandbox-cli Specification

## Purpose

Defines the command-line surface and lifecycle for initializing, building, running, inspecting, and cleaning a per-project OpenCode sandbox.

## Requirements

### Requirement: Command surface
The CLI SHALL provide `init`, `build`, `run`, `stop`, `logs`, `status`, `features`, `clean`, `reset`, and `version`. With no subcommand, it SHALL behave as `run`. It SHALL NOT provide client pairing, connection, or TUI commands.

#### Scenario: Default command
- **WHEN** the user runs `sandbox-code` with no subcommand in an initialized project
- **THEN** the CLI performs the `run` workflow

#### Scenario: Unknown client command
- **WHEN** the user runs `sandbox-code pair`
- **THEN** the CLI reports an unknown command and exits non-zero

### Requirement: Features inspection
`sandbox-code features` SHALL print the enabled project options without starting or stopping the stack. It SHALL report SSH, GitHub, no-git, hardening, egress mode, init-script state, OpenSpec, bind/port, image, data/config paths, and the active egress list count when a proxy mode is used. It MUST require an initialized project.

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
`sandbox-code run` SHALL start the Compose stack detached and wait for the OpenCode health check before returning. On success it SHALL print the server URL, password, client example, web UI URL, and stop/log commands. On failure it SHALL print a diagnostic and exit non-zero.

#### Scenario: Successful start
- **WHEN** the stack starts and `/api/info` becomes healthy
- **THEN** `run` prints the connection details and exits 0

#### Scenario: Health failure
- **WHEN** the stack does not become healthy within the configured timeout
- **THEN** `run` prints recent logs and a remediation hint, and exits non-zero

#### Scenario: Foreground mode
- **WHEN** the user passes `--foreground`
- **THEN** `run` follows the Compose logs until interrupted

#### Scenario: No-wait mode
- **WHEN** the user passes `--no-wait`
- **THEN** `run` returns after the containers are created, without waiting for health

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
The CLI SHALL write diagnostic errors to stderr, write connection details to stdout, and return a non-zero exit code on failure.

#### Scenario: Error reporting
- **WHEN** a command fails
- **THEN** its diagnostic is written to stderr and the exit code is non-zero

### Requirement: Egress CLI options
`init` SHALL expose `--egress direct|allowlist|denylist`, `--allow DOMAIN`, `--deny DOMAIN`, and `--hardened`. `--allow` and `--deny` SHALL be mutually exclusive and mode-specific. `--egress direct` MUST reject list flags. `init` SHALL NOT expose `--isolated`.

#### Scenario: Egress mode selection
- **WHEN** the user passes `--egress denylist`
- **THEN** the project is configured for denylist egress

#### Scenario: Invalid list flag
- **WHEN** the user passes `--allow` with denylist mode
- **THEN** `init` rejects the command before writing files

#### Scenario: Deprecated isolated flag
- **WHEN** the user passes `--isolated`
- **THEN** the CLI reports an unknown argument and exits non-zero

### Requirement: Global env lifecycle
`init` SHALL seed the global API key file and `run` SHALL refresh it. Both
commands SHALL migrate known provider API keys from the project `.env` into the
global file and remove them from the project file.

#### Scenario: Init seeds global env
- **WHEN** the user runs `init` with provider keys in the host environment
- **THEN** `~/.config/sandbox-code/opencode.env` contains those keys

#### Scenario: Run refreshes global env
- **WHEN** the host environment contains a new key value
- **THEN** `run` writes the new value to the global env file

#### Scenario: Project keys migrated
- **WHEN** the project `.env` contains a provider API key
- **THEN** `init` or `run` moves it to the global file and removes it from the project file

#### Scenario: No project key duplication
- **WHEN** the migration finishes
- **THEN** the project `.env` contains only sandbox settings
