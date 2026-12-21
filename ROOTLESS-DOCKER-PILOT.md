# Rootless Docker pilot on Arch Linux

Run date: 2026-12-18

**Verdict: the controlled rootless development pilot passed.** Both project snapshots built and started with their configured health checks passing. Promoting the pilot to the default engine still requires a live firewall and sudo review, an independent-peer reachability check, and a comparable rootful resource measurement.

## Implementation

- The transient user unit `rootless-docker-pilot.service` reuses the system Docker 29.10.2 installation. The CLI state and named context `workstation-rootless-pilot` are independent of the normal Docker CLI configuration. The engine data lives in `${XDG_DATA_HOME:-$HOME/.local/share}/workstation-rootless-pilot/engine`. The socket, PID file, runtime state, and RootlessKit state live under `$XDG_RUNTIME_DIR/rootless-docker-pilot`.
- The Docker API listens on a Unix socket inside a user-owned mode-0700 runtime directory. RootlessKit uses slirp4netns with host-loopback access from the namespace disabled. That setting differs from publishing a development port on host loopback, which this pilot verified separately. The daemon configuration defaults unqualified bridge publications to IPv4 loopback, and the tested Compose workloads use explicit loopback mappings. Explicit wildcard mappings can override the daemon default. [Docker rootless documentation](https://docs.docker.com/engine/security/rootless/) · [RootlessKit networking](https://github.com/rootless-containers/rootlesskit/blob/master/docs/network.md)
- The account already had subordinate UID and GID ranges and the mapping helpers from Arch's signed `shadow` package. Arch Extra provided RootlessKit 3.4.0-1 and slirp4netns 1.3.8-1. The approved sudo install attempt could not authenticate in the agent session. The pilot instead used the two binaries from private temporary storage after matching their SHA-256 digests to the local pacman sync database and verifying detached signatures against each expected Arch packager's full fingerprint using the installed Arch keyring. The ext4-backed data directory used Docker's `overlayfs` driver. [Arch RootlessKit package](https://archlinux.org/packages/extra/x86_64/rootlesskit/) · [Arch slirp4netns package](https://archlinux.org/packages/extra/x86_64/slirp4netns/)
- The configured system daemon and socket were inactive and disabled before and after the pilot. The pilot did not require a system Docker start, firewall edits, changes to sudo or groups, a boot-enabled user service, or an existing volume import. The account already had login lingering enabled. The pilot used a transient unit and made no change to lingering.

## Validation

| Check | Result |
| --- | --- |
| Engine identity | Docker reported `name=rootless`, built-in seccomp, and cgroup namespaces. Storage was `overlayfs`, with systemd cgroups v2. Startup verified the independent data directory. |
| Buildx and Compose | Buildx 0.39.1 bootstrapped the Docker driver and built and loaded a BusyBox-based test image. Compose 5.8.1 started the test stack and waited for its health check. |
| Networking and DNS | The test client resolved the Compose service name and fetched its HTTP response across the bridge. Pulling the test image and fetching build layers exercised daemon egress. |
| Bind mounts, permissions, and volumes | A container write produced a host file owned by the daily user with mode 0600. An unrelated mapped UID could neither read nor write it. The named volume retained its marker across a service stop and restart. |
| Firewall state | Systemd showed UFW active before and after the smoke test. The effective IPv4 and IPv6 rules and counters remain unverified because authenticated sudo was unavailable in the agent session. |
| Development exposure | HTTP succeeded on IPv4 loopback. Same-host connection attempts to one non-loopback IPv4 address and one non-loopback IPv6 address failed. These probes establish local binding behavior. A connection test from an authorized independent peer remains pending. |
| Privilege review | The host session confirmed `wheel`, `docker`, `libvirt`, and `wireshark`. Effective sudo rights and sudoers syntax remain unverified. |

### Project results

| Project | Scope and result |
| --- | --- |
| GameSense | The committed snapshot had five services and three wildcard publications. The current working copy uses loopback defaults. A scratch Compose override replaced all three committed mappings with explicit loopback and unoccupied high ports. The backend, frontend, and ML service images built, and all five services passed Compose startup with their configured health checks. The backend health endpoint, frontend, and ML health endpoint each returned HTTP 200 through loopback. All three ports refused or were unreachable through the tested same-host non-loopback IPv4 and IPv6 addresses. |
| Technical Test ASISYA | All three application images built, and the six-service base-plus-dev stack passed Compose startup and its configured health checks, including the worker. An initial test changed internal RabbitMQ and Redis port settings, which prevented healthy worker startup. The successful retry kept those defaults and used a separate scratch subnet with the static proxy mapping adjusted consistently, avoiding the earlier pilot network. The first running stack's six published ports accepted local TCP and rejected same-host connections targeting both non-loopback IP families. The E2E overlay was rendered and its single publication checked for loopback. Its test suite was outside the runtime evidence. |

The tests used committed snapshots, synthetic settings, and new pilot volumes. They did not import existing project data or use the dirty project worktree. The scratch overrides existed only in the test directory.

The smoke web container sampled 0.00% CPU and 1.082 MiB memory at idle. Its rootless user unit reported 181,161,984 bytes of memory and approximately 2.32 CPU seconds accumulated since startup. After the project suite with zero running pilot containers, the same unit reported 515,956,736 bytes and approximately 110.21 accumulated CPU seconds. The samples include different activity and cache states, so they do not measure the incremental overhead of rootless mode. A comparable rootful run was not collected. The existing rootful service stayed off to avoid starting pre-existing workloads. For a fair comparison, run the same engine version, image digest, fresh fixture, and timed workload under each mode in an approved controlled environment. Record idle and loaded cgroup memory, CPU deltas over equal intervals, and operation duration. Compare daemon/process-tree resources separately from workload-container resources. [Docker stats](https://docs.docker.com/reference/cli/docker/container/stats/)

## Operator procedures

With both approved Arch tools installed under `/usr/bin`, run these commands from the dotfiles checkout as the daily user. For a temporary verified tool directory, set `PILOT_BIN_DIR` only on the start command. The wrapper addresses the exact private endpoint when executing Docker commands.

```sh
tools/rootless-docker-pilot start
tools/rootless-docker-pilot docker info
tools/rootless-docker-pilot status
tools/rootless-docker-pilot-smoke
tools/rootless-docker-pilot stop
```

The standalone smoke script pulls the BusyBox test image, builds a small local image, starts an isolated test project on a dynamically allocated IPv4 loopback port, and stops its containers. Its fixture, logs, and volume remain available for inspection. The script requires a running systemd user manager and active UFW. Pilot logs are available locally via `journalctl --user -u rootless-docker-pilot.service`. Keep raw logs private if they contain host addresses or application output.

To reuse the verified binaries for this run while the private temporary directory is available:

```sh
PILOT_BIN_DIR=/tmp/workstation-rootless-tools.Uy2gVkRs/bin tools/rootless-docker-pilot start
```

To inspect the independent named context directly, use the pilot CLI directory and an explicit context. Avoid switching the normal CLI's current context.

```sh
docker --config "${XDG_DATA_HOME:-$HOME/.local/share}/workstation-rootless-pilot/cli" \
  --context workstation-rootless-pilot info
```

For project work, render the merged Compose model first and confirm each host publication resolves to loopback. Use distinct project names, synthetic secrets, isolated bind mounts, and fresh named volumes during validation.

## Rollback and remaining controls

The pilot finished with zero running test containers. Shutdown was verified by checking that the transient unit was inactive and the private socket was gone. UFW remained active, and the normal CLI still selected `default`. Leave the stopped pilot state in place for inspection or a repeat run. The standard Docker CLI and system daemon can serve as the fallback using their pre-pilot settings. Keep the two sets of images and volumes separate. Starting the system daemon for a fallback or benchmark can restart existing containers according to their policies, so review that operation independently.

For the remaining firewall and authorization checks, run the authorized read-only `sudo ufw status verbose`, `sudo ufw show raw`, `sudo nft list ruleset`, `sudo -ll`, and `sudo visudo -c` locally. Compare input, forwarding, NAT, and IPv6 rule paths. Keep raw output local and use an authorized peer for the external IPv4 and IPv6 publication checks. The rootless pilot reduces the authority of this Docker daemon. The daily user's existing privileges through the rootful daemon and libvirt still apply when those endpoints are available. [Docker firewall behavior](https://docs.docker.com/engine/network/packet-filtering-firewalls/) · [Docker daemon privileges](https://docs.docker.com/engine/install/linux-postinstall/)
