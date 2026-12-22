FROM ubuntu:26.10

ARG OPENCODE_VERSION=latest
ARG OPENSPEC_VERSION=latest

ENV DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

RUN apt-get update && apt-get install -y \
    curl wget git vim jq unzip \
    build-essential \
    ca-certificates gnupg lsb-release \
    python3 python3-pip python3-venv \
    xclip xsel rlwrap \
    sudo \
    && rm -rf /var/lib/apt/lists/*

RUN curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | gpg --dearmor -o /usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list \
    && apt-get update && apt-get install -y \
    nodejs \
    gh \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g \
    @opencode/cli@${OPENCODE_VERSION} \
    @fission-ai/openspec@${OPENSPEC_VERSION}

COPY config/opencode.jsonc config/cli.json /home/ubuntu/.config/opencode/

RUN mkdir -p /home/ubuntu/.config/opencode /home/ubuntu/.local/share/opencode && \
    chown -R ubuntu:ubuntu /home/ubuntu/.config /home/ubuntu/.local && \
    echo "PS1='\[\033[01;35m\]\u@\h\[\033[00m\]:\[\033[01;33m\]\w\[\033[00m\]\\\$ '" >> /home/ubuntu/.bashrc && \
    echo "ubuntu ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ubuntu && \
    chmod 0440 /etc/sudoers.d/ubuntu

USER ubuntu
WORKDIR /workspace
