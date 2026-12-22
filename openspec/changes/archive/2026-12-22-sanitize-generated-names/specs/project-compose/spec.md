# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
