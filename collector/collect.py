#!/usr/bin/env python3
"""Writes status.json for a public status page. Standard library only.

Reads two things, both read-only:
  - Proxmox /cluster/resources, with an auditor (view-only) token
  - the Uptime Kuma status page JSON
Only the fields built in build() are ever written: no names, addresses, IDs or versions.

  collect.py           run forever
  collect.py --check   read once and show what matched (for setup; prints private names)
"""
import json, os, re, ssl, sys, time, urllib.request

E = os.environ.get
HOSTS = [h.strip().rstrip("/") for h in E("PVE_HOSTS", "").split(",") if h.strip()]
KUMA = E("KUMA_URL", "").rstrip("/")
PAGE = E("KUMA_PAGE", "")
OUT = E("OUT", "/data/status.json")
EVERY = int(E("EVERY", "10"))
KEEP = 90                                    # 15 minutes of history
CFG = json.load(open(E("CONFIG", "/app/services.json")))


def get(url, headers=None, ctx=None):
    q = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(q, timeout=5, context=ctx) as r:
        return json.load(r)


def proxmox():
    token = open(E("PVE_TOKEN_FILE", "/run/secrets/pve_token")).read().strip()
    ctx = ssl.create_default_context(cafile=E("PVE_CA_FILE", "/run/secrets/pve_ca"))
    err = None
    for h in HOSTS:                          # any node can answer for the whole cluster
        try:
            return get(h + "/api2/json/cluster/resources", {"Authorization": "PVEAPIToken=" + token}, ctx)["data"]
        except Exception as e:
            err = e
    raise RuntimeError(f"no Proxmox node answered: {err}")


def kuma():
    """{monitor name: True/False} from the newest heartbeat of each monitor."""
    names = {}
    for g in get(f"{KUMA}/api/status-page/{PAGE}").get("publicGroupList", []):
        for m in g.get("monitorList", []):
            names[str(m["id"])] = m["name"]
    beats = get(f"{KUMA}/api/status-page/heartbeat/{PAGE}").get("heartbeatList", {})
    # Kuma: 0 down, 1 up, 2 pending, 3 maintenance. Only 0 counts as down.
    return {names[i]: b[-1]["status"] != 0 for i, b in beats.items() if i in names and b}


def pct(a, b):
    return round(100 * a / b, 1) if b else 0


def build(res, mon, hist, now):
    nodes = {}
    raw = {r["node"]: r for r in res if r.get("type") == "node"}
    for key, name in CFG["nodes"].items():
        r = raw.get(name, {})
        up = r.get("status") == "online"
        nodes[key] = {"up": up, "cpu": round(100 * r.get("cpu", 0), 1) if up else 0,
                      "ram": pct(r.get("mem", 0), r.get("maxmem", 0)) if up else 0}
    guests = {r["vmid"]: r.get("status") == "running" for r in res if r.get("type") in ("lxc", "qemu")}
    services = {}
    for s in CFG["services"]:
        seen = []
        if s.get("guest"):
            seen.append(guests.get(s["guest"], False))
        if s.get("kuma") and mon is not None:
            seen += [ok for n, ok in mon.items() if re.search(s["kuma"], n, re.I)]
        # nothing to go on: leave it out, the page then shows it as online
        if seen:
            services[s["id"]] = all(seen)
    cores = {k: raw.get(n, {}).get("maxcpu", 0) for k, n in CFG["nodes"].items()}
    total = sum(cores.values())
    hist.append(round(sum(nodes[k]["cpu"] * cores[k] for k in nodes) / total, 1) if total else 0)
    del hist[:-KEEP]
    first = raw.get(next(iter(CFG["nodes"].values())), {})
    return {"at": int(now), "nodes": nodes, "services": services, "hist": hist, "watts": None,
            "days": round(first["uptime"] / 86400, 1) if first.get("uptime") else None}


def write(d):
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, separators=(",", ":"))
    os.chmod(tmp, 0o644)
    os.replace(tmp, OUT)                     # the site never sees half a file


def read_kuma():
    if not (KUMA and PAGE):
        return None
    try:
        return kuma()
    except Exception as e:                   # Kuma down: fall back to container state
        print("kuma:", e, file=sys.stderr, flush=True)
        return None


def check():
    res, mon = proxmox(), read_kuma()
    guests = {r["vmid"]: (r.get("name"), r.get("status")) for r in res if r.get("type") in ("lxc", "qemu")}
    for s in CFG["services"]:
        hits = [f"{n}={'up' if ok else 'DOWN'}" for n, ok in (mon or {}).items() if s.get("kuma") and re.search(s["kuma"], n, re.I)]
        print(f"{s['id']:10} guest {s.get('guest')}: {guests.get(s.get('guest'), '-')}   kuma: {hits or '-'}")
    print("all Kuma monitors:", sorted(mon or {}))
    print(json.dumps(build(res, mon, [], time.time()), indent=1))


def main():
    try:
        hist = [float(x) for x in json.load(open(OUT))["hist"]][-KEEP:]
    except Exception:
        hist = []
    while True:
        t = time.time()
        try:
            write(build(proxmox(), read_kuma(), hist, t))
        except Exception as e:               # keep the old file: the page shows its age
            print("proxmox:", e, file=sys.stderr, flush=True)
        time.sleep(max(1, EVERY - (time.time() - t)))


if __name__ == "__main__":
    check() if "--check" in sys.argv else main()
