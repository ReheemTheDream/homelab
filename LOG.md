# Homelab log

A running record of what I've done on server1, **newest first**.
Each entry: what changed, and anything worth remembering next time.

---

## 2026-12-30: Container updates (Immich v4, Mail-Archiver)
- Checked which containers had updates: Immich and Mail-Archiver. Skipped Jellyfin, since it isn't in use right now.
- Ran a backup first with `sudo systemctl start server1-backup.service`.
- **Immich v3 → v4:** read the release notes first. Most of it was for developers. What applied to me: the phone app had to be on v3 or newer (it already was), and the database image needed VectorChord 0.4 or newer. Changed `IMMICH_VERSION=v3` to `v4` in `.env`, then `docker compose pull` and `docker compose up -d`. The logs showed `Immich Microservices is running [v4.0.1]` with no warnings or errors.
- Left the optional parts of v4 for later: the PostgreSQL 19 upgrade and the new `/cache` folder.
- **Mail-Archiver:** on the `latest` tag, so no file to edit. Its release notes had no breaking changes and included a security fix for the attachment preview. Pulled and restarted; both containers came back `(healthy)`, and the Postgres container also picked up a 17.x fix.
- Removed the old images with `docker image prune`.
- After the update, Mail-Archiver required a password change (its new security fix no longer lets the first-login change be skipped, including with 2FA). The page looped at first; once it went through, I saved the new password in my password manager.
- **Compose files in the repo:** copied Immich's and Mail-Archiver's `docker-compose.yml` into `compose/immich/` and `compose/mail-archiver/` with `mkdir -p` and `cp`. Read each one first for typed-in secrets: all passwords and logins are `${...}` placeholders filled in from `.env`, which never goes to GitHub.

**Lessons**

- The tag decides what `pull` does: `latest` or `release` follows new versions, a number like `v3` stays inside that version, and `postgres:17-alpine` only gets 17.x fixes, never a major jump.
- With `IMMICH_VERSION=release`, a routine `pull` would jump to a new major version without warning. A pinned version means I choose when.
- Reading a log line: container | process | time | level | part of the app | message. `LOG` is normal; look for `WARN` and `ERROR`.
- Updating a container doesn't touch my data: photos, mail and settings live in the mapped volumes, not inside the container.
- Noticed Mail-Archiver's port 5000 is published on `0.0.0.0`, so devices on my home Wi-Fi can reach it over plain HTTP (Docker's ports skip UFW). It still needs my login and 2FA. Possible fix later: bind it to `127.0.0.1`, since I use the `tailscale serve` address anyway.
- A space splits a command into separate pieces: `mkdir -p ~/homelab/compose/mail archiver` made two folders, `mail` in the wrong place and `archiver` in whatever folder I was in. Folder names use dashes (`mail-archiver`), and the full path starts with `~/repos/homelab`.
- `cp` into a folder that doesn't exist fails with "Not a directory". Make the folder first.
- `rmdir` only removes **empty** folders, which makes it a safe way to clean up a mistake. "No such file or directory" afterwards just means it's already gone.
- Compose syntax: `${IMMICH_VERSION:-release}` means use the `.env` value, or `release` if it isn't set. An image ending in `@sha256:...` is pinned to one exact build. `redis-cli ping | grep -q PONG || exit 1` passes the answer to `grep`, which checks it quietly for `PONG`; `||` runs `exit 1` (unhealthy) only if it wasn't there.

## 2026-12-28: SSH key authentication (passwords off)
- Made an **Ed25519 key** on MYCPU (`ssh-keygen -t ed25519 -C "mycpu"`) and on the forpowershell laptop (`-C "forpowershell"`), each with a passphrase saved in my password manager. The private key stays on its computer; only the public key (`.pub`) goes to server1.
- Added each public key to `~/.ssh/authorized_keys` on server1, then tested: SSH asked for the key's passphrase instead of my server password.
- Turned on Windows' **ssh-agent** on both computers (admin PowerShell: set the service to Automatic and start it, then `ssh-add` in a normal window), so I type the passphrase once.
- Wrote `/etc/ssh/sshd_config.d/01-pw_auth.conf`: a comment, `PasswordAuthentication no` and `KbdInteractiveAuthentication no`. The folder was empty, but the `01-` prefix keeps my file first if another one shows up, since SSH keeps the first value it finds.
- `sudo sshd -t` checked the file before anything changed. Restarted SSH with `sudo systemctl restart ssh`, keeping one session open as a safety line.
- Tested from a second window: my key logs in, and `ssh -o PubkeyAuthentication=no` gets `Permission denied (publickey)` with no password prompt.
- Rebooted server1 to finish pending updates ("System restart required").
- Tested the laptop and VS Code Remote-SSH from both computers: all log in with their keys, no password.
- Optional next step: limit port 22 in UFW to the Tailscale interface, like port 53.

