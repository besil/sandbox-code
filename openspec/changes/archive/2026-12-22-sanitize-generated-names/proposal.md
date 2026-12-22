# Proposal

## Why

Project folders whose names contain dots produce generated identifiers that Docker Compose rejects: a folder named `foo.bar` yields a project name such as `sandbox-code-foo.bar-16d7e5a7`, and `init` still succeeds. The failure only appears later during `run`, after generated files exist. Generated names should be valid for both Compose and Docker regardless of the folder name.

## What Changes

- Derive Compose project names and all generated container names from one canonical lowercase identifier containing only letters, digits, hyphens, and underscores.
- Replace dots, spaces, Unicode, punctuation, and other unsupported character runs with hyphens; trim separators, bound the descriptive part, and retain the existing full-path hash for uniqueness and fallback when no descriptive slug remains.
- Validate generated names during `init`, before writing files, so an internal naming error is reported immediately.
- **BREAKING**: identifiers for projects whose folder names require the new normalization change, so previously initialized affected projects must be recreated. No migration or legacy cleanup is provided.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `project-compose`: the generated Compose project identity must use names accepted by Compose and Docker for any project folder name, and `init` must reject internally invalid names before writing files.

## Impact

Name derivation in `sandboxcode/helpers.py`; generated Compose and container names produced through `sandboxcode/compose.py`, `sandboxcode/init_cmd.py`, and runtime commands; naming and rendering tests; project documentation. No runtime dependency, image, mount, or data-directory layout changes. Previously initialized projects with affected names are not migrated.
