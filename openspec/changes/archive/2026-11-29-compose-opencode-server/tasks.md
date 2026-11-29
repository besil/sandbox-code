# Tasks

## 1. CLI foundation

- [x] 1.1 Replace the parser and dispatch with `init`, `build`, `run`, `stop`, `logs`, `status`, `clean`, `reset`, and `version`; verify `sandbox-code --help` lists them and `sandbox-code pair` exits non-zero as unknown.
- [x] 1.2 Add project-root resolution (`-w`, current directory), refusal for `/`, `$HOME`, and `$HOME` ancestors, and `--force` override; verify each refused path exits non-zero and a normal project path proceeds.
- [x] 1.3 Add shared helpers for `.env` read/write (0600), password generation/preservation, per-project data paths, Compose project/container names, free-port checks, and host URL detection; verify with unit tests in `tests/test_cli_helpers.py`.
- [x] 1.4 Add the initialized-project check used by `run`, `build`, `stop`, `logs`, `status`, and `clean`; verify running each before `init` prints the `sandbox-code init` hint and exits non-zero.

## 2. Init: generated project stack

- [x] 2.1 Generate `.sandbox-code/docker-compose.yml` for the default single-service stack with workspace, config, data, and health-check definitions; verify `docker compose -f .sandbox-code/docker-compose.yml config -q` succeeds.
- [x] 2.2 Generate `.sandbox-code/.env` with mode 0600 containing the password, bind, port, API keys present in the host environment, and mode flags; verify permissions and contents with a temp project.
- [x] 2.3 Generate `.sandbox-code/entrypoint.sh` that runs the optional init script with a content-hash marker, runs OpenSpec setup when requested, and execs `opencode serve --hostname 0.0.0.0 --port 4096`; verify with `bash -n` and a fake `opencode` on `PATH`.
- [x] 2.4 Add `.gitignore` entries, shared-config seeding, per-project data directory creation, and `--no-git` mirror creation; verify re-running `init` does not overwrite an existing config and the `.gitignore` entries are not duplicated.
- [x] 2.5 Implement `--ssh`, `--github`, `--no-git`, `--no-init`, and `--init-template`; verify each changes only the expected Compose/env/entrypoint output and that missing `~/.ssh` or `~/.config/gh` produces a warning rather than an empty mount.
- [x] 2.6 Implement `--port`, `--bind`, `--password`, `--image`, `--opencode-version`, `--openspec-version`, and `--force`; verify re-init preserves the password without `--password`, `--force` overwrites generated files, and a port already in use produces a clear error.
- [x] 2.7 Add unit tests for default Compose, `.env`, and entrypoint generation in `tests/test_init.py`; verify `python3 -m unittest discover tests` passes.
- [x] 2.8 Add a README section for `init` covering the generated files and options; verify the documented `init` command creates the described files.
- [x] 2.9 Default new projects to the `sandbox-code` password, warn in `init`, `run`, and `status` while it is in use, and keep `--password` as an override; verify with `tests/test_init.py` and `tests/test_runtime.py`.
- [x] 2.10 Create `.sandbox-code/sandbox-init.sh` from the fully commented template by default, preserve an existing script, and skip creation/execution with `--no-init`; verify with `tests/test_init.py`.

## 3. Build and run lifecycle

- [x] 3.1 Implement `build` as Compose image build, auxiliary image pulls, `docker compose config -q`, and directory preparation, without starting services; verify a temp project builds and an invalid Compose file fails with a diagnostic.
- [x] 3.2 Implement `run` as detached `up -d --wait` plus a host-side `/api/info` poll, printing URL, password, client example, web UI URL, allowlist size, and stop/log commands; verify against a local project with `curl -u opencode:<password> http://127.0.0.1:<port>/api/info`.
- [x] 3.3 Implement `--foreground`, `--no-wait`, and health-failure diagnostics; verify foreground follows logs, no-wait returns early, and a forced failure prints logs plus a remediation hint and exits non-zero.
- [x] 3.4 Implement `stop`, `logs`, `status`, `clean`, `reset`, and `version`; verify stop preserves the container, logs filters by service, status reports health, clean keeps `sandbox-init.sh`, `reset` removes host state, and `version` prints both CLI versions.
- [x] 3.5 Add unit tests for Compose invocation, status parsing, and cleanup behavior with mocked subprocess calls; verify `python3 -m unittest discover tests` passes.
- [x] 3.6 Document the `build`/`run`/`stop`/`logs`/`status`/`clean`/`reset` lifecycle in the README; verify each documented command matches the implemented behavior.

## 4. Isolated network profile

