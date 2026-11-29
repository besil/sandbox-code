# project-compose Specification

## Purpose

Defines the per-project Compose stack, generated files, mounts, environment, and configuration options that `sandbox-code init` produces.

## Requirements

### Requirement: Generated file set
`sandbox-code init` SHALL create `.sandbox-code/docker-compose.yml`, `.sandbox-code/.env` with mode 0600, `.sandbox-code/entrypoint.sh`, and `.sandbox-code/sandbox-init.sh`. The init script SHALL be copied from the repository template unless `--no-init` is supplied; an existing script MUST NOT be overwritten. `--init-template` SHALL be accepted as a compatibility flag. With `--isolated`, it SHALL also create `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf`.

#### Scenario: First initialization
- **WHEN** the user runs `sandbox-code init` in a project without `.sandbox-code/`
- **THEN** the four files are created and `sandbox-init.sh` is fully commented

#### Scenario: No init script
- **WHEN** the user passes `--no-init`
- **THEN** `sandbox-init.sh` is not created and the entrypoint skips it

#### Scenario: Existing init script
- **WHEN** `.sandbox-code/sandbox-init.sh` already exists
- **THEN** `init` preserves its contents

#### Scenario: Compatibility flag
- **WHEN** the user passes `--init-template`
- **THEN** `init` accepts the flag and creates the template when it is absent

#### Scenario: Isolated egress files
- **WHEN** the user initializes with `--isolated`
- **THEN** `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf` are created

### Requirement: Compose project identity
The generated Compose file SHALL set a project `name` and a `container_name` derived from the project folder, and SHALL use a per-project OpenCode data directory so multiple projects can run concurrently.

#### Scenario: Two projects
- **WHEN** two different projects are initialized and run
- **THEN** their Compose projects, containers, host ports, and data directories do not collide

### Requirement: Workspace mount
The Compose stack SHALL mount the project root at `/workspace` and set `/workspace` as the working directory. It MUST NOT mount the user's home directory or unrelated host paths. It SHALL also mount `.sandbox-code` read-only at `/workspace/.sandbox-code`, so sandbox metadata is visible but immutable inside the container.

#### Scenario: Project files visible
- **WHEN** the server starts
- **THEN** the project files are available at `/workspace` inside the container

#### Scenario: Home not mounted
- **WHEN** the user inspects the generated Compose file
- **THEN** no volume mounts `$HOME` wholesale

#### Scenario: Sandbox metadata is read-only
- **WHEN** a process inside the container attempts to write to `/workspace/.sandbox-code/allowlist.txt`
- **THEN** the write fails with a read-only filesystem error

### Requirement: Config and data mounts
The stack SHALL mount the shared OpenCode config directory read-write by default and the per-project data directory read-write. With `--config-ro` or `--isolated`, the config mount SHALL be read-only.

#### Scenario: Default config
- **WHEN** the project is initialized without isolation flags
- **THEN** the config mount is writable

#### Scenario: Read-only config
- **WHEN** the project is initialized with `--config-ro`
- **THEN** the container cannot modify the shared config files

### Requirement: Server command and health
The generated entrypoint SHALL run any configured init steps and then `opencode serve --hostname 0.0.0.0 --port 4096`. The Compose service SHALL define a health check against `/api/info` using the configured password.

#### Scenario: Server starts
- **WHEN** the container starts
- **THEN** the entrypoint runs the init steps and replaces itself with the OpenCode server

#### Scenario: Health check
- **WHEN** the server is running
- **THEN** the health check succeeds with HTTP Basic authentication

### Requirement: Default network stack
Without `--isolated`, the generated stack SHALL contain a single service on the default bridge network and publish `${SANDBOX_BIND}:${SANDBOX_PORT}:4096`. The default bind address SHALL be `0.0.0.0` and the default port SHALL be `4096`.

#### Scenario: Default exposure
- **WHEN** the project is initialized without `--bind` or `--port`
- **THEN** the Compose file publishes `0.0.0.0:4096:4096`

