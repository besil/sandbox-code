#!/bin/bash
# sandbox-code per-project init script (created by `sandbox-code init`; edit it).
#
# Every project gets this file at .sandbox-code/sandbox-init.sh. The base image
# ships WITHOUT language runtimes; uncomment the sections for the toolchains
# this project needs, or add your own setup commands.
#
# - Runs as root, once per project (content hash is cached in the project's
#   OpenCode data directory). `--no-init` skips creating/running it.
# - With `--isolated`, package downloads must be allowlisted in the Squid
#   egress configuration (for example archive.ubuntu.com and
#   registry.npmjs.org).
#
# Example: a pure-TypeScript project can leave this file empty; a Go project
# uncomments just the Go section.

set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

apt-get update

# # --- PostgreSQL client (psql) -------------------------------------------------
if ! command -v psql >/dev/null 2>&1; then
    apt-get install -y --no-install-recommends postgresql-client
fi

# # --- Go ----------------------------------------------------------------------
# if ! command -v go >/dev/null 2>&1; then
#     apt-get install -y --no-install-recommends golang
# fi

# # --- Java (Temurin JDK) + Maven ----------------------------------------------
# if ! command -v java >/dev/null 2>&1; then
#     apt-get install -y --no-install-recommends ca-certificates gnupg lsb-release
#     wget -qO - https://packages.adoptium.net/artifactory/api/gpg/key/public \
#         | gpg --dearmor -o /usr/share/keyrings/adoptium-archive-keyring.gpg
#     echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/adoptium-archive-keyring.gpg] https://packages.adoptium.net/artifactory/deb $(lsb_release -cs) main" \
#         > /etc/apt/sources.list.d/adoptium.list
#     apt-get update
#     apt-get install -y --no-install-recommends temurin-26-jdk maven
# fi

# # --- Clojure -----------------------------------------------------------------
# if ! command -v clojure >/dev/null 2>&1; then
#     cd /tmp
#     curl -L -O https://github.com/clojure/brew-install/releases/latest/download/linux-install.sh
#     chmod +x linux-install.sh
#     ./linux-install.sh
#     rm -f linux-install.sh
# fi

# # --- Chromium (headless) ------------------------------------------------------
# # NOTE: on Ubuntu, `chromium-browser` is a snap wrapper. Without a working
# # snapd inside the container it installs but will not run. If that's the case,
# # prefer project tooling instead: `npx playwright install --with-deps chromium`.
# if ! command -v chromium-browser >/dev/null 2>&1; then
#     apt-get install -y --no-install-recommends chromium-browser
# fi

# # --- Utils (extracted from the base image to keep it lean) -------------------

# # PDF utilities (pdftotext, pdfinfo, pdfimages, ...)
# if ! command -v pdftotext >/dev/null 2>&1; then
#     apt-get install -y --no-install-recommends poppler-utils
# fi

# # Network diagnostics (gping, dig/nslookup, ip, ping)
# if ! command -v gping >/dev/null 2>&1; then
#     apt-get install -y --no-install-recommends gping bind9-dnsutils iproute2 iputils-ping
# fi

# apt-get clean
# rm -rf /var/lib/apt/lists/*

# Environment for interactive use (PATH entries are covered by apt alternatives;
# these variables simply make the toolchains explicit).
# export GOPATH="$HOME/go"
# export JAVA_HOME="${JAVA_HOME:-/opt/java/temurin-26}"

apt-get clean
rm -rf /var/lib/apt/lists/*