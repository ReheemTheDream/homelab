# Gmail Archive Notes (server1)

**Goal:** Free up Google storage (82% full: 12.3 / 15 GB) by moving my Gmail onto my own home server, while still being able to view and search it from any device.

**Started:** Nov 18, 2026
**Last updated:** Dec 30, 2026
**Status:** Mail archived and searchable in Mail-Archiver · Offsite backup to Backblaze B2 (restic) live · HTTPS via Tailscale Serve — next: Gmail cleanup + live sync

---

## Starting point

| Service        | Used    |
|----------------|---------|
| Gmail          | 7.57 GB |
| Google Drive   | 3.03 GB |
| Google Photos  | 1.7 GB  |

- Most large emails (~30 threads over 10 MB) were attachments **I sent**, sitting in my Sent folder.
- Plan: archive everything locally first, *then* delete from Gmail.

---

## Environment

- **server1**: Linux laptop, Ubuntu Desktop 26.04 LTS (disk-encrypted), 1 TB SSD
- **Windows PC**: where the export was downloaded
- **Tailscale**: private network between PC, server1, and iPhone
- **Docker**: v29.1.3 on server1
- **Backups**: restic → Backblaze B2 (encrypted before upload)

---

## Steps completed

### 1. Exported Gmail with Google Takeout
- takeout.google.com → Deselect all → **Mail** only
- Result: one file, `All mail Including Spam and Trash.mbox` (**8.15 GB**)
- `.mbox` = every email + attachment in one large text file