**Lessons**

- Piping the key into `ssh` from PowerShell left an **empty** `authorized_keys` (the key text never arrived). Copying the `.pub` file with `scp` and adding it with `cat file.pub >> ~/.ssh/authorized_keys` worked. `>>` adds to the end; `>` would erase the file.
- Options are case-sensitive: `ssh-keygen -c` changes an existing key's comment, `-C` labels a new key. The wrong one printed "too many arguments" and made no key.
- In a config file, a line starting with `#` is only a note. A setting is `Name value` on its own line, with no `#`.
- `sudo sshd -t` printing nothing means the config is valid. It caught a setting with no value ("no argument after keyword") before it could stop SSH from starting.
- Restarting SSH doesn't drop sessions that are already open, so keeping one open while testing means a bad change can always be undone.

## 2026-12-27 Habitat (virtual pet monitor for server1)
- Replaced the "Your monsters" list under the world with pop-up monster cards. Tapping a monster flips its card into view inside the habitat: name, HP, an animated portrait, service and type, a signature ability describing what the service does, current status, growth and bond bars, the containers or units behind it, and flavour text. The card is coloured by type and updates live.
- Updated the habitat README with a Monster cards section.

**Git**

- `git pull` failed with "divergent branches": GitHub had commits the server1 copy didn't, and server1 had commits GitHub didn't. Fixed it with `git pull --rebase origin main`, then pushed.
- Checked each side first with `git log --oneline HEAD..origin/main` (on GitHub only) and `git log --oneline origin/main..HEAD` (on server1 only).

**Lessons**

- A rebase replays my local commits on top of the ones from GitHub, which keeps the history in a straight line. `git rebase --abort` undoes it if it goes wrong.
- `git config pull.rebase true` makes rebase the default for this repo, so VS Code's Sync button won't stop on this again.
- Files copied from the laptop come from the laptop's own Downloads folder, so download the latest versions there first.


## 2026-12-16: AdGuard Home, part 3 (client names, filtering fix)
- Learned to read the dashboard: DNS queries are every name lookup my devices make (one web page can trigger dozens). About 12% of my lookups were being blocked as ads and trackers.
- Named my devices under **Settings → Client settings** so the dashboard shows names instead of bare Tailscale IPs.
- **Problem:** ads showed on a gaming site, and the dashboard showed queries still coming in but **no blocks for about 6 hours**.
- Cause: I'd added the clients with **Use global settings** unchecked. That gives a device its own settings, and filtering was off in them, so its lookups went through unfiltered.
- Fix: checked **Use global settings** on every client. Blocks started showing up right away.
- Lesson: when a setting change "works" but the numbers drop to zero, check the last thing I changed first. The **Check the filtering** box (bottom of Filters → Custom filtering rules) tests one domain, e.g. `doubleclick.net`.

## 2026-12-15: Habitat (virtual pet monitor for server1)

- Moved the habitat into the homelab repo (`~/homelab/habitat`) and left a link at `~/habitat`, so updates land in the repo.
- Backups: the habitat now finds the restic backup timer (`server1-backup.timer`) on its own and gave it a squirrel egg (Stashtail line). It walks to the hut during a backup, cheers when it finishes, and gets sick if a backup fails or is more than 36 hours old.
- Fixed a false match: Ubuntu's own `dpkg-db-backup.timer` got an egg because its name contains "backup". System timers are now skipped, and that egg was removed.
- AdGuard Home's monster changed from a copy of Postmole into its own hedgehog species (Quillguard line). New services without a designed species now get a mystery egg instead of a look-alike.
- Scenery: added a driveway with a red sports car next to the hut, and a plane that tows a "ReheemTheDream" banner across the sky. Monsters now follow each other less and spread out more.
- Status: the five original monsters are Scouts; AdGuard's is a Hatchling; the backup egg hatches tomorrow.

