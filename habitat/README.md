# server1 habitat

A little virtual world where every service on my home server lives as a monster.

Each monster starts as an egg. While its service keeps running, the egg hatches
and the monster grows up and evolves. When a service crashes, its monster
faints, and that time doesn't count toward growing. The monsters eat, nap,
play, make friends and can even have children. The world around them reacts
to the server too: CPU load sets the weather, free disk space is the food
supply, day and night follow the clock, and the seasons follow the calendar.

It runs on **server1**, an old laptop running Ubuntu 26.04 that hosts my
homelab, and I open it from my PC and iPhone over Tailscale.

## The monsters

Every kind of service has its own species, designed around what it does.

| Service | Type | Egg → Hatchling (day 1) → Scout (day 7) → Guardian (day 30) | What it is |
| --- | --- | --- | --- |
| Jellyfin | Fire | Reelfox egg → Reelkit → Reelfox → Blazereel | A fire fox with a film-reel emblem |
| Immich | Flying | Flashwing egg → Flashling → Flashwing → Shutterhawk | A bird with a camera-lens eye |
| Mail-Archiver | Ground | Postmole egg → Postpup → Postmole → Vaultmole | A mole that carries the mail |
| Tailscale | Electric | Linkwisp egg → Sparkwisp → Linkwisp → Meshwraith | A glowing wisp with network nodes |
| SSH | Water | Shellby egg → Shellbit → Shellby → Terminox | A turtle with `>_` on its shell |
| AdGuard Home (or Pi-hole) | Steel | Quillguard egg → Quilbit → Quillguard → Bastionhog | A hedgehog whose shield blocks ads |
| Backups (restic, Kopia, Borg, Duplicati) | Cloud | Stashtail egg → Stashling → Stashtail → Nimbuhoard | A squirrel that stashes acorns (data) in its cloud tail |

A new service that doesn't match any species gets a **mystery egg** marked
with "?". It waits as an egg (its growth still counts) until a species is
designed for it, so no two services end up looking alike.

All monsters are original designs, drawn in code on an HTML canvas.

## Monster cards

Tap or click any monster in the world and its card flips into view, right in
the habitat: its name and HP, a big animated portrait, its service and type,
its signature ability (what the service does for me), how it's feeling and
why, how close it is to evolving, its closest friend, the containers or units
behind it (and its last backup, for the backup monster), and a short flavour
text. Tap the ×, an empty spot or press Esc to put it away. The card updates
live while it's open.

## Life in the meadow

Hatched monsters live their own little lives:

- **Eating:** they walk to bushes and eat the berries. Berries grow back faster when there's plenty of free disk space.
- **Drinking:** they drink at the pond, or slide on it when it's frozen in winter.
- **Napping:** at night they nap under the trees or by the hut.
- **Playing:** friends chase each other for a bit, with seasonal extras: kicking up leaves in fall, snowball fights in winter.
- **Wandering:** they head for open space, so they spread out across the meadow instead of clumping together.
- **Speech bubbles** show what they're up to: hearts, music notes, berries, "Zz".

## Friendships and families

- **Friendships:** every pair of monsters has a bond that grows while both of their services run at the same time, and fades a little when one is down and leaves the other alone. Levels go Stranger → Buddy (about 2 days) → Friend (about 5 days) → Best friend (about 10 days). The Friendships panel under the world shows every pair.
- **Children:** when a new service appears and two monsters are best friends, both Scouts or older and both running, the new egg is their child. It keeps its service's species, but inherits a feature from one parent (a flame tail, wings, a shell, antennae, an envelope, quills or a cloud tail), an accent colour from the other, and a second type from both:

  | Parents | Inherited type |
  | --- | --- |
  | Fire + Water | Steam |
  | Fire + Ground | Magma |
  | Fire + Electric | Plasma |
  | Fire + Flying | Solar |
  | Water + Ground | Swamp |
  | Water + Electric | Storm |
  | Water + Flying | Mist |
  | Ground + Electric | Magnet |
  | Ground + Flying | Dust |
  | Electric + Flying | Thunder |

  Each pair of best friends has one child. If no pair qualifies, the egg is wild.