### 2. Kept the export out of OneDrive
- OneDrive started syncing the file → paused sync, moved it back to `Downloads`
- Why: free OneDrive is 5 GB (file wouldn't fit), and the goal is to keep my data off third-party clouds

### 3. Created the archive folder on server1
```bash
mkdir -p ~/archive/gmail
```
- `-p` creates parent folders if missing, no error if it already exists

### 4. Copied the .mbox from the PC to server1 (run in PowerShell on the PC)
```powershell
scp -o ServerAliveInterval=15 "$HOME\Downloads\<file>.mbox" <user>@<server1-tailscale-ip>:~/archive/gmail/gmail-2026-11.mbox
```
- `scp` = secure copy over SSH
- Quotes needed because the filename has spaces
- Renamed on arrival to `gmail-2026-11.mbox` (no spaces = easier on Linux)
- `-o ServerAliveInterval=15` = checks the connection every 15s so a dropped link errors out instead of hanging

### 5. Verified the copy (on server1)
```bash
ls -l ~/archive/gmail
```
- `-l` (lowercase L) = long listing, shows exact size in bytes
- Size matched the original exactly: **8,147,951,019 bytes**

**Archive location:** `/home/<user>/archive/gmail/gmail-2026-11.mbox`

### 6. Created the homelab project folder (for GitHub)
```bash
mkdir -p ~/homelab/mail-archiver
cd ~/homelab/mail-archiver
```

### 7. Created `.env` for secrets (never committed to GitHub)
```bash
echo "DB_PASSWORD=$(openssl rand -hex 24)" > .env
nano .env   # added ADMIN_USER and ADMIN_PASSWORD
```
- `openssl rand -hex 24` = random 48-char password (letters a–f + digits, no special chars to break config)
- `>` = write output to a file instead of the screen
- Avoid `$ ; " '` and spaces in `.env` values
- See [`.env.example`](.env.example) for the variable names (fake values only)

### 8. Wrote `docker-compose.yml` (safe for GitHub — secrets come from `.env`)
- See [`docker-compose.yml`](docker-compose.yml)
- Two containers: `mailarchive-app` (web UI, port 5000) + `postgres` (database)
- `${DB_PASSWORD}` etc. pulled from `.env`
- `~/archive/gmail` mounted **read-only** (`:ro`) so the app can't modify the original `.mbox`
- `restart: always` = comes back after reboot
- `depends_on` + `healthcheck` = app waits until the database is ready

Validated without printing secrets:
```bash
docker compose config --quiet
```

### 9. Started the stack
```bash
docker compose up -d   # -d = run in background
docker compose ps      # both containers Up, postgres (healthy)
```
- Web UI (originally): `http://<server1-tailscale-ip>:5000` (reachable from PC + iPhone over Tailscale)
- Now served over **HTTPS with Tailscale Serve** (see below)
- First login forced a password change → saved in password manager

### 10. Imported the mailbox
- Created an **Import Only** account ("Gmail Archive") — doesn't connect to Google
- Pulled the `.mbox` from server1 to a second PC (`scp` in reverse), then uploaded via the MBox Import page
- Upload limit set by `Upload__MaxFileSizeGB=10` (file was 7.6 GiB)

**Result (42 min):**

| Imported | Duplicates skipped | Failed | Malformed |
|---|---|---|---|
| 94,333 | 679 | 19 (0.02%) | 0 |

- Search tested: old (2021) and recent emails open with attachments
- Failed emails still exist in Gmail and the `.mbox` — nothing lost
- Log review of the 19 failures: _TODO: what the logs showed_

### 11. Switched to HTTPS (Tailscale Serve)
- Mail-Archiver (along with my other server1 web apps) is now reached at an HTTPS `*.ts.net` address on my tailnet instead of plain `http://<ip>:5000`
- Traffic stays inside Tailscale; nothing is exposed to the public internet

### 12. Offsite backup: restic → Backblaze B2
- Private B2 bucket + an application key limited to that bucket
- restic encrypts on server1 before upload, so Backblaze can't read the mail
- Runs automatically (hands-off)
- Backup covers: `~/archive/gmail/`, `~/homelab/mail-archiver/` (incl. `.env`), and a `pg_dump` export of the database — **not** the live `postgres-data/` folder
- Restore test: _TODO: what I restored, and how I confirmed it matched_

### 13. Updated Mail-Archiver (Dec 30, 2026)
- Image `s1t5/mailarchiver:latest`, so no file to edit: `docker compose pull`, then `docker compose up -d`, from `~/homelab/mail-archiver`
- Read the release notes first: no breaking changes
- Notable for me: a **security fix** for the attachment preview (a crafted attachment file name could run script in the browser), and a faster archive list on large archives (new database indexes, added automatically on first start)
- The retention and sync fixes apply to live IMAP sync, which I don't use yet (import-only account)
- The database stays on `postgres:17-alpine`: `pull` only brings 17.x fixes, never a major version jump
- Ran a backup first; both containers came back `(healthy)`; old images removed with `docker image prune`

---

## Troubleshooting log

| Problem | Cause | Fix |
|---|---|---|
| Thunderbird not in iPhone App Store | No iOS release yet; iPhone apps can't open `.mbox` anyway | Use a desktop app or a self-hosted web viewer |
| Couldn't find the file in `C:\scripts` | Move hadn't completed / OneDrive was syncing it | Paused OneDrive, kept file in `Downloads` |
| Transfer froze at 6% and again at 75% | Unstable Wi-Fi at a family member's home (traffic going over the internet via Tailscale) | Added `ServerAliveInterval`; reran at home |
| Suspected screen saver/power saving | Ruled out: Wi-Fi adapter already on Maximum Performance | Set sleep/screen-off to Never during transfers |
| Slow transfer (~3.9 MB/s) | Remote network | At home on LAN: ~10x faster (Tailscale connects directly on the same network) |
| `docker compose config` warned variables "not set" | `docker-compose.yml` was created in `~` instead of the project folder, so `.env` wasn't found | `mv` the file into `~/homelab/mail-archiver/` and run compose from there |
| `.mbox` not on the PC I was using | File only existed on the other PC + server1 | Pulled it from server1 with `scp` — no cloud needed |
| Import progress showed 100% early | App estimated ~28.5k emails from a sample; real count was ~95k | Track the "File: X GB of Y GB" line instead |

---

## Lessons learned
- `scp` restarts from 0% if interrupted — fine for one-off copies; `rsync` can resume (future improvement)
- Always verify byte size after a large copy before deleting the original
- Keep at least 2 copies before deleting anything from Gmail (PCs + server1 + Backblaze B2 offsite)
- Back up a database with an export (`pg_dump`), not by copying its live files
- Keep secrets in `.env` and out of Git with `.gitignore`

---

## Next steps
- [x] Create `.env` and `docker-compose.yml`
- [x] Deploy Mail-Archiver with Docker Compose
- [x] Import `gmail-2026-11.mbox`
- [x] Access over Tailscale
- [x] Check logs for the 19 failed emails
- [x] Backblaze B2 offsite backup (restic)
- [x] HTTPS via Tailscale Serve
- [x] Confirm the B2 backup includes the mail archive paths + a `pg_dump` export, and test a restore
- [ ] Clean up Gmail: `larger:10M`, old promotions/social, empty Trash
- [x] Create Gmail labels/filters (Legal, Finance, Car, Receipts…) for organization
- [ ] Live IMAP sync from Gmail (app password + 2FA) with auto-delete after ~1 year (Gmail IMAP setting: expunged → Trash/Delete forever)
- [x] `~/homelab` repo published to GitHub
- [x] Confirm `.gitignore` covers `.env`, `postgres-data/`, `data-protection-keys/`

## Organizing the archive
- Now: use search filters as "buckets" (sender domain, date range, has attachments)
- Later: Gmail labels → appear as folders through the live IMAP sync