### Requirement: Init options
`init` SHALL support `--ssh`, `--github`, `--isolated`, `--port`, `--bind`, `--password`, `--openspec`, `--no-git`, `--no-init`, `--init-template`, `--memory`, `--cpus`, `--pids-limit`, `--allow`, `--config-ro`, `--data-dir`, `--config-dir`, `--image`, `--opencode-version`, `--openspec-version`, and `--force`. Unknown or conflicting combinations MUST fail before writing files.

#### Scenario: Isolated conflict
- **WHEN** the user passes `--isolated` together with `--ssh` or `--github`
- **THEN** `init` refuses the combination and exits non-zero

#### Scenario: Re-initialization
- **WHEN** `.sandbox-code/docker-compose.yml` already exists and `--force` is not supplied
- **THEN** `init` refuses to overwrite it

#### Scenario: Allowlist update
- **WHEN** the user runs `init --allow <domain>` on an already initialized isolated project
- **THEN** only the allowlist is updated and the existing Compose and environment files are preserved

### Requirement: Credential mounts
`--ssh` SHALL add a read-only mount of `~/.ssh`. `--github` SHALL add a read-only `~/.ssh` mount and a writable `~/.config/gh` mount. Missing host directories MUST produce a warning rather than an empty mount.

#### Scenario: SSH requested
- **WHEN** the user passes `--ssh` and `~/.ssh` exists
- **THEN** the Compose file mounts `~/.ssh` read-only

#### Scenario: Missing GitHub config
- **WHEN** the user passes `--github` and `~/.config/gh` does not exist
- **THEN** `init` warns and does not create a mount for it

### Requirement: Secrets and environment
`init` SHALL set a password, defaulting to `sandbox-code`, write it to `.env` with mode 0600, and forward API keys present in the host environment. `init`, `run`, and `status` SHALL warn while the default password is in use. `run` SHALL refresh API-key entries from the current environment while preserving the password, port, and bind settings.

#### Scenario: Default password
- **WHEN** a new project is initialized without `--password`
- **THEN** `.env` contains `OPENCODE_PASSWORD=sandbox-code`

#### Scenario: Default password warning
- **WHEN** the default password is in use
- **THEN** `init`, `run`, and `status` warn that the sandbox is reachable with a known password

#### Scenario: Password override
- **WHEN** the user passes `--password <secret>`
- **THEN** `.env` contains the supplied password instead of the default

#### Scenario: Password preservation
- **WHEN** `init` runs again without `--password`
- **THEN** the existing password is preserved

#### Scenario: API key refresh
- **WHEN** the host environment contains a provider API key at `run` time
- **THEN** the key is present in the container environment

### Requirement: Config seeding
`init` SHALL seed the shared OpenCode config from the repository defaults only when the target files do not already exist. It MUST NOT overwrite user edits.

#### Scenario: Existing config
- **WHEN** the shared config already contains `opencode.jsonc`
- **THEN** `init` leaves it unchanged

### Requirement: Init script execution
The entrypoint SHALL run `.sandbox-code/sandbox-init.sh` as root when it exists and the content hash differs from the stored marker. `--no-init` SHALL skip it entirely. A failed init script MUST prevent the server from starting.

#### Scenario: First run
- **WHEN** an init script exists and no marker matches its content
- **THEN** the entrypoint runs it and records the new hash

#### Scenario: Changed script
- **WHEN** the init script content changes
- **THEN** the entrypoint runs it again on the next start

### Requirement: OpenSpec setup
`--openspec` SHALL cause the entrypoint to run `openspec init --tools opencode` once per project when the OpenSpec marker is absent. The OpenSpec CLI SHALL already be available in the image.

#### Scenario: First OpenSpec run
- **WHEN** the project is initialized with `--openspec` and starts for the first time
- **THEN** `openspec init --tools opencode` runs and a marker is written

#### Scenario: Subsequent starts
- **WHEN** the marker exists
- **THEN** the OpenSpec setup is skipped

### Requirement: Direct Compose usability
The generated Compose file SHALL be runnable directly with `docker compose -f .sandbox-code/docker-compose.yml up` from the project root, using relative paths that resolve correctly.

#### Scenario: Direct invocation
- **WHEN** the user runs the generated Compose file directly
- **THEN** the same project root is mounted at `/workspace`
