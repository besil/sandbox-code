# Tasks

## 1. Canonical generated identifiers

- [x] 1.1 Replace the current name derivation in `sandboxcode/helpers.py` with a canonical lowercase `[a-z0-9_-]` slug that converts unsupported runs to one hyphen, trims separators, caps the descriptive part at 48 characters, falls back to the path hash, and always retains the hash. Verify with `python3 -m unittest` that dotted, spaced, Unicode, punctuation-only, repeated-separator, and long folder names produce deterministic valid identifiers.
- [x] 1.2 Derive the Compose project name, primary container name, proxy name, and forwarder name from that canonical identifier and add validation for the compose project-name grammar, Docker container-name grammar, and generated-name length. Verify unit tests that invalid identifiers are rejected and that `foo.bar` and `foo-bar` remain distinct.
- [x] 1.3 Update and add rendering/runtime tests proving standalone Compose output, proxy and forwarder names, fragment output, `-p`, status, and cleanup all use the same generated identifier without changing the data-directory hash. Verify the tests run without a Docker daemon.

## 2. Validate initialization before writing

- [x] 2.1 Validate every generated Compose project and container name at the start of `init`, before creating `.sandbox-code`, writing files, or updating egress lists, and report failures as `SandboxError`. Verify with an init test using a forced invalid generated name that no project files are created or modified.
- [x] 2.2 Document generated naming and the required recreation of previously initialized projects whose identifiers change; explicitly state that generated stacks are not migrated. Verify the documented `foo.bar` initialization produces a name accepted by Compose's documented grammar and that the README no longer implies dots are supported in generated names.
- [x] 2.3 Run the full `python3 -m unittest discover tests` suite and confirm the reported `foo.bar` case passes Compose-name validation and all runtime tests use the sanitized names.
