# Spec Delta

## MODIFIED Requirements

### Requirement: Compose env files
The generated Compose file SHALL include both `.sandbox-code/.env` and the
absolute global env path on the `opencode` service, with the global file last.

#### Scenario: Global env included
- **WHEN** the Compose file is generated
- **THEN** the `opencode` service has `.env` followed by `~/.sandbox-code/config/opencode.env`

#### Scenario: Existing project regenerated
- **WHEN** an existing project is initialized with `--force`
- **THEN** the regenerated Compose file includes the global env file
