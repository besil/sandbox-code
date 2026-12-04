# Spec Delta

## MODIFIED Requirements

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
