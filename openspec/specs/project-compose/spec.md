# project-compose Specification

## Purpose

Defines the per-project Compose stack, generated files, mounts, environment, and configuration options that `sandbox-code init` produces.

## Requirements

### Requirement: Generated file set
`sandbox-code init` SHALL create `.sandbox-code/docker-compose.yml`, `.sandbox-code/.env` with mode 0600, `.sandbox-code/entrypoint.sh`, and `.sandbox-code/sandbox-init.sh`. The init script SHALL be copied from the repository template unless `--no-init` is supplied; an existing script MUST NOT be overwritten. `--init-template` SHALL be accepted as a compatibility flag. Proxy egress modes SHALL also create `.sandbox-code/squid.conf` and the active list file, plus `SANDBOX_EGRESS_MODE` in `.env`.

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
- **WHEN** the user passes `--isolated`
- **THEN** `init` rejects the unknown flag before creating any files

#### Scenario: Allowlist egress files
- **WHEN** the user initializes with `--egress allowlist`
- **THEN** `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf` are created

#### Scenario: Denylist egress files
- **WHEN** the user initializes with `--egress denylist`
- **THEN** `.sandbox-code/denylist.txt` and `.sandbox-code/squid.conf` are created

#### Scenario: Direct egress
- **WHEN** the user initializes with `--egress direct`
- **THEN** no egress list or Squid configuration is created

### Requirement: Compose project identity
The generated Compose file SHALL set a project `name` and a `container_name` derived from the project folder, and SHALL use a per-project OpenCode data directory so multiple projects can run concurrently. Generated Compose project and container names SHALL be valid for their respective Docker Compose and Docker runtimes for any project folder name.

#### Scenario: Two projects
- **WHEN** two different projects are initialized and run
- **THEN** their Compose projects, containers, host ports, and data directories do not collide

#### Scenario: Dotted project folder
- **WHEN** the project folder is named `foo.bar`
- **THEN** the generated Compose project name and all generated container names contain only valid characters, and the Compose project name contains no dot

#### Scenario: Unsupported folder characters
- **WHEN** the project folder name contains spaces, Unicode, punctuation, or repeated unsupported characters
- **THEN** every generated Compose project and container name is valid and no unsupported character remains

### Requirement: Identifier normalization
Generated identifiers SHALL use lowercase letters, digits, hyphens, and underscores. Runs of unsupported characters SHALL be replaced with a hyphen, leading and trailing separators SHALL be removed, and the full-path hash SHALL be retained for uniqueness. When no descriptive characters remain, the identifier SHALL consist of the hash.

#### Scenario: Punctuation-only folder
- **WHEN** the project folder name consists only of unsupported characters
- **THEN** generated identifiers use the path hash without an empty descriptive segment

#### Scenario: Similar names
- **WHEN** two projects have folders named `foo.bar` and `foo-bar`
- **THEN** their generated identifiers remain distinct because the path hash is retained

#### Scenario: Long folder name
- **WHEN** the project folder name would produce an identifier beyond the supported name length
- **THEN** the descriptive segment is shortened while the path hash remains, and all generated names stay within their runtime limits

### Requirement: Generated name validation
`sandbox-code init` SHALL validate every generated Compose project and container name before writing project files. An internally invalid generated name MUST make initialization fail without creating or replacing files.

#### Scenario: Invalid generated identifier
- **WHEN** an identifier that fails Compose or Docker naming rules would be generated
- **THEN** `init` reports an error before writing project files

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
The stack SHALL mount the shared OpenCode config directory read-write by default and the per-project data directory read-write. With `--config-ro` or `--hardened`, the config mount SHALL be read-only.

#### Scenario: Default config
- **WHEN** the project is initialized without hardening flags
- **THEN** the config mount is writable

#### Scenario: Read-only config
- **WHEN** the project is initialized with `--config-ro` or `--hardened`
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
With `--egress direct`, the generated stack SHALL contain a single service on the default bridge network and publish `${SANDBOX_BIND}:${SANDBOX_PORT}:4096`. With `--egress allowlist` or `--egress denylist`, it SHALL contain the proxy stack instead. The default bind address SHALL be `0.0.0.0` and the default port SHALL be `4096`.

#### Scenario: Default exposure
- **WHEN** the project is initialized without `--bind`, `--port`, or a proxy egress mode
- **THEN** the Compose file publishes `0.0.0.0:4096:4096`

#### Scenario: Proxy egress
- **WHEN** the project is initialized with `--egress allowlist` or `--egress denylist`
- **THEN** the Compose file contains the proxy stack and no direct port on `opencode`

### Requirement: Init options
`init` SHALL support `--ssh`, `--github`, `--egress`, `--port`, `--bind`, `--password`, `--openspec`, `--no-git`, `--no-init`, `--init-template`, `--memory`, `--cpus`, `--pids-limit`, `--allow`, `--deny`, `--hardened`, `--config-ro`, `--data-dir`, `--config-dir`, `--image`, `--opencode-version`, `--openspec-version`, and `--force`. It SHALL NOT support `--isolated`. Unknown or conflicting combinations MUST fail before writing files.

#### Scenario: Isolated conflict
- **WHEN** the user passes `--isolated` with any other init flags
- **THEN** `init` fails as an unknown argument and exits non-zero

#### Scenario: Re-initialization
- **WHEN** `.sandbox-code/docker-compose.yml` already exists and `--force` is not supplied
- **THEN** `init` refuses to overwrite it

#### Scenario: Allowlist update
- **WHEN** the user runs `init --allow <domain>` on an already initialized allowlist project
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
`init` SHALL set a password, defaulting to `sandbox-code`, write it to `.env` with mode 0600, and keep provider API keys out of the project `.env`. API keys SHALL live in the global env file; `init` SHALL seed it and `run` SHALL refresh it. `init`, `run`, and `status` SHALL warn while the default password is in use. `run` SHALL preserve the password, port, and bind settings.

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
- **THEN** the key is written to the global env file and available to the container

#### Scenario: No API keys in project env
- **WHEN** `init` finishes
- **THEN** `.sandbox-code/.env` contains no known provider API key variable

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

### Requirement: Egress init options
`init` SHALL support `--egress direct|allowlist|denylist`, `--allow DOMAIN`, `--deny DOMAIN`, and `--hardened`. `--allow` SHALL be valid only with allowlist mode; `--deny` only with denylist mode. `--egress direct` MUST reject both list flags. `--isolated` SHALL be rejected as an unknown argument.

#### Scenario: Allowlist initialization
- **WHEN** the user passes `--egress allowlist --allow api.example.com`
- **THEN** the Compose file uses the proxy stack and the allowlist

#### Scenario: Denylist initialization
- **WHEN** the user passes `--egress denylist --deny bad.example.com`
- **THEN** the Compose file uses the proxy stack and the denylist

#### Scenario: Direct with list flag
- **WHEN** the user passes `--egress direct --allow api.example.com`
- **THEN** `init` exits non-zero and writes no files

#### Scenario: Deprecated isolated alias
- **WHEN** the user passes `--isolated`
- **THEN** `init` rejects the unknown argument and writes no files

### Requirement: Compose env files
The generated Compose file SHALL include both `.sandbox-code/.env` and the
absolute global env path on the `opencode` service, with the global file last.

#### Scenario: Global env included
- **WHEN** the Compose file is generated
- **THEN** the `opencode` service has `.env` followed by `~/.config/sandbox-code/opencode.env`

#### Scenario: Existing project regenerated
- **WHEN** an existing project is initialized with `--force`
- **THEN** the regenerated Compose file includes the global env file
