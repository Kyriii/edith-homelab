# Edith: a hardened Debian home server

I took an old Dell laptop, wiped it, and rebuilt it as **Edith**, an always-on Linux server. She blocks ads for every device in the house, runs the content-automation agents for my small business, hosts a game server for friends, watches her own services, and backs herself up to AWS S3 every night. Nothing she runs for me is open to the internet: I reach everything over a private VPN (virtual private network, Tailscale). The one exception is the game server, which I exposed on purpose, with care, as a learning exercise. I built Edith to get real, hands-on practice with the Linux, networking, security and AWS skills I'm studying for the **AWS Solutions Architect – Associate** exam.

Everything below is running today. Plans are listed separately under [Roadmap](#roadmap).

---

## Architecture

```mermaid
flowchart TB
    internet((Internet))
    hub["ISP hub<br/>(modem mode)"]
    deco["TP-Link Deco X60<br/>router + DHCP"]
    devices["PC, phones, TV,<br/>smart devices"]
    friends["Friends<br/>(Valheim)"]
    phone["My phone on 5G<br/>(Tailscale)"]
    aws["AWS<br/>S3 backups · Budgets"]
    apis["Telegram · Instagram ·<br/>Anthropic APIs"]

    subgraph edith["Edith: Debian 13, wired gigabit Ethernet, ufw default-deny"]
        adguard["AdGuard Home<br/>(DNS for the house)"]
        ts["Tailscale<br/>exit node + tailscale serve"]
        subgraph docker["Docker"]
            kuma["Uptime Kuma 2<br/>(localhost only)"]
            dockhand["Dockhand<br/>(localhost only)"]
            valheim["Valheim server<br/>(4 GB memory cap)"]
        end
        agents["Content agents (cron)<br/>+ Telegram listener (systemd)"]
        claude["Claude Code<br/>(2 Remote Control sessions)"]
        backup["backup.sh (nightly cron)"]
    end

    internet --- hub --- deco
    deco --- devices
    deco ---|"wired, fixed address"| edith
    devices -->|DNS| adguard
    phone -->|"VPN: SSH, dashboards, ad-blocking"| ts
    ts --> kuma
    ts --> dockhand
    friends -->|"UDP port forward via DDNS name"| valheim
    agents -->|outbound only| apis
    backup -->|outbound only| aws
```

Almost all of Edith's traffic is **outbound**. The Telegram bot works by polling, so no port has to be opened for it. The only inbound port forward is the game server's.

---

## What runs and why

| Piece | What it does | Why I chose it |
|---|---|---|
| **Hardware** | Dell Inspiron 15 3511: Intel i3-1115G4, 8 GB RAM, 256 GB NVMe, USB 3.0 gigabit Ethernet adapter | A laptop I already had. Low power, and the battery acts as a small UPS (uninterruptible power supply). |
| **OS** | Debian 13 (trixie), wiped and installed in October 2026. Runs lid-closed 24/7 with sleep disabled and automatic security updates (`unattended-upgrades`). | Stable, minimal, well documented. |
| **Network** | ISP hub in modem mode, TP-Link Deco X60 as the only router (no double NAT). Edith has a fixed address over **wired Ethernet**; Wi-Fi is off. | She is the DNS server for the whole house, so she needs a fast, stable link. |
| **AdGuard Home** | DNS for every device in the house (handed out by the router's DHCP). Blocks ads and trackers: about 20% of lookups blocked, about 4 ms average response. | Network-wide ad-blocking with no app on each device. |
| **Tailscale** | Private VPN between my devices. I SSH into Edith from my phone anywhere. Edith is an **exit node**, so my phone gets the same ad-blocking on 5G. Web dashboards are published to the VPN only, with `tailscale serve`. | Remote access without opening ports to the internet. |
| **Docker: Uptime Kuma 2** | Monitors DNS, SSH, AdGuard, the internet connection, the Valheim server, the daily agent run (push check) and the Telegram listener heartbeat. Alerts go to Telegram. | I want to hear about failures before anyone else notices them. |
| **Docker: Dockhand** | Web interface for managing the Docker containers. Login is on, and it is only reachable over Tailscale. | It holds the Docker socket, which is effectively root on the box, so it must never face the LAN or internet. |
| **Docker: Valheim** | Game server for friends (Docker Compose stack). | Fun, and a safe way to practise exposing a service to the internet (see below). |
| **Automation** | My business's content agents run on cron (daily draft, approval in Telegram, scheduled publish, weekly insights). A systemd service runs an always-on Telegram listener. That code lives in a private repo. | Real workloads with real failure modes to monitor. |
| **Claude Code** | Two Claude Code Remote Control sessions: one for server operations, one for agent code. Each is started by a systemd user service. They share one rules file (`CLAUDE.md`), and every change is logged in a changelog. | Lets me work on the server from my phone, with guard rails: the AI writes commands, I run anything that needs `sudo`. |
| **PC remote access** | Edith sends a Wake-on-LAN packet to wake my desktop PC, then I connect with RustDesk over Tailscale (no public relay server). | Use my PC from anywhere without exposing it. |

---

## Security decisions

- **SSH keys only.** Password and root logins are disabled. `sudo` still asks for a password as a second lock.
- **Firewall deny-by-default.** `ufw` blocks all inbound traffic except what I've allowed. The router already blocks the internet, but the firewall also protects Edith from other devices on the LAN (cheap smart devices are the usual weak spot).
- **Dashboards bound to localhost.** Uptime Kuma and Dockhand only listen on the server itself. `tailscale serve` publishes them to my VPN, so the LAN and the internet can't see them at all.
- **Docker ports bypass ufw. I learned this the hard way.** Docker writes its own firewall rules, so a port published as `-p 3001:3001` is open to the LAN even when ufw says it's blocked. The fix is to publish on localhost only, or to not publish at all. The only service I publish openly is the game server, on purpose.
- **Secrets out of the shell.** API keys used to be loaded into every terminal from `.bashrc`. Now they sit in one file that only its owner can read (`chmod 600`), and each job loads only what it needs. A new terminal holds no keys at all.
- **Least privilege in AWS.** The backup job uses its own AWS profile. That user can read and write one bucket only, and it can't delete old object versions, so a stolen key couldn't wipe the backup history. See [`iam-backup-policy.json`](iam-backup-policy.json).
- **Dockhand is tailnet-only.** Anything that can reach the Docker socket can take over the machine, so it gets a login *and* network isolation.

---

## Monitoring & backups

**Monitoring:** Uptime Kuma checks each service and sends a Telegram message when something goes down. It uses two kinds of check:
- **Active checks:** Kuma tests something itself (a DNS lookup, an SSH port, a web page, the game server).
- **Push checks:** a job pings Kuma when it finishes. If the ping doesn't arrive in time, Kuma raises the alarm. The daily agent run pings after it succeeds, and the Telegram listener sends a heartbeat every few minutes. This catches jobs that fail silently.

**Backups:** [`backup.sh`](backup.sh) runs from cron every night and syncs to Amazon S3:
- the agents' code and data (without the Python virtual environment and caches)
- a server config folder: AdGuard settings, firewall rules, the crontab, Uptime Kuma and Dockhand settings, and the backup script itself
- the Valheim world
- a private ops repo: my server to-do list, changelog and notes (also pushed to a private GitHub repo)

The bucket is versioned, encrypted and private, and a lifecycle rule expires old versions after 30 days. An **AWS Budget** and **cost anomaly detection** alert me if anything starts costing money. Current spend is **$0**.

If the laptop dies, the code, the server setup, the game world and my notes can all be rebuilt from S3.

---

## Exposing a game server safely

Friends first joined through Valheim's crossplay relay, so nothing was exposed. Then I exposed the server directly, as a deliberate exercise in doing it properly:

1. **One port forward, UDP only:** the game's ports (2456–2457/UDP) and nothing else.
2. **A DDNS name** (dynamic DNS) instead of my home IP, so friends have a stable address even when my ISP changes the IP.
3. **Password plus an allowlist** of my friends' Steam accounts. Knowing the password isn't enough.
4. **Hidden from the public server list**, so it isn't advertised to strangers.
5. **Monitored:** Uptime Kuma queries the server's status and alerts me if it stops answering.
6. **Backed up:** the world is synced to S3 nightly.
7. **Contained:** the container has a 4 GB memory cap, so the game can't starve DNS or the agents of RAM.

---

## Problems I hit and how I solved them

- **Internet dropping out.** I pinged the router and an internet address at the same time. The router never dropped packets but the internet did, which showed the fault was on the ISP side, not in my network. That gave me evidence for the ISP instead of guesses.
- **Port forward clashing with the address reservation.** In the Deco app, the game server's port forward and Edith's fixed-address (DHCP) reservation clashed. I sorted out the conflict so both point at the same machine, then tested the forward from outside the house.
- **Monitor showing a hidden game server as down.** Once the server was hidden from the public list, it stopped answering the status queries my first monitor relied on, so the monitor showed it as down while friends were playing. I switched to a different monitor type that still gets a reply.
- **YAML broken by my phone.** I edited a Docker Compose file from my phone, and the keyboard swapped straight quotes for curly “smart” quotes. The YAML wouldn't parse. Now I edit configs over SSH and check them before restarting anything.
- **A placeholder password left in a container.** I ran `printenv` inside the container and found it was still using the example password from the template, not mine. I fixed the environment file, recreated the container and checked again. Now I always check what a running container actually sees.
- **A systemd service killed by its own stop command.** I run two Claude Code sessions in tmux, each started by its own systemd user service. The second service kept dying straight after starting: its new session was handed to the tmux server the first service already ran, so systemd thought the second service had finished and ran its stop command. I gave the second service its own tmux server (`tmux -L edith`), and both now stay up.
- **The router change that took the house offline.** I put the ISP hub into modem mode *before* the mesh router had switched to router mode, so nothing handed out IP addresses. I recovered by factory-resetting the hub and rebuilding its settings. The next night I did it in the right order (downstream device first, confirm, then upstream) and it worked in about 10 minutes. Lesson: know your rollback before you start.

---

## How this maps to AWS

| At home | AWS equivalent |
|---|---|
| Router port forward (one UDP port range to one machine) | Security group inbound rule |
| ufw default-deny on the server | Network ACL / host firewall: defence in depth |
| DDNS name for a changing home IP | Route 53 DNS record (with health checks) |
| Steam allowlist + password, Dockhand tailnet-only | Least privilege: IAM policies, private subnets |
| Tailscale VPN to reach private dashboards | Client VPN / Systems Manager Session Manager instead of public SSH |
| Nightly `aws s3 sync` with a single-bucket IAM user | S3 backups with versioning, lifecycle rules and a scoped IAM role |
| Uptime Kuma push checks | CloudWatch alarms on missing metrics (heartbeats) |
| AWS Budget + anomaly alert | Cost governance |

---

## Roadmap

- **CloudWatch heartbeat + alarm**, and agent logs shipped off the box
- **HTTPS for the dashboards** with Tailscale certificates
- **Grafana + Prometheus** for metrics and history, not just up/down
- **GitHub Actions** to test and deploy code to Edith
- **k3s** (lightweight Kubernetes) to learn container orchestration

---

## Tools

Debian · Bash · systemd · cron · tmux · OpenSSH · ufw · AdGuard Home · Tailscale · Docker / Docker Compose · Uptime Kuma · Dockhand · RustDesk · Wake-on-LAN · Python · AWS (S3, IAM, Budgets, Cost Anomaly Detection) · AWS CLI · Telegram Bot API · Claude Code · Git
