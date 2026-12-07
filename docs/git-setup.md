# Git setup for this repo

How this repo is set up on server1, and the everyday routine for updating it.

---

## How it fits together

```
Laptop or desktop (VS Code) ── Remote-SSH over Tailscale ──► server1: ~/repos/homelab ── git push ──► GitHub
```

- There is **one copy** of the repo, on server1. I edit it from whichever computer I'm on, so there's nothing to keep in sync.
- server1 pushes to GitHub with its own SSH key.

| Term | Meaning |
|---|---|
| **repo** | A folder that Git tracks |
| **commit** | A saved snapshot, with a short note about what changed |
| **push** | Upload new commits to GitHub |
| **pull** | Download new commits from GitHub |
| **clone** | Copy a repo from GitHub onto a computer for the first time |

---

## One-time setup (done 2026-12-06)

### 1. Identity for commits
```bash
git config --global user.name "ReheemTheDream"
git config --global user.email "<id>+ReheemTheDream@users.noreply.github.com"
```
- The email is GitHub's private **noreply** address (GitHub → Settings → Emails → "Keep my email addresses private"), so my real email never appears in public commits.
- "Block command line pushes that expose my email" is also on.

### 2. SSH key for server1
```bash
ssh-keygen -t ed25519 -C "server1-homelab"
cat ~/.ssh/id_ed25519.pub
```
- The **private** key (`~/.ssh/id_ed25519`) never leaves server1.
- The **public** key (`.pub`) was added to this repo as a **deploy key** with write access: repo → Settings → Deploy keys. A deploy key only works for this one repo, not my whole GitHub account.
- Test the connection: `ssh -T git@github.com` should answer "Hi ReheemTheDream/homelab!"
- If server1 is ever rebuilt: make a new key, add it as a new deploy key, and delete the old one. Nothing needs to be backed up.

### 3. Clone
```bash
git clone git@github.com:ReheemTheDream/homelab.git ~/repos/homelab
```
- Use the **SSH** address (`git@github.com:...`), not the `https://` one.
- `~/homelab` already holds the Mail-Archiver app, so the repo lives in `~/repos/`.

### 4. VS Code Remote-SSH
- Install the **Remote - SSH** extension (by Microsoft).
- SSH config at `C:\Users\<me>\.ssh\config`:
  ```
  Host server1
      HostName <server1's Tailscale IP>
      User <user>
  ```
- I use the Tailscale IP instead of the `server1` name because my VPN overrides DNS. If Tailscale is ever reinstalled on server1, its IP changes: update `HostName` from the Tailscale Machines page.
- Connect: F1 → **Remote-SSH: Connect to Host** → server1, then **File → Open Folder** → `/home/<user>/repos/homelab`.

---

## Everyday routine

**In VS Code (easiest):**
1. Edit files and save.
2. Add an entry to `LOG.md`.
3. **Source Control** panel → type a short message → **Commit**.
4. Click **Sync Changes** (or **Push**) to send it to GitHub.

**In the terminal:**
```bash
git status                      # see what changed
git add .                       # stage everything that changed
git commit -m "Short note"      # save a snapshot
git push                        # upload to GitHub
```

Good commit messages say what changed, in a few words: *"Add HTTPS setup to docs,"* *"Log Immich update."*

---

## Rules for this repo

- **Never commit secrets:** no `.env` files, passwords, keys, recovery codes or tokens. `.gitignore` blocks the common ones, but check `git status` before committing.
- **No personal data:** no photos, email archives, databases or media.
- Use `server1` and `<tailnet>` in docs instead of real IP addresses or my tailnet name.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `fatal: destination path ... already exists` | The folder is already there. Check it with `ls -a`; clone to a different path instead of deleting it. |
| VS Code can't connect to `server1` | Try `ssh <user>@server1` in PowerShell. If the name fails with the VPN on, use the Tailscale IP in the SSH config. |
| `Permission denied (publickey)` on push | Run `ssh -T git@github.com`. If it fails, check that the deploy key is still on GitHub with write access. |
| Push rejected for exposing an email | `git config --global user.email` must be the noreply address. |