## Backups

The backup monster watches the backup job itself, not just whether it's scheduled:

- **While a backup runs,** it walks to the server hut with an upload bubble, and its card says "Backing up now".
- **When a backup finishes,** it cheers and Recent events logs "finished a backup". The card shows when the last good backup was.
- **If a backup fails,** or none has succeeded in 36 hours, it gets sick until the next good one.

The last good backup is remembered in `state.json`, so it survives reboots.

## How the world reads the server

| On the server | In the habitat |
| --- | --- |
| A service is running | Its monster walks around and its HP fills up |
| Part of a service has a problem (a helper container stopped, or a health check failing) | Its monster feels sick: it slows down and sweats |
| A service stops or crashes | Its monster faints (an egg goes cold) and its HP drains until it's back |
| A new service appears | An egg appears, possibly the child of two best friends |
| Days a service has been running | Growth: hatches on day 1, Scout on day 7, Guardian on day 30 |
| Services running side by side | Friendships grow |
| A backup runs, finishes or fails | The backup monster works, cheers or gets sick |
| CPU load | Weather: sunny, cloudy, rain, thunderstorm (snow and snowstorms in winter), and more chimney smoke |
| Temperature above about 75°C | A heat wave |
| Free disk space | Grass, flowers and berries; a nearly full disk leaves the monsters hungry |
| Any service down | The light on the server hut blinks red |
| Time of day | Day and night |
| The date | Seasons: blossoms in spring, golden leaves and pumpkins in fall, snow, bare trees, a snowman and a frozen pond in winter |

## Scenery

- **Seasons** follow the calendar (northern hemisphere). To preview one, add `?season=spring`, `?season=summer`, `?season=fall` or `?season=winter` to the end of the habitat's address.
- **The driveway** next to the hut has a red mid-engine sports car (an original design). To recolour it, change `CAR_COLOR` in `index.html`.
- **A banner plane** flies across the sky about every 75 seconds towing a **ReheemTheDream** banner. It stays grounded in storms. The text and timing are `BANNER` and `PLANE_EVERY` in `index.html`.

## How it works

```
 browser (PC / iPhone)
        │  HTTPS over Tailscale
        ▼
 tailscale serve :8099 ──► server.py on 127.0.0.1:8099
                              ├─ GET /            → index.html (the habitat)
                              └─ GET /api/status  → JSON snapshot
                                     ▲ refreshed every 5 seconds from:
                                     ├─ Docker socket (read-only GET requests)
                                     ├─ systemctl show / list-units (Tailscale, SSH, backup timers)
                                     └─ /proc and /sys (CPU, memory, uptime, temperature)
```

- **Python standard library only.** Nothing to `pip install`.
- **Read-only.** It never starts, stops or changes a container or service.
- **Private.** It listens only on `127.0.0.1`. Tailscale serve makes it reachable, and only from devices on my tailnet.
- **Remembers.** Growth, friendships, families, backup history and the event log are saved in `/opt/habitat/state.json`, so they survive reboots and updates.

## Files

| File | What it is |
| --- | --- |
| `server.py` | Checks the server, keeps the monsters' records and serves the page |
| `index.html` | The habitat: the world, the monsters, the panels |
| `config.json` | The starting monsters and the settings |
| `install.sh` | Copies everything to `/opt/habitat` and sets up the `habitat` systemd service |

## Install

From PowerShell on my PC, copy the project folder to server1:

```
scp -r habitat server1@server1:~/
```

`scp` copies files over SSH, and `-r` copies the whole folder. Then on server1:

```
cd ~/habitat
```

```
sudo python3 server.py --check
```

`--check` takes one reading and prints a table of every monster instead of
starting the website. Every monster should say `up` (as eggs at first). If one
says `missing`, its container is named differently; the bottom line lists
containers that have no monster yet.

```
sudo bash install.sh
```

