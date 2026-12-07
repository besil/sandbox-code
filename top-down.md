# sandbox-code — Top-down per la ri-specifica

> **Scopo.** Documento sintetico di analisi e decisione per una ri-specifica.
> **Contesto:** Linux only (KVM/QEMU, systemd, nftables/iptables, Docker).
> **Decisione proposta:** Docker con `opencode` + `egress-proxy`, rete interna,
> directory live, maschere, sessioni persistenti per progetto e API key via env.
>
> Fonte: codice `sandboxcode/*.py`, test, README, Dockerfile, config OpenSpec.
> Dove documentazione e codice divergono, vince il codice.

---

## 1. Sintesi

Il prodotto attuale è un CLI Python che crea un sandbox Docker per progetto:
genera `.sandbox-code/docker-compose.yml`, monta il progetto in `/workspace`,
avvia `opencode serve` e allega una TUI dentro il container.

Il profilo di riferimento emerso dall’analisi è più semplice:

- una directory di lavoro per sandbox;
- `.git` e altri path mascherati;
- Internet sì, LAN no;
- sessioni OpenCode recuperabili per progetto;
- API key passate da configurazione host;
- nessuna copia avanti/indietro del progetto;
- Linux only, senza dipendere da OpenCode host.

La soluzione scelta è **Docker + proxy**: `opencode` non ha egress diretto, l’unica
uscita è un proxy HTTP/HTTPS che nega le reti private. Non serve firewall host,
non serve root, non si rischia di tagliarsi fuori dalla macchina.

Docker non è un confine kernel-hard: per codice realmente ostile restano valide
VM, gVisor o Kata.

---

## 2. Profilo e non-obiettivi

### 2.1 Profilo di riferimento

- una VM/container per progetto;
- directory host montata live;
- maschere default: `.git`;
- maschere opzionali: `.env`, `secrets/`, `.opencode-state`, ecc.;
- Internet attraverso proxy; LAN non raggiungibile;
- sessioni OpenCode persistenti per progetto;
- API key mai nell’immagine, nel progetto o nei log;
- nessun client/pairing da gestire.

### 2.2 Non-obiettivi

- pairing/QR/client management;
- filtro DNS o filtro di protocollo stretto;
- isolamento kernel-hard con Docker;
- orchestrazione di servizi di sviluppo esterni.

---

## 3. Implementazione attuale (`sandbox-code`)

### 3.1 Architettura

```text
sandbox-code -> sandbox-code.py -> sandboxcode.cli
  init  -> init_cmd -> helpers + compose
  altri -> runtime  -> helpers + Docker Compose
```

| Componente | Ruolo |
|---|---|
| `cli.py` | Parser, comando default `run`, dispatch, errori |
| `init_cmd.py` | Validazioni e scrittura file progetto |
| `compose.py` | Rendering Compose ed entrypoint |
| `runtime.py` | Build, run, TUI, server, stop, logs, status, features, clean, reset, version |
| `helpers.py` | Path, identità, env, porte, bind, Docker, health, egress, host state |
| `constants.py` | Default e path |

Vincoli: Python stdlib-only; test `python3 -m unittest discover tests`; Docker
mockato nei test.

### 3.2 Stato e file

Host:

```text
~/.sandbox-code/config/opencode.env          API key globali, 0600
~/.sandbox-code/opencode/config/             config OpenCode condivisa
~/.sandbox-code/opencode/data/projects/<h>/  dati per progetto
~/.sandbox-code/gitmirror/<h>/               mirror legacy --no-git
```

Progetto:

```text
.sandbox-code/docker-compose.yml
.sandbox-code/.env                         0600
.sandbox-code/entrypoint.sh                0755
.sandbox-code/sandbox-init.sh              preservato da clean
.sandbox-code/allowlist.txt                solo allowlist
.sandbox-code/denylist.txt                 solo denylist
.sandbox-code/squid.conf                   generato
```

Identità: `sandbox-code-<slug>-<hash[:8]>`; data dir con hash a 16 caratteri.
Il path legacy `~/.config/sandbox-code` è ignorato; `run`/`build`/`status` lo
rifiutano e chiedono `init --force`.

### 3.3 Comandi attuali

```text
sandbox-code [COMMAND] [OPTIONS]
```

Nessun comando → `run`. Primo token `-...` (tranne help) → anteposto `run`.

