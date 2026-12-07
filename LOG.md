# Homelab log

A running record of what I've done on server1, **newest first**.
Each entry: what changed, and anything worth remembering next time.

---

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