**Lessons**

- `scp` has to run from PowerShell on mycpu, not from inside an SSH session on server1. If the prompt says `server1@server1`, I'm on the server.
- To confirm an update reached the server, `grep -c` for a word that only exists in the new file. 0 means it never arrived.
- A stuck terminal can make a copy silently fail; opening a fresh one fixed it.

## 2026-12-12: AdGuard Home, part 2 (phone ads, host networking, firewall)
- **Ads still showed in Safari on my iPhone** even though Tailscale was connected. (iPhones with the Dynamic Island don't show a VPN icon in the status bar, so check the Tailscale app instead.)
- Cause: iOS **Limit IP Address Tracking** was on. It sends Safari's tracker and ad lookups through Apple's relay, which skips AdGuard. Turned it off for Wi-Fi and cellular, set Safari's **Hide IP Address** to off, turned off **iCloud Private Relay** where it was on, and turned off **Connectivity Assist** (iOS itself warns it can interfere with ad blockers). Ads stopped. Applied the same settings on both iPhones and the iPad.
- Noticed every request in AdGuard's Query log showed the same client: Docker's internal gateway address. In bridge mode with a `ports:` list, requests reached AdGuard through Docker's gateway, so it couldn't tell devices apart.
- Switched to **`network_mode: host`** and removed the `ports:` block. With AdGuard stopped (it rewrites its config while running), changed the dashboard address in `conf/AdGuardHome.yaml` from port 80 to **8080** so the HTTPS address keeps working.
- Host mode goes **through UFW** (Docker's published ports skip it), so DNS needed a firewall rule. Chose the least-privilege version: `sudo ufw allow in on tailscale0 to any port 53`. Only tailnet devices can use AdGuard; guests on my Wi-Fi can't.
- Restarted AdGuard: the Query log shows each device's real Tailscale address again.
- Decided to keep **Override DNS servers** on with no fallback nameserver for now. If server1 is down: turn off **Use Tailscale DNS** on the device, or Override DNS servers in the admin console.
- Copied my compose file into the repo at `compose/adguard/docker-compose.yml`.

## 2026-12-11: Updates, restart and AdGuard Home, part 1
- Installed pending Ubuntu updates. Some stayed listed as "deferred due to phasing" (Ubuntu rolls those out gradually; they install on their own). Rebooted to finish the updates and checked that every container came back up.
- **Freed port 53** for AdGuard: `systemd-resolved`'s stub listener was holding it.
  - Set `DNSStubListener=no` in `/etc/systemd/resolved.conf`.
  - Re-pointed `/etc/resolv.conf` to `/run/systemd/resolve/resolv.conf` so server1 still resolves names (nightly backups need DNS).
  - Restarted `systemd-resolved`, confirmed port 53 was free with `ss`, and confirmed DNS still worked with `ping`.
  - Gotcha: `grep ':53'` without a trailing space also matches port 5353 (`avahi-daemon`).
- **Wrote AdGuard's `docker-compose.yml`**, using my Jellyfin compose file as a template, and validated it with `docker compose config --quiet`.
- Ran the setup wizard (kept the container's own ports 80 and 53; the addresses the wizard lists are Docker-internal and not what devices use).
- Put the dashboard behind **HTTPS** with `tailscale serve --bg --https=9443 http://localhost:8080`.
- Set **Tailscale DNS**: server1's Tailscale IP as a custom nameserver, **Override DNS servers** on, MagicDNS still on. Queries from my devices started showing up and getting blocked.
- Left the router's DNS alone for now: pointing the whole home at server1 means every device loses DNS whenever server1 is down.

## 2026-12-10: Offsite backup to Backblaze B2
- Made a fresh Backblaze application key (the old secret wasn't saved) and stored both values in my password manager.
- Wrote `/etc/restic/env` (keys, repository location, password-file path) and generated a random encryption password into `/etc/restic/password`. Both are `chmod 600`, root only. The password is also saved in my password manager: without it the backups can't be opened.
- Ran `restic init` to create the encrypted repository in the bucket.
- Mail-Archiver keeps all email in PostgreSQL, so the backup makes a clean `pg_dumpall` dump each night instead of copying the live database folder. Immich already makes its own nightly dumps in `library/backups`.
- Backed up Immich, Mail-Archiver and Jellyfin, skipping what can be rebuilt (thumbnails, encoded video, raw database folders, Jellyfin cache).
- First run stopped with **"storage cap exceeded."** Fix: raised the Backblaze Caps & Alerts limits (storage, transactions, download). Restic resumed where it left off.
- First backup: **11,057 files, ~111 GB**, snapshot `42ba0fa2`. Storage cost is roughly $0.70/month.
- Nightly schedule: systemd timer at ~3:30 AM, keeping 7 daily, 4 weekly and 6 monthly snapshots.
- **Restore test passed:** restored a file to `/tmp/restore-test` and `diff` showed it identical to the original.
- To do: restart server1 to finish pending updates.

## 2026-12-09: Roadmap
- Added AdGuard Home to the roadmap after browsing other homelabs. Looked at Syncthing and a local external-drive backup; passed on both for now.
- Started the AdGuard prep: `systemd-resolved` holds port 53, so its stub listener has to be turned off first.

## 2026-12-06: Git and GitHub for the homelab
- Created the `homelab` repo on GitHub.
- Set Git's name and a private GitHub **noreply** email on server1.
- Created an Ed25519 SSH key on server1 and added it as a **deploy key** with write access (this repo only).
- Cloned the repo to `~/repos/homelab`. Note: `~/homelab` already holds the Mail-Archiver app, so the repo lives in `~/repos/` instead.
- Connected **VS Code Remote-SSH** from my laptop. With my VPN on, the `server1` name doesn't resolve, so the SSH config uses the **Tailscale IP** instead.
- Added `LOG.md`, `docs/git-setup.md` and `.gitignore`.

## 2026-12-02: HTTPS and account security
- Turned on **2FA** for GitHub (authenticator app) and saved the recovery codes off the phone.
- Enabled **MagicDNS** and **HTTPS certificates** in Tailscale.
- Served Immich (443), Jellyfin (8443) and Mail-Archiver (10000) over HTTPS with `tailscale serve`.
- Switched the Immich iPhone app to the HTTPS address. The LG TV stays on the LAN address.
- Cat stepped on the keyboard and turned on zoom and the screen reader: `Super+Alt+8` and `Super+Alt+S` turn them off.

## 2026-11-30: Documentation
- Wrote the first version of this repo's README.

## Late November: Email archive
- Gmail storage was nearly full. Exported Gmail with **Google Takeout** (.mbox).
- Copied the archive to server1 and set up **Mail-Archiver** to view and search it.
- Turned on 2FA in Mail-Archiver.

## 2026-11-22: Tailscale fixes
- Found Tailscale was installed as a **snap**, which broke Tailscale SSH sessions and updates.
- Replaced it with the official apt package, updated to the latest version, and turned on **auto-updates**.
- Turned off Tailscale SSH. Normal SSH with a password works from every device.
- Installed 43 pending Ubuntu updates.

## 2026-11-14: Offsite backup prep (paused)
- Created a Backblaze B2 account, a private bucket and an application key.
- Installed **restic** on server1 and made `/etc/restic`.
- Paused: photos are still on the iPhone and iCloud. Resume before deleting anything from them.

## 2026-11-09: Immich polish
- Moved hidden photos into Immich's PIN-protected **Locked Folder**.
- Turned on album sync for phone albums.
- Fixed upload timeouts after the server went offline (toggle backup off and on).
- Set up a separate Firefox for server pages (no account, Strict tracking protection).

## 2026-11-08: Photo backup with Immich
- Deployed **Immich** with Docker Compose (`~/immich-app`).
- Set the time zone and a strong database password in `.env`.
- Chose a date-based storage template.
- Connected the iPhone app; backup of about 8,800 photos and videos started.

## 2026-11-07: Server build day
- Swapped in the replacement 1 TB SSD.
- Installed **Ubuntu 26.04 LTS** with full-disk encryption.
- Turned on the UFW firewall, unattended security upgrades and lid-closed operation.
- Set up **SSH** from my Windows PC and **Tailscale** on all my devices; disabled key expiry for server1.
- Installed Docker and deployed **Jellyfin**; connected the LG TV app.
- Reserved server1's addresses in the home router. Removed a Static NAT rule that shouldn't have been there.

## 2026-11-04: Diagnosis
- The old Pop!_OS laptop was freezing at random, even when idle.
- Dell diagnostics showed error `2000-0145`: the drive was failing.
- Decided on a fresh install on a replacement SSD.