| Comando | Sintassi / comportamento |
|---|---|
| `init` | `init [-w PATH] [--force] [--port N] [--bind ADDR] [--password V] [--egress direct\|allowlist\|denylist\|internet-only] [--allow D]... [--deny D]... [--hardened] [--ssh] [--github] [--openspec] [--no-git] [--mask P]... [--no-mask P]... [--no-publish] [--no-init] [--config-ro] [--data-dir P] [--config-dir P] [--memory S] [--cpus N] [--pids-limit N] [--image T] [--opencode-version V] [--openspec-version V]` |
| `build` | `build [-w PATH] [--no-cache]`; valida Compose, build, pull proxy; non avvia |
| `run` | `run [-w PATH] [--timeout S]`; TUI nel container; richiede TTY |
| `run server` | `run server [-w PATH] [--timeout S] [-d\|--detach]`; server + log; `-d` ritorna |
| `stop` | `stop [-w PATH] [--down]`; conserva dati; `--down` rimuove container |
| `logs` | `logs [-w PATH] [-f] [--tail N] [--service NAME]` |
| `status` | `status [-w PATH]`; `compose ps` + health (host o container); exit `1` se unhealthy |
| `features` | `features [-w PATH]`; stato feature senza Docker, incluso publish |
| `clean` | `clean [-w PATH] [--purge-data]`; rimuove generati, preserva init script |
| `reset` | `reset [--yes]`; cancella `~/.sandbox-code` |
| `version` | `version [--image TAG]`; versioni OpenCode/OpenSpec nell’immagine |

Exit code: `0` successo, `1` `SandboxError`/status unhealthy, `2` argparse,
`130` Ctrl-C non gestito, `0` Ctrl-C gestito in `run`, exit TUI non-zero
propagato.

### 3.4 Comportamenti chiave

- `init` rifiuta Compose esistente senza `--force`; con `--allow`/`--deny` su
  progetto esistente aggiorna solo lista + `squid.conf`.
- `--force` preserva password, porta, bind, modalità egress; resetta path,
  immagine, versioni, limiti e flag booleani non ripetuti.
- Porta verificata al primo init o se cambia; bind normalizzato a IPv4.
- `run` attende `/api/info`; se fallisce mostra 80 log e **ferma** lo stack.
- `--no-publish` elimina porta e `port-forward`; `run` usa la TUI, `run server`
  viene rifiutato; `status` usa `docker compose exec`.
- Maschere: `.git` di default; directory con `tmpfs`, file con bind read-only;
  `--no-mask .git` espone il repository reale.
- `--egress internet-only` usa Squid con ACL private, senza lista domini.
- TUI: `docker compose exec -it ... opencode --server http://127.0.0.1:4096`;
  all’uscita ferma lo stack.
- `run server` stampa URL/password; `Ctrl-C` ferma; `-d` lascia attivo.
- `clean` preserva `sandbox-init.sh`; `--purge-data` rimuove dati e mirror legacy.
- `reset` non ferma gli stack e non tocca i `.sandbox-code/` dei progetti.

### 3.5 Compose attuale

`direct`: un servizio `opencode`, porta `BIND:PORT:4096`, mount progetto,
`.sandbox-code` read-only, config/data, healthcheck Basic su `/api/info`.

`allowlist`/`denylist`: `opencode` su rete interna, `egress-proxy` Squid
dual-homed, `port-forward` Socat per la porta host. Gateway isolato solo con
Docker 29+; altrimenti warning.

Entrypoint: init script con marker hash, OpenSpec opzionale, poi
`opencode serve --hostname 0.0.0.0 --port 4096 --print-logs`.

Credenziali: file globale `~/.sandbox-code/config/opencode.env` (0600), incluso
dopo `.env`; `init`/`run` aggiornano le chiavi host e migrano quelle note dal
`.env` di progetto; il globale vince. Chiavi note: `DEEPSEEK_API_KEY`,
`ZAI_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`,
`GOOGLE_API_KEY`, `OPENCODE_API_KEY`.

Egress attuale: allowlist vuota blocca tutto; denylist vuota consente tutto. La
denylist è per domini, non per reti: non garantisce “niente LAN”. Nuova modalità
`internet-only`: proxy con ACL private, senza lista domini.

