# Homelab: server1

A self-hosted home server built from an old laptop, focused on **privacy** and **owning my own data**: photo backup, media streaming, and an email archive, reachable securely from anywhere with nothing exposed to the public internet.

> **Status:** running · **Started:** November 2026 · **Host OS:** Ubuntu 26.04 LTS

---

## Table of contents

- [Documentation](#documentation)
- [Why I built this](#why-i-built-this)
- [Architecture](#architecture)
- [Hardware](#hardware)
- [Build log](#build-log)
- [Services](#services)
- [Security](#security)
- [Troubleshooting log](#troubleshooting-log)
- [Maintenance](#maintenance)
- [Roadmap](#roadmap)
- [Skills practiced](#skills-practiced)

---

## Documentation

| File | What's in it |
|---|---|
| [`LOG.md`](LOG.md) | Running log of everything done on server1, newest first |
| [`docs/git-setup.md`](docs/git-setup.md) | How this repo is set up on server1, plus the everyday Git workflow |
| [`scripts/server1-backup.sh`](scripts/server1-backup.sh) | Nightly backup: Mail-Archiver database dump, restic backup to Backblaze B2, cleanup of old snapshots |
| [`systemd/`](systemd/) | The service and timer that run the backup every night |
| [`docs/adguard-home.md`](docs/adguard-home.md) | AdGuard Home: how it's set up, why host networking, and what to do if server1 is down |
| [`compose/adguard/docker-compose.yml`](compose/adguard/docker-compose.yml) | AdGuard Home's compose file |
| [`compose/immich/docker-compose.yml`](compose/immich/docker-compose.yml) | Immich's compose file (server, machine learning, Redis, database) |
| [`compose/mail-archiver/docker-compose.yml`](compose/mail-archiver/docker-compose.yml) | Mail-Archiver's compose file (app and its PostgreSQL database) |

---

## Why I built this

- **Privacy:** keep photos and email on hardware I control instead of only in big-tech clouds.
- **Own my data:** run free, open-source alternatives to paid cloud storage.
- **Learn:** hands-on Linux, Docker, networking, and security alongside my IT career.

---

## Architecture

```
                     ┌──────────────── Tailscale (encrypted private network) ────────────────┐
                     │                                                                        │
   Windows PC (mycpu) ─┐                                                                      │
   Coding laptop ──────┼── SSH / browser ──►  server1 (Ubuntu 26.04, full-disk encrypted)    │
   iPhone / iPad ──────┘                        ├── Docker                                   │
                     │                          │    ├── Immich        :2283  (photos)       │
                     │                          │    ├── Jellyfin      :8096  (media)        │
                     │                          │    ├── Mail-Archiver :5000  (Gmail archive)│
                     │                          │    └── AdGuard Home  :53    (DNS, host net)│
                     │                          ├── UFW firewall                             │
                     │                          └── OpenSSH                                  │
                     └────────────────────────────────────────────────────────────────────────┘
   LG TV ── home network ──► Jellyfin
```

- **No ports opened on the router.** Remote access goes only through Tailscale.
- Services are reached by name (`server1`) from any device on my tailnet.
- Every tailnet device uses **AdGuard Home on server1 as its DNS server**, so ads and trackers are blocked at home and away.

---

## Hardware

| Component | Details |
|---|---|
| Host | Older Dell laptop (repurposed) |
| Storage | 1 TB SSD (replaced a failing drive) |
| RAM | 14 GB |
| Network | Ethernet (primary) + Wi-Fi (backup), ISP-provided router |
| Clients | Windows 11 PC, Windows coding laptop, iPhone, iPad, LG TV |

---

## Build log

### 1. Diagnosed the original laptop
- Laptop (previously Pop!_OS) was **freezing randomly, even when idle**.
- Ran **Dell ePSA diagnostics** and got error **`2000-0145`** (drive self-test did not complete), so the drive was failing.
- Decided on a **fresh install** instead of cloning the failing drive.

### 2. Replaced the drive
- Installed a replacement **1 TB SSD**.

### 3. Installed the OS
- Created a bootable USB with **balenaEtcher**.
- Installed **Ubuntu 26.04 LTS** with **full-disk encryption (LUKS, passphrase)**.
- Learned: the unlock prompt **times out** if no one enters the passphrase, dropping into dracut emergency mode. Fix: reboot and enter it promptly.

### 4. Basic hardening and server settings
- Enabled **UFW firewall** (default deny incoming; SSH allowed first).
- Enabled **unattended-upgrades** for automatic security patches.
- Set the laptop to **keep running with the lid closed** (`/etc/systemd/logind.conf`).
- Disabled **sleep/suspend** so the server stays online.

### 5. Remote access
- Installed **OpenSSH server** and managed server1 from Windows over SSH.
- Joined all devices to **Tailscale** (private WireGuard-based network).
- **Disabled key expiry** for server1 only; personal devices keep normal expiry.
- Reserved server1's IP addresses in the **router's DHCP** settings.

### 6. Docker + first app: Jellyfin
- Installed **Docker** and **Docker Compose**.
- Deployed **Jellyfin** with a compose file (`~/jellyfin`).
- Opened ports `8096/tcp` and `7359/udp` (auto-discovery) in UFW.
- Connected the **LG TV's Jellyfin app**.

### 7. Photo backup: Immich
- Deployed **Immich** from the official compose file (`~/immich-app`).
- Configured `.env` (time zone, strong database password).
- Enabled a **date-based storage template** (`year/year-month-day`) so files stay organized and usable outside Immich.
- Kept external calls minimal: **version check on, map on, Google Cast off**.
- iPhone app backs up **~8,800 photos and videos** automatically over Tailscale, at home or away.
- Private photos are kept in Immich's **PIN-protected Locked Folder**.

### 8. Email archive: Mail-Archiver
- Gmail storage was nearly full, so I exported Gmail with **Google Takeout (.mbox)**.
- Copied the archive to server1 and run **Mail-Archiver** to **view and search** old email anytime.

### 9. Fixing Tailscale (snap → official package)
- Found that Tailscale had been installed as a **snap** (`/snap/bin/tailscale`).
- That caused **Tailscale SSH sessions to fail** and **updates to break**.
- Replaced it with the **official apt package**, updated to the latest version, and enabled **Tailscale auto-updates**.

### 10. HTTPS for every service
- Enabled **MagicDNS** and **HTTPS certificates** in the Tailscale admin console.
- Used **`tailscale serve`** to put each app behind a real TLS certificate, each on its own HTTPS port:
  ```bash
  sudo tailscale serve --bg --https=443   http://localhost:2283   # Immich
  sudo tailscale serve --bg --https=8443  http://localhost:8096   # Jellyfin
  sudo tailscale serve --bg --https=10000 http://localhost:5000   # Mail-Archiver
  ```
- Browsers now show a padlock instead of "Not Secure," and the Immich iPhone app connects over HTTPS.
- The LG TV keeps using the plain LAN address, since it isn't on Tailscale.

### 11. Version-controlling the homelab with Git
- Set up **Git** on server1 with a private GitHub noreply commit email.
- Created an **Ed25519 SSH key** on server1 and added it to this repo as a **deploy key** (write access to this repo only).
- Cloned the repo to `~/repos/homelab` and edit it from my laptop or desktop with **VS Code Remote-SSH** over Tailscale.
- Every change is logged in [`LOG.md`](LOG.md), committed, and pushed. Details in [`docs/git-setup.md`](docs/git-setup.md).

### 12. Offsite backup to Backblaze B2
- **restic** backs up to a private Backblaze B2 bucket. Everything is **encrypted on server1** before upload, so Backblaze only stores scrambled data.
- Keys and the encryption password live in `/etc/restic` (root only), never in this repo.
- Each night a systemd timer runs [`scripts/server1-backup.sh`](scripts/server1-backup.sh) at about 3:30 AM:
  1. Dumps the Mail-Archiver database with `pg_dumpall` (a consistent copy instead of the live database folder).
  2. Backs up Immich, Mail-Archiver and Jellyfin, skipping what can be rebuilt.
  3. Keeps 7 daily, 4 weekly and 6 monthly snapshots and prunes the rest.
- First backup: about 111 GB. A test restore matched the original exactly.

### 13. Network-wide ad blocking: AdGuard Home
- Freed port 53 on Ubuntu: set `DNSStubListener=no` in `/etc/systemd/resolved.conf`, pointed `/etc/resolv.conf` at `/run/systemd/resolve/resolv.conf` so server1 still resolves names, and restarted `systemd-resolved`.
- Wrote AdGuard's [`docker-compose.yml`](compose/adguard/docker-compose.yml), using the Jellyfin file as a template, and validated it with `docker compose config --quiet`.
- Ran the setup wizard, then put the dashboard behind HTTPS with `tailscale serve` on its own port.
- Set Tailscale DNS to use server1 as the nameserver with **Override DNS servers** on, so every device on the tailnet gets blocking automatically.
- Switched AdGuard to **host networking** so it sees each device's real address (in bridge mode every request showed up as Docker's gateway). Moved its dashboard to port 8080 in `AdGuardHome.yaml`.
- Opened DNS in UFW **only on the Tailscale interface** (least privilege): devices on my Wi-Fi that aren't on Tailscale can't use it.
- Full notes in [`docs/adguard-home.md`](docs/adguard-home.md).

### 14. SSH key authentication (passwords off)
- Made an **Ed25519 key pair** on each computer that manages server1 (desktop and laptop), each with a passphrase and labelled with the computer's name.
- Added each **public key** to `~/.ssh/authorized_keys` on server1. The private keys never leave their computers.
- Turned on Windows' **ssh-agent** on both computers, so the passphrase is typed once instead of on every connection.
- Wrote my own settings file, `/etc/ssh/sshd_config.d/01-pw_auth.conf`, with `PasswordAuthentication no` and `KbdInteractiveAuthentication no`. The `01-` prefix makes it load first, since SSH keeps the first value it finds for each setting.
- Checked it with `sudo sshd -t` before restarting SSH, and kept an SSH session open while testing in a second window.
- Confirmed: key logins work, and a login with no key gets `Permission denied (publickey)` without a password prompt.

### 15. Container updates
- Updated **Immich from v3 to v4** after reading the release notes: changed `IMMICH_VERSION` in `.env`, checked the database image met v4's minimum (VectorChord 0.4), and left the optional PostgreSQL 19 and cache-folder changes for later.
- Updated **Mail-Archiver** (`latest` tag), which included a security fix for the attachment preview.
- Ran a backup first, confirmed each app came back healthy, then removed the old images with `docker image prune`.
- The routine is under [Maintenance](#maintenance).
- Added the compose files for **Immich** and **Mail-Archiver** to [`compose/`](compose/), next to AdGuard's. Checked each line by line first: every password and login comes from the app's `.env` through `${...}` placeholders, and `.env` stays off GitHub.

---

## Services

| Service | Purpose | HTTPS address (Tailscale) | Notes |
|---|---|---|---|
| **Immich** | Photo and video backup (Google Photos alternative) | `https://server1.<tailnet>.ts.net` | iPhone auto-backup, Locked Folder |
| **Jellyfin** | Media server (Netflix-style) | `https://server1.<tailnet>.ts.net:8443` | LG TV app uses the LAN address |
| **Mail-Archiver** | Searchable Gmail archive | `https://server1.<tailnet>.ts.net:10000` | Imported from Google Takeout |
| **AdGuard Home** | DNS ad and tracker blocking | `https://server1.<tailnet>.ts.net:9443` | DNS for all tailnet devices via Tailscale |
| **SSH** | Remote administration | `ssh <user>@server1` | Key-only (Ed25519), via Tailscale |

`tailscale serve status` lists every HTTPS address and the app behind it.

---

## Security

- **Full-disk encryption** (LUKS) protects data if the laptop or SSD is stolen.
- **Encrypted offsite backups** (restic → Backblaze B2), tested with a restore.
- **UFW firewall:** default deny incoming.
- **No public exposure:** no port forwarding; a stray Static NAT rule was found and removed from the router.
- **Tailscale** for all remote access; GitHub account protected with 2FA.
- **SSH key authentication only:** password logins are turned off; each computer has its own passphrase-protected key.
- **HTTPS** with real TLS certificates on every web app, via `tailscale serve`.
- **DNS-level ad and tracker blocking** (AdGuard Home) on every tailnet device, at home and away.
- **Least-privilege firewall rules:** DNS (port 53) is allowed only on the Tailscale interface.
- **Automatic security updates** for Ubuntu and **auto-updates** for Tailscale.
- **Immich Locked Folder** (PIN) for private photos.
- **Dedicated Firefox** (no account sync, Strict tracking protection) for server pages, kept separate from my Google-signed-in browser.
- **Work and personal kept separate:** the work laptop is not on the tailnet.

> **Secrets are never stored in this repo.** No passwords, keys, passphrases, or `.env` contents.

---

## Troubleshooting log

| Problem | Cause | Fix |
|---|---|---|
| Laptop freezing at idle | Failing drive (Dell error `2000-0145`) | Replaced drive, fresh install |
| Dropped into emergency mode on boot | Encryption passphrase prompt timed out | Reboot, enter passphrase promptly |
| Jellyfin container crash-looping | Docker created config folders as root (permission denied) | `chown` folders to UID 1000 |
| TV couldn't reach Jellyfin | Wrong address / network discovery | Used the LAN address with port `:8096`; opened `7359/udp` |
| WinSCP freezing | Installed on the **server** (Wine) instead of Windows | Removed the snap; installed WinSCP on Windows |
| Server went offline overnight | Power button pressed (by my cat) | Run with the lid closed |
| Immich upload timeouts | Server was offline mid-upload | Toggle backup off and on to retry |
| Hidden album showed 0 in Immich | iOS locks the Hidden album behind Face ID | Temporarily disabled the lock, uploaded, moved to Locked Folder |
| SSH "port 22: Permission denied" from coding laptop | A **VPN kill switch** was blocking Tailscale traffic | Split tunneling: excluded `ssh.exe`, VS Code, Firefox |
| Tailscale SSH: authenticated, then "permission denied" | Tailscale installed as a **snap** (sandboxed) | Replaced snap with the official package; disabled Tailscale SSH |
| `tailscale update` failed (`tailscale.list` missing) | Snap install, no apt source | Same as above |
| Backup stopped: "storage cap exceeded" | Backblaze Caps & Alerts limit was too low | Raised the storage, transaction and download caps; reran (restic resumes) |
| Restore said "Restored 0 files" | Typo in the `--include` path (`/` instead of `.`) | Fixed the path |
| Port 53 already in use | Ubuntu's `systemd-resolved` stub listener holds it | `DNSStubListener=no`, re-pointed `/etc/resolv.conf`, restarted `systemd-resolved` |
| Port check for 53 also listed port 5353 | `grep ':53'` without a trailing space also matches 5353 (`avahi-daemon`, local device discovery) | Search for `':53 '` with the space |
| Ads still showing in Safari on iPhone | iOS **Limit IP Address Tracking** sends Safari's tracker lookups through Apple's relay, around AdGuard | Turned it off (Wi-Fi and cellular), plus Safari's Hide IP Address and iCloud Private Relay; also turned off Connectivity Assist. Applied on both iPhones and the iPad |
| Every query in AdGuard showed the same client address | In Docker bridge mode, requests arrived through Docker's gateway | Switched to `network_mode: host`; moved the dashboard to port 8080 |
| AdGuard logged queries but blocked nothing for about 6 hours | Named devices under Client settings with **Use global settings** unchecked, which turned filtering off for those devices | Checked **Use global settings** on every client; blocking resumed right away |
| Key copied to server1, but SSH still asked for the password | Piping the key into `ssh` from PowerShell created an empty `authorized_keys`: the key text never arrived | Copied the `.pub` file with `scp`, then added it with `cat file.pub >> ~/.ssh/authorized_keys` |
| `ssh-keygen` printed "too many arguments" and its help page | Typed `-c` (change an existing key's comment) instead of `-C` (label a new key) | Reran with a capital `-C`; options are case-sensitive |
| `sshd -t`: "no argument after keyword" | A setting in my config file had a name but no value | Added `no` after it; `sshd -t` printed nothing (valid) before restarting SSH |

---

## Maintenance

Update the OS (every week or two; security patches are already automatic):

```bash
sudo apt update          # check for new versions
sudo apt upgrade -y      # install them
```

> Run updates from the laptop's own terminal, or over the home LAN address, so a Tailscale restart doesn't drop the SSH session.

Check containers:

```bash
docker ps                # running containers
docker compose ps        # status of the stack in the current folder
docker logs <name>       # logs for one container
```

Update containers (about monthly; one app at a time):

```bash
sudo systemctl start server1-backup.service   # fresh backup first
cd ~/<app-folder>                             # folder with the app's docker-compose.yml
docker compose images                         # check tags: latest/release follow new versions; a number is pinned
docker compose pull                           # download newer images
docker compose up -d                          # recreate only what changed
docker compose ps                             # every container Up / (healthy)
docker image prune                            # remove old images
```

> **Read the release notes first**, especially for Immich: major versions can need a `.env` or compose change. Immich's version is set by `IMMICH_VERSION` in its `.env`; `pull` stays inside that version. Database images are pinned to a major version (e.g. `postgres:17`) on purpose: a major database jump needs its own upgrade steps.

Backups:

```bash
sudo systemctl list-timers server1-backup.timer                            # next nightly run
sudo bash -c 'source /etc/restic/env && restic snapshots'                  # list backups
sudo bash -c 'source /etc/restic/env && restic restore latest --target /tmp/restore-test --include <path>'   # restore a file
```

DNS (AdGuard Home):

```bash
docker ps --format "table {{.Names}}\t{{.Status}}"   # adguardhome should be Up
sudo ss -tulpn | grep ':53 '                           # what's listening on DNS
```

> **If server1 is down, tailnet devices can't load websites.** Quick fix on one device: turn off **Use Tailscale DNS** in the Tailscale app. For all devices: turn off **Override DNS servers** in the Tailscale admin console → DNS. Turn it back on when server1 is up.

SSH keys:

```bash
cat ~/.ssh/authorized_keys      # keys allowed to log in (one line per computer)
sudo sshd -t                    # check SSH settings for mistakes; no output means valid
```

> **Adding a new computer:** passwords are off, so copy its public key to server1 from a computer that already has access (or at server1's own keyboard), then add it with `cat newkey.pub >> ~/.ssh/authorized_keys`. **Lost or stolen computer:** delete its line from `authorized_keys`.

Free disk space:

```bash
df -h /
```

---

## Roadmap

- [x] **Offsite backup:** restic → Backblaze B2, encrypted and automatic nightly.
- [ ] **Live Gmail sync** into Mail-Archiver, then auto-delete from Gmail (only after offsite backup is in place).
- [x] **HTTPS** for services via Tailscale certificates.
- [x] **Git + GitHub** for documentation, with a running change log.
- [x] **Add sanitized docker-compose files** to a `compose/` folder (no `.env` files or secrets). AdGuard, Immich and Mail-Archiver are in; Jellyfin's can follow when it's back in use.
- [x] **SSH key authentication** instead of passwords.
- [x] **Container updates** routine (Immich, Mail-Archiver; Jellyfin when it's in use).
- [x] **AdGuard Home:** ad and tracker blocking as DNS for all my devices through Tailscale.
- [ ] **Whole-home DNS (optional):** point the router at AdGuard so devices without Tailscale (TV, guests) are covered too. Needs a LAN-only firewall rule, and every device would depend on server1 being up.
- [ ] Possible additions: Vaultwarden (password manager), a dashboard (Dockge or Homepage), monitoring.

---

## Skills practiced

`Linux (Ubuntu)` · `Bash` · `SSH` · `Docker & Docker Compose` · `Networking (DHCP, ports, NAT)` · `Tailscale / WireGuard VPN` · `UFW firewall` · `LUKS disk encryption` · `Hardware diagnostics` · `Troubleshooting & log analysis` · `Self-hosting (Immich, Jellyfin, Mail-Archiver)` · `Security hardening` · `SSH key authentication` · `Git & GitHub` · `Backups (restic, Backblaze B2)` · `systemd timers` · `DNS (AdGuard Home, systemd-resolved)` · `Least-privilege firewall rules`
