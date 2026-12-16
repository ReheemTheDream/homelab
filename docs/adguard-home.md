# AdGuard Home on server1

Network-wide ad and tracker blocking for every device on my tailnet, at home and away.

---

## How it works

Before a device loads a page, an ad or a tracker, it asks a **DNS server** for the address of that name. AdGuard Home is that DNS server. If the name is on a blocklist, AdGuard answers "nothing there," so the ad or tracker never loads. Because it works at the DNS level, it covers apps as well as browsers.

```
iPhone / iPad / PC / laptop ── Tailscale DNS ──► AdGuard Home on server1 (port 53)
                                                    ├── blocked → nothing loads
                                                    └── allowed → normal answer
```

---

## Setup

### 1. Free port 53 on Ubuntu

Ubuntu's `systemd-resolved` runs a "stub listener" on port 53, which AdGuard needs.

1. In `/etc/systemd/resolved.conf`, set `DNSStubListener=no` (uncommented).
2. Point the system's resolver file at the real upstream servers, so server1 itself can still look up names:
   ```bash
   sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
   ```
3. Restart and check:
   ```bash
   sudo systemctl restart systemd-resolved
   sudo ss -tulpn | grep ':53 '      # nothing should be listening
   ping -c 2 google.com              # server1 can still resolve names
   ```

The trailing space in `':53 '` matters: without it, the search also matches port 5353 (`avahi-daemon`, which handles local device discovery).

### 2. Compose file

[`compose/adguard/docker-compose.yml`](../compose/adguard/docker-compose.yml), which lives at `~/adguard/` on server1:

```yaml
services:
  adguardhome:
    image: adguard/adguardhome
    container_name: adguardhome
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./work:/opt/adguardhome/work
      - ./conf:/opt/adguardhome/conf
```

| Setting | Why |
|---|---|
| `network_mode: host` | AdGuard sees each device's real address. In bridge mode with a `ports:` list, every request arrived through Docker's gateway and looked like it came from one client. |
| `./work` | Query logs and statistics |
| `./conf` | Settings: blocklists, admin login, DNS setup (`AdGuardHome.yaml`). Not in this repo. |
| `restart: unless-stopped` | Comes back after reboots |

Validate before starting: `docker compose config --quiet` (no output means valid).

### 3. Setup wizard

The first run serves a setup page on port 3000. Keep the container's own ports, **80** for the web interface and **53** for DNS. The addresses the wizard lists are Docker-internal and aren't what devices use.

### 4. Dashboard port and HTTPS

In host mode the dashboard would take server1's port 80. Instead, it's moved to **8080**: with AdGuard **stopped** (it rewrites its config while running), edit `conf/AdGuardHome.yaml` under `http:` so it reads `address: 0.0.0.0:8080`.

HTTPS through Tailscale:

```bash
sudo tailscale serve --bg --https=9443 http://localhost:8080
```

Dashboard: `https://server1.<tailnet>.ts.net:9443`

### 5. Firewall

Host networking goes **through UFW**. Docker's published ports skip it, which is easy to miss. DNS is allowed **only on the Tailscale interface**:

```bash
sudo ufw allow in on tailscale0 to any port 53
```

Devices on my Wi-Fi that aren't on Tailscale (guests, TV, smart speakers) can't use it. No rule is needed for 8080, because `tailscale serve` reaches the dashboard from inside server1.

### 6. Point devices at it (Tailscale DNS)

Tailscale admin console → **DNS**:

- **MagicDNS:** on, so `server1` names keep working
- **Nameservers → Custom:** server1's Tailscale IP
- **Override DNS servers:** on, so devices use AdGuard for everything rather than only sometimes

Every device on the tailnet then uses AdGuard automatically, on any network.

---

## iPhone and Safari gotchas

Ads kept showing in Safari on my iPhone even with Tailscale connected. The fixes, now applied on both iPhones and the iPad:

| Setting | Where | Change |
|---|---|---|
| Limit IP Address Tracking | Settings → Wi-Fi → (i) on the network, and Settings → Cellular → Cellular Data Options | **Off.** It sends Safari's tracker lookups through Apple's relay, around AdGuard. |
| Hide IP Address | Settings → Apps → Safari | **Off** |
| Use Connectivity Assist | Settings → Wi-Fi → (i) on the network | **Off.** iOS itself warns it can interfere with ad blockers. |
| iCloud Private Relay | Settings → [name] → iCloud → Private Relay | **Off.** Like Limit IP Address Tracking, it routes Safari through Apple's relay, around AdGuard. It was on for some of my devices. |

AdGuard blocks those trackers outright, so turning off Apple's IP-hiding features doesn't lose privacy.

Two other things to know: iPhones with the Dynamic Island don't show a VPN icon in the status bar, so check the Tailscale app to see whether it's connected. And after changing DNS settings, toggling Airplane Mode clears the phone's cached lookups.

---

## Day to day

- **Query log:** shows every lookup, which device made it, and whether it was blocked. Search by a device's Tailscale IP to see just that device.
- **Blocklists** (Filters → DNS blocklists): AdGuard DNS filter is on. Add stronger lists one at a time, so if a site breaks you know which list caused it.
- **A site breaks:** find the blocked domain in the Query log, then **⋮ → Unblock**.
- **An ad gets through:** find it in the Query log, then **⋮ → Block**.
- **Naming devices** (Settings → Client settings → Add client): use the device's Tailscale IP as the identifier, and keep **Use global settings** checked. Unchecked, the device gets its own settings with filtering off, and nothing from it gets blocked.
- **Blocking stopped?** Check the Protection toggle, the clients' settings, and the **Check the filtering** box at the bottom of Filters → Custom filtering rules (try `doubleclick.net`).

---

## If server1 is down

Tailnet devices can't load websites while their DNS server is offline.

- **One device:** Tailscale app → turn off **Use Tailscale DNS**. Tailscale stays connected and the device uses normal DNS, so ads come back until server1 is up.
- **All devices:** Tailscale admin console → DNS → turn off **Override DNS servers**.
- Turn it back on once server1 is up.

I chose not to add a fallback nameserver: Tailscale can send lookups to either server, which would let some ads through even when server1 is fine.

---

## Possible next step

**Whole-home DNS:** point the router's DNS at server1's home-network address to cover devices without Tailscale (TV, guests). This would need a firewall rule for the home network only, and every device in the home would then depend on server1 being up.