**Config OpenCode:** il repository `config/` è solo seed. La fonte di verità a
runtime è `~/.sandbox-code/opencode/config/` (o `--config-dir`), montata in
`/home/ubuntu/.config/opencode`. `init`, `build` e `run` copiano i file mancanti
e non sovrascrivono mai quelli esistenti. L’immagine non contiene più config
OpenCode. Default condiviso tra progetti; `--config-dir` per isolare un progetto.
Mount read-write di default, read-only con `--config-ro`/`--hardened`. API key e
auth restano fuori dalla config versionata.

**Scope delle ACL Squid:** sono **per workspace**. Ogni progetto ha il suo
`.sandbox-code/squid.conf`, la sua lista, la sua modalità in `.env`, il suo
container `egress-proxy` e la sua rete. `init --allow/--deny` modifica solo il
workspace corrente; non esiste una policy egress globale. Il file è generato da
`helpers.render_squid_conf`; si può editare sull’host, ma un successivo
`init --allow/--deny` o `init --force` lo rigenera. Restano globali solo le API
key (`~/.sandbox-code/config/opencode.env`) e la config OpenCode condivisa.

---

## 4. Opzioni valutate (sintesi)

| Opzione | Idea | Verdetto |
|---|---|---|
| **sandbox-code attuale** | Docker per progetto, tre modalità egress, host state, init script, OpenSpec | Completo ma troppo grande per il profilo |
| **Docker `opencode` + `egress-proxy`** | Rete interna, proxy unico egress, volume per progetto, maschere | **Scelta proposta** |
| **Docker + firewall host** | Un container, regole `DOCKER-USER` che bloccano RFC1918 | Valido ma richiede root, regole persistenti e fail-closed; più rischio host |
| **Podman rootless + proxy** | OCI/Docker-like senza daemon; networking `pasta`/`slirp4netns` | Semplifica daemon/root e wrapper; immagini/volumi ok; rete interna e “LAN no” da verificare; proxy/filtro necessario |
| **Firejail** | OpenCode host confinato con profilo, `--net=eth0`, `nolocal.net` | Leggero; richiede OpenCode host; profilo fragile; `nolocal.net` incompleto; macvlan ha presenza L2 |
| **bubblewrap + slirp4netns** | Sandbox rootless senza daemon: namespace + NAT user-mode | Leggero e senza root; richiede OpenCode host e rootfs/mount view; slirp **non** blocca la LAN; proxy/filtro necessario |
| **VM classica** | VM Linux con OpenCode dentro, directory condivisa/copiata | Isolamento kernel vero; più pesante; buona alternativa per rischio alto |
| **VM + session disk persistente** | Base immutabile + `session.qcow2` per progetto | Recupero sessioni e isolamento forte; più componenti (QEMU, cloud-init, SSH) |
| **gVisor** | Runtime `runsc`, kernel user-space | Più forte di Docker normale; compatibilità/network da testare |
| **Kata** | Micro-VM per container | Isolamento VM con compatibilità container; setup più complesso |
| **Base dichiarativa** | Packer + Ansible, cloud-init, NixOS, Guix, Incus/LXD | Utile per basi “riempite bene”; non necessaria per l’MVP Docker |
| **Più VM/container** | Progetti diversi in parallelo | Sì; per progetto volume/rete separati; stesso progetto serve lock |

Note sintetiche:

- **Firejail**: buono per guardrail, non per codice ostile. `nolocal.net` va
  completato (CGNAT/Tailscale, IPv6, DNS locale) e `--net=eth0` crea macvlan L2.
- **bubblewrap + slirp4netns**: alternativa rootless senza daemon; niente
  immagine/base e “LAN no” non automatico, perché slirp può raggiungere la LAN
  via host. Rootless Podman con slirp/pasta è la versione più pacchettizzata.
- **Podman rootless**: buono per eliminare daemon/root e riusare immagini e
  volumi; in rootless `pasta`/`slirp4netns` possono raggiungere la LAN e
  `internal` non va dato per scontato. Servono proxy/filtro e test; `:Z` e
  `--userns=keep-id` aiutano con SELinux e permessi.
- **VM**: la scelta più semplice per isolamento kernel; “niente LAN” resta un
  problema di firewall/proxy.
- **gVisor/Kata**: alternative quando Docker normale non basta ma non vuoi una
  VM intera.
- **NixOS/Guix**: massima dichiaratività; OpenCode npm è l’attrito principale.
- **Packer + Ansible**: via pragmatica per una base Docker/VM riproducibile.

---

