# Homelab log

A running record of what I've done on server1, **newest first**.
Each entry: what changed, and anything worth remembering next time.

---

## 2026-12-10: Offsite backup to Backblaze B2 (done)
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
