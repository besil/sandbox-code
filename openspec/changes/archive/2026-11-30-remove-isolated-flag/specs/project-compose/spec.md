# Spec Delta

## MODIFIED Requirements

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

### Requirement: Config and data mounts
The stack SHALL mount the shared OpenCode config directory read-write by default and the per-project data directory read-write. With `--config-ro` or `--hardened`, the config mount SHALL be read-only.

#### Scenario: Default config
- **WHEN** the project is initialized without hardening flags
- **THEN** the config mount is writable

#### Scenario: Read-only config
- **WHEN** the project is initialized with `--config-ro` or `--hardened`
- **THEN** the container cannot modify the shared config files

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