The installer copies the files to `/opt/habitat` and creates a systemd service
called `habitat` that starts now, on every boot, and again if it ever crashes.

```
curl -s http://127.0.0.1:8099/healthz
```

Prints `ok` when it's running. Then share it on the tailnet with its own HTTPS port:

```
sudo tailscale serve --bg --https=8099 http://127.0.0.1:8099
```

```
tailscale serve status
```

The line with `:8099` is the address, like `https://server1.your-tailnet.ts.net:8099`.

## Updating

Copy the changed file (or the whole folder with `-r`) from PowerShell on my PC,
not from inside an SSH session:

```
scp server.py server1@server1:~/habitat/
```

Then on server1:

```
cd ~/habitat
```

```
sudo bash install.sh
```

The installer keeps `/opt/habitat/config.json` and `state.json`, so settings and
the monsters' progress are never lost. To confirm the running copy is the new one:

```
grep -c SOME_NEW_WORD /opt/habitat/server.py
```

`~/habitat` is a link to `~/homelab/habitat`, so updates land straight in this
repo, ready to commit.

## Adding services

- **Docker containers** get an egg automatically once they've run for 10 minutes. Containers from one Docker Compose project count as one service.
- **Backup timers** whose name mentions restic, backup, Kopia, Borg or Duplicati get a squirrel egg automatically. Ubuntu's own timers (like `dpkg-db-backup`) are skipped.
- **Anything else** (another systemd service, or a backup timer with a different name) needs an entry in `/opt/habitat/config.json`. Use `"kind": "auto"` to let the habitat pick its species and, if possible, parents:

  ```json
  {
    "id": "myservice",
    "name": "Placeholder",
    "service": "My service",
    "kind": "auto",
    "systemd": ["myservice.service"]
  }
  ```

  For a backup timer, also add `"backup_service"` (the service the timer starts, from `systemctl show NAME.timer -p Unit`).

After editing, check the syntax and restart:

```
python3 -m json.tool /opt/habitat/config.json
```

```
sudo systemctl restart habitat
```

## Settings

All optional, at the top level of `/opt/habitat/config.json`:

| Setting | Default | What it does |
| --- | --- | --- |
| `evolve_days` | `[1, 7, 30]` | Days of running before hatching, becoming a Scout and becoming a Guardian |
| `best_friend_days` | `10` | Days of shared uptime for two monsters to become best friends |
| `auto_adopt` | `true` | Give new containers and backup timers an egg automatically |
| `adopt_after_minutes` | `10` | How long a new container must run before its egg appears |
| `ignore` | `[]` | Words; containers or timers whose name contains one never get an egg, e.g. `["test", "watchtower"]` |
| `poll_seconds` | `5` | How often the server is checked |

Per monster, a backup entry can also set `max_backup_age_hours` (default `36`).

## Troubleshooting

| Problem | What to run | What to look for |
| --- | --- | --- |
| Page won't load | `systemctl status habitat` | `active (running)` |
| Service keeps failing | `journalctl -u habitat -n 30` | The last error message |
| "Can't read Docker" banner | `getent group docker` | The docker group should exist |
| A monster is `missing` | `sudo python3 /opt/habitat/server.py --check` | The real container names at the bottom |
| An update didn't take | `grep -c SOME_NEW_WORD /opt/habitat/server.py` | 0 means the new file never arrived; copy again from PowerShell on the PC |
| `scp` says "No such file or directory" | Make sure the PowerShell window is on the PC, not in an SSH session | The prompt should start with `PS C:\` |
| Address doesn't work on the iPhone | `tailscale serve status` | The `:8099` entry; Tailscale switched on on the phone |

## Uninstall

```
sudo tailscale serve --https=8099 off
sudo systemctl disable --now habitat
sudo rm /etc/systemd/system/habitat.service
sudo rm -r /opt/habitat
```

These stop sharing it, stop and disable the service, remove the service file,
and delete the installed files (including all the monsters' progress).

## Credits

Built with Claude. I came up with the idea and the features, and set it up and
run it on my own server.