## 5. Soluzione scelta: Docker `opencode` + `egress-proxy`

### 5.1 Schema

```text
host
  └─ docker compose (per progetto)
       ├─ opencode      rete sandbox (internal), nessuna porta per TUI
       │    ├─ /workspace = directory live
       │    ├─ volume sessioni per progetto
       │    ├─ maschere tmpfs/bind
       │    └─ API key via env
       └─ egress-proxy  reti sandbox + egress, unico egress
            └─ ACL: nega RFC1918/CGNAT/link-local, consente Internet
```

### 5.2 Compose minimo

```yaml
services:
  opencode:
    build: .
    image: opencode-sandbox:latest
    working_dir: /workspace
    volumes:
      - "${PROJECT_DIR}:/workspace"
      - "opencode-state:/home/ubuntu/.local/share/opencode"
    tmpfs:
      - "/workspace/.git:size=64m,mode=0700"
    env_file:
      - "${HOME}/.config/opencode-sandbox/keys.env"
    environment:
      HTTP_PROXY: "http://egress:3128"
      HTTPS_PROXY: "http://egress:3128"
      NO_PROXY: "localhost,127.0.0.1"
      OPENCODE_PASSWORD: "${OPENCODE_PASSWORD:-sandbox-code}"
    networks: [sandbox]
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]

  egress:
    image: ubuntu/squid:latest
    volumes:
      - "./squid.conf:/etc/squid/squid.conf:ro"
    networks: [sandbox, egress]
    security_opt: ["no-new-privileges:true"]

networks:
  sandbox:
    internal: true
  egress: {}

volumes:
  opencode-state: {}
```

Il nome progetto Compose (`docker compose -p opencode-<hash>`) separa volumi e
reti per progetto. `cap_drop: ALL` è sicuro su `opencode`; sul proxy va testato,
perché l’immagine Squid può aver bisogno di cambiare utente all’avvio.

### 5.3 Entrypoint

Pattern consigliato: server loopback + TUI, senza porte pubblicate.

```bash
#!/usr/bin/env bash
set -euo pipefail
opencode serve --hostname 127.0.0.1 --port 4096 &
until curl -fsS -u "opencode:${OPENCODE_PASSWORD}" \
  http://127.0.0.1:4096/api/info >/dev/null; do
  sleep 1
done
exec opencode --server http://127.0.0.1:4096
```

Avvio:

```bash
docker compose run --rm opencode
```

Il container sparisce all’uscita; il volume sessioni resta.

### 5.4 Sessioni, maschere, chiavi

- **Sessioni**: volume Docker nominato per progetto; persistenza di default.
  `--fresh` può usare un volume temporaneo; `--reset` cancella lo stato.
- **Stato locale opzionale**: bind `${PROJECT_DIR}/.opencode-state`, ma va
  mascherato da `/workspace` e backuppato a parte.
- **Maschere**: default `.git`; directory via `tmpfs`, file via bind di file
  vuoto read-only; `.opencode-state` va mascherato se locale.
- **API key**: `~/.config/opencode-sandbox/keys.env` (0600), passato con
  `env_file`; mai in immagine, progetto o volume. Verificare eventuale `auth.json`
  persistente di OpenCode.
- **Nessun leak tra progetti**: compose project, volume e rete separati.
- **Stesso progetto**: un container alla volta oppure volumi separati; il live
  workspace condiviso può avere conflitti di scrittura.

### 5.5 Proxy: policy “Internet sì, LAN no”

Squid minimo:

```text
acl SSL_ports port 443
acl Safe_ports port 80 443
acl CONNECT method CONNECT

acl localnet dst 10.0.0.0/8
acl localnet dst 172.16.0.0/12
acl localnet dst 192.168.0.0/16
acl localnet dst 169.254.0.0/16
acl localnet dst 100.64.0.0/10

http_access deny localnet
http_access deny CONNECT !SSL_ports
http_access deny !Safe_ports
http_access allow all
```

- `opencode` non ha egress diretto: solo rete interna.
- L’unico egress è il proxy.
- Anche qui ACL, proxy e rete sono per workspace: ogni progetto ha la sua
  policy; non c’è un proxy/ACL globale condiviso.
- Il proxy deve negare le reti private; altrimenti è un ponte verso la LAN.
- IPv6: aggiungere ACL equivalenti o disabilitarlo.
- DNS: il container può risolvere nomi via Docker DNS; non può connettersi alla
  LAN. Se serve evitare leak DNS, usare DoH/DoT o resolver controllato.
