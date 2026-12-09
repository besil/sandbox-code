# Spec Delta

## MODIFIED Requirements

### Requirement: Global env file
The system SHALL store provider API keys in
`~/.sandbox-code/config/opencode.env` with mode 0600 and one `KEY=VALUE` per
line.

#### Scenario: Global file created
- **WHEN** the global env file does not exist
- **THEN** the system creates it with mode 0600

#### Scenario: Keys stored
- **WHEN** a provider API key is added to the global file
- **THEN** it is available to every sandbox project without editing the project `.env`