- [x] 4.1 Generate the `--isolated` three-service Compose stack with an internal network, `gateway_mode_ipv4: isolated`, an egress proxy, and a port-forwarder; verify `docker compose config -q` and that `opencode` has no published ports.
- [x] 4.2 Generate the Squid configuration outside the workspace with an empty allowlist and the CONNECT/deny rules; verify `squid -k parse` accepts it inside the proxy image.
- [x] 4.3 Wire `HTTP_PROXY`/`HTTPS_PROXY` and apt proxy configuration into the isolated entrypoint; verify an allowlisted package install succeeds and a non-allowlisted install fails with a denied-request log.
- [x] 4.4 Implement `init --allow <domain>` updating only the allowlist on an existing isolated project; verify Compose and `.env` timestamps/hashes do not change.
- [x] 4.5 Add empty-allowlist warnings to `init` and `run`, and the gateway-mode fallback warning; verify each warning appears in the described condition.
- [x] 4.6 Add unit tests for isolated Compose, Squid config, and allowlist updates in `tests/test_isolated.py`; verify `python3 -m unittest discover tests` passes.
- [x] 4.7 Document the isolated architecture, empty allowlist, DNS limitation, gateway-mode fallback, and `--allow` workflow; verify the documented allowlist command changes the generated proxy config.
- [x] 4.8 Run an integration check: direct egress from `opencode` fails, an allowlisted HTTPS domain succeeds, a denied domain is logged, and the published port reaches `/api/info` through the forwarder.

## 5. Image, config, and permissions

- [x] 5.1 Add `OPENCODE_VERSION` and `OPENSPEC_VERSION` build args and install both CLIs in the Dockerfile; verify a build succeeds and `openspec --version` runs in the image.
- [x] 5.2 Remove all runtime OpenSpec install code and related prefixes from the generator; verify no generated entrypoint contains an OpenSpec npm install.
- [x] 5.3 Add the unsupervised permission rules (`*.env` allow, `question` deny) to `config/opencode.jsonc`; verify the JSONC parses and a server started with the seeded config does not prompt for `.env` reads or questions.
- [x] 5.4 Update `version` to report the image's OpenCode and OpenSpec versions; verify the command does not start the Compose stack.
- [x] 5.5 Update `AGENTS.md` for the new architecture, commands, generated files, and trust/isolation caveats; verify the documented command surface matches `sandbox-code --help`.

## 6. Integration and migration

- [x] 6.1 Run a full default-profile flow from a different working directory: `init`, `build`, `run`, `status`, `curl /api/info`, bare `opencode --server`, and `stop`; verify each step succeeds and the project files are at `/workspace`.
- [x] 6.2 Run a full isolated flow with one allowlisted model domain: `init --isolated --allow <domain>`, `build`, `run`, verify direct egress fails, the allowed domain works, the port-forwarder serves `/api/info`, and `stop` shuts down all services.
- [x] 6.3 Run two projects concurrently and verify distinct Compose names, containers, host ports, data directories, and sessions.
- [x] 6.4 Verify migration and cleanup: remove an old `sandbox-code-<folder>` container, re-init a project, confirm `clean` keeps `sandbox-init.sh`, and confirm `reset` removes host config/data.
- [x] 6.5 Update the README quick start and troubleshooting for the new workflow and known client limitations; verify every command in the quick start runs as documented.

## 7. Project-local egress allowlist

- [x] 7.1 Move `allowlist_path()` and `squid_conf_path()` to `.sandbox-code`, and update allowlist/Squid generation; verify `init --isolated --allow` writes `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf`.
- [x] 7.2 Add a read-only nested bind mount of `.sandbox-code` at `/workspace/.sandbox-code` to the `opencode` service; verify `docker compose exec opencode sh -c 'touch /workspace/.sandbox-code/probe'` fails and reading the allowlist succeeds.
- [x] 7.3 Update `clean` to remove the local allowlist/Squid files and the legacy `~/.config/sandbox-code/serve/<hash>` directory; verify `clean` leaves `sandbox-init.sh` and the project data.
- [x] 7.4 Update tests for local paths, read-only mount rendering, and legacy cleanup; verify `python3 -m unittest discover tests` passes.
- [x] 7.5 Update README and AGENTS.md to document the project-local allowlist, the read-only mount, and the read-vs-write trade-off; verify the documented paths.
- [x] 7.6 Run the isolated integration check again: an allowed domain works, a denied domain is logged, and the agent cannot modify the allowlist.

## Workflow follow-up

- Archive the change after the implementation is reviewed and the verification tasks pass.
