# Homelab status page

A live status page for a Proxmox homelab that can be made public without giving anything away.

It runs behind the live numbers on my own homelab site. The page here is a small example you can restyle.

## How it stays safe

```
Proxmox, Uptime Kuma  →  collector  →  status.json  →  web server  →  visitor
                         holds a       six fields,     no keys, no
                         view-only     no names        way in
                         key
```

- **Two containers that can't reach each other.** The public one serves files and has no keys. The private one reads the servers.
- **A view-only key.** The collector's Proxmox account can look but not change anything.
- **Only listed fields get out.** The file holds load, memory, uptime and up or down. No host names, addresses, IDs or versions. A test checks this.
- **Locked-down containers.** Read-only, no extra permissions, a memory limit and no root user.
- **It never guesses.** If readings stop, the page says so instead of showing old numbers.

## Set it up

1. On Proxmox, make the view-only account:
   ```
   pveum user add status@pve
   pveum acl modify / --users status@pve --roles PVEAuditor
   pveum user token add status@pve page --privsep 0
   ```
2. Put `status@pve!page=<value>` in `secrets/pve_token`, and copy `/etc/pve/pve-root-ca.pem` to `secrets/pve_ca`.
   Then run `chown 10001:10001 secrets/pve_*` and `chmod 400 secrets/pve_*`.
3. Copy `collector.env.example` to `collector.env`, and `collector/services.example.json` to `collector/services.json`. Fill in your own values.
4. Check what it finds: `docker compose run --rm collector python /app/collect.py --check`
5. Start it with `docker compose up -d` and open port 8080.

## Tests

```
python3 -m unittest discover tests
```

## What I learned

- **Decide what gets out, not what stays in.** The collector builds its file from a short list, so a new Proxmox field can't leak by accident.
- **"Running" isn't the same as "working".** A container can be on while its service is broken, so a service only counts as online if both checks agree.
- **Visitors' clocks can be wrong.** The page works out a reading's age from the server's clock.

I used Claude Code, an AI coding tool, to help write this.
