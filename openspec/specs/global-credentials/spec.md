# global-credentials Specification

## Purpose

Defines the host-global API key environment shared by every sandbox project.

## Requirements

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

### Requirement: Seeding
`init` SHALL create the global env file when absent and populate it from API
key variables present in the host environment.

#### Scenario: First init
- **WHEN** the user runs `init` with `OPENAI_API_KEY` set in the host environment
- **THEN** the global env file contains `OPENAI_API_KEY`

#### Scenario: Existing global file
- **WHEN** the global env file already exists
- **THEN** `init` does not remove keys that are absent from the current host environment

### Requirement: Refresh
`run` SHALL refresh keys present in the host environment without deleting keys
already stored in the global file.

#### Scenario: Key updated
- **WHEN** the host environment has a new value for a key that already exists in the global file
- **THEN** `run` updates the global value

#### Scenario: Key preserved
- **WHEN** a key exists in the global file but is not present in the host environment
- **THEN** `run` keeps the stored value

### Requirement: Compose inclusion
Every generated Compose file SHALL include the global env file after the
project `.env`, so a global value wins when the same key appears in both.

#### Scenario: Global precedence
- **WHEN** the same key exists in both `.sandbox-code/.env` and the global file
- **THEN** the container receives the global value

#### Scenario: Global file included
- **WHEN** the Compose file is generated
- **THEN** its `opencode` service includes both the project `.env` and the absolute global env path

### Requirement: Project env has no API keys
The per-project `.env` SHALL NOT contain provider API key variables.

#### Scenario: Project env after init
- **WHEN** `init` finishes
- **THEN** `.sandbox-code/.env` contains no known provider API key variable

### Requirement: Migration
On `init` or `run`, known API keys found in an existing project `.env` SHALL be
moved to the global file and removed from the project file. An existing global
value MUST win on conflict.

#### Scenario: Project key migrated
- **WHEN** a project `.env` contains a key missing from the global file
- **THEN** the key is copied to the global file and removed from the project file

#### Scenario: Conflict keeps global value
- **WHEN** a project `.env` and the global file contain different values for the same key
- **THEN** the global value remains and the project entry is removed

### Requirement: No host data sharing
The system MUST NOT mount or share `~/.local/share/opencode` or
`~/.config/opencode`. OAuth credentials in `auth.json` are out of scope for this
change.

#### Scenario: Host data not mounted
- **WHEN** the sandbox starts
- **THEN** the host OpenCode data directory is not mounted into the container
