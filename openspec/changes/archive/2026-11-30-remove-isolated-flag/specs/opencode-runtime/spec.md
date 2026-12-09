# Spec Delta

## MODIFIED Requirements

### Requirement: Shared config isolation
The shared OpenCode config directory SHALL be mounted at `/home/ubuntu/.config/opencode`. With `--config-ro` or `--hardened`, the mount MUST be read-only so the agent cannot change global configuration.
#### Scenario: Writable default
- **WHEN** the project runs without hardening flags
- **THEN** the config mount is writable

#### Scenario: Read-only isolated
- **WHEN** the project runs with `--hardened`
- **THEN** writes to the config directory fail