- `CONNECT` può incapsulare altro traffico sulla 443: non è un filtro di
  protocollo stretto. Per limitare ai provider, aggiungere allowlist di domini.

### 5.6 Wrapper e concorrenza

Wrapper shell ragionevole:

```text
opencode-docker run DIR
  [--mask PATH]...
  [--fresh]
  [--reset]
  [--rebuild]
```

Responsabilità:

1. validare `DIR`;
2. calcolare hash/project name;
3. creare maschere;
4. creare/riusare volume e rete;
5. avviare il proxy;
6. eseguire `docker compose run --rm opencode`;
7. cleanup di maschere temporanee e container.

Concorrenza:

- progetti diversi → stack/volumi/rete separati, nessun lock condiviso;
- stesso progetto → lock per evitare due container sullo stesso volume;
- risorse (RAM/CPU/disco) si sommano;
- TUI senza porte pubblicate evita conflitti di porta.

### 5.7 Cosa questa soluzione non dà

- non è kernel-hard;
- non filtra protocolli oltre al proxy;
- non blocca leak DNS se non configurato;
- il proxy stesso è dual-homed: se compromesso o mal configurato, può raggiungere
  la LAN;
- per codice realmente ostile servono VM/gVisor/Kata.

---

## 6. Invarianti e discrepanze

### 6.1 Invarianti della soluzione scelta

1. `opencode` non ha egress diretto; solo rete interna.
2. L’unico egress è il proxy.
3. Proxy nega le reti private.
4. Directory live montata in `/workspace`.
5. `.sandbox-code`/stato interno non visibile o mascherato.
6. Sessioni persistenti per progetto.
7. Nessun leak tra progetti: volume/rete separati.
8. API key solo via env/tmpfs.
9. Nessun socket Docker, SSH host o privileged.
10. TUI nel container; `--no-publish` elimina porta e port-forward.
11. `.git` mascherato di default; maschere file/directory esplicite.
12. `internet-only` usa ACL private, senza lista domini.
13. Docker non è un confine kernel-hard.

### 6.2 Discrepanze/decisioni aperte

- La `denylist` attuale è per domini, non per reti: non garantisce “niente LAN”.
- `--hardened` non attiva da solo proxy/gateway isolato.
- `init --force` resetta flag/path non ripetuti.
- `init --allow/--deny` funziona solo nella modalità già attiva.
- `status` unhealthy → exit `1`.
- `clean` lascia `.sandbox-code` se contiene file utente (ora rimuove la
  directory vuota).
- `reset` non ferma gli stack.
- `version` richiede Docker e può scaricare l’immagine.
- La TUI non riceve la password via flag, ma dall’env.
- Il default `.git` è mascherato; `--no-mask .git` lo espone.
- Modello `deepseek/deepseek-flash` è solo un default seed.
- Decidere: volume nominato o stato locale; `--fresh`; lock per progetto;
  allowlist provider o “allow all HTTP(S)”; DoH/DNS; `auth.json` persistente.

---

## 7. Test e mappa per la ri-specifica

```bash
python3 -m unittest discover tests
```

Capacità suggerite:

| Capacità | Contenuto |
|---|---|
| `docker-wrapper` | Comandi, project name, lock, maschere, volumi, cleanup |
| `project-compose` | Servizi, mount, env, rete interna |
| `egress-proxy` | Squid, ACL private, `CONNECT`, DNS, limiti |
| `opencode-runtime` | Immagine, TUI, server loopback, auth, health |
| `sessions` | Volume per progetto, persistenza, `--fresh`, `--reset` |
| `masks` | `.git`, file/directory, self-exclusion |
| `credentials` | `keys.env`, env injection, no persistenza |
| `concurrency` | Progetti paralleli, lock stesso progetto, risorse |

Per la ri-specifica: scrivere requisiti RFC 2119 e scenari `WHEN/THEN`; chiudere
le decisioni della sezione 6.2 prima di congelare il contratto.

---

## Appendice — Comandi attuali in breve

```bash
sandbox-code init
sandbox-code build
sandbox-code run
sandbox-code run server
sandbox-code run server -d
sandbox-code status
sandbox-code features
sandbox-code logs -f
sandbox-code stop
sandbox-code clean
sandbox-code reset --yes
sandbox-code version
```
