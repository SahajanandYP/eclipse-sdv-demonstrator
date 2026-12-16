#!/usr/bin/env python3
"""SDV Fleet Console: vehicle registry, software inventory and OTA publishing for the hub.

    python3 server.py            live: hub API, hawkBit and the image registry on this machine
    python3 server.py --demo     sample data, nothing is sent anywhere (login demo@local / demo-console)

Listens on 127.0.0.1 only. Sign in with a hub admin or engineer account. hawkBit credentials stay on the
server; the browser never receives them. Standard library only.
"""
import argparse
import base64
import copy
import hashlib
import json
import os
import re
import secrets
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
HUB_DIR = os.path.dirname(HERE)
STATIC = os.path.join(HERE, "static")
APP_RELEASES = os.path.join(os.path.dirname(HUB_DIR), "vehicle", "releases")
OS_RELEASES = os.path.expanduser("~/sdv-releases")
HUB_LOCAL = "http://127.0.0.1:8003"    # hub accounts sign in here (this machine only)
HUB_OLD = "http://127.0.0.1:8080"      # a hub not yet upgraded has only the public entry point
HAWKBIT = "http://127.0.0.1:8081/rest/v1"
REGISTRY = "http://127.0.0.1:5000"
SYMPHONY = "http://127.0.0.1:8082/v1alpha2"
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
OS_FILE = re.compile(r"^sdv-rauc-bundle-(full|minimal)-v([0-9][A-Za-z0-9.-]*)\.raucb$")
VEHICLE_FIELDS = ("name", "fleet", "model", "serial", "owner", "location", "compute", "can", "interface",
                  "commissioned", "lifecycle", "notes")
STATUSES = ("recommended", "available", "test", "superseded")
DECISIONS = ("install_when_parked", "install_now", "later", "skip", "restart_now", "restart_later")
SESSION_S = 12 * 3600


class Problem(Exception):
    def __init__(self, message, code=400, **extra):
        super().__init__(message)
        self.code, self.extra = code, extra


def now_ms():
    return int(time.time() * 1000)


def version_key(v):
    return [int(x) for x in re.findall(r"\d+", str(v))[:4]]


def http_json(url, data=None, headers=None, method=None, timeout=15):
    h = {"Accept": "application/json", **(headers or {})}
    if data is not None:
        data = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


# ---------------------------------------------------------------- stored registry
class Store:
    """Editable registry data (descriptive information only), kept in one JSON file."""

    def __init__(self, folder):
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, "registry.json")
        self.lock = threading.RLock()
        with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as fh:
            seed = json.load(fh)
        try:
            with open(self.path, encoding="utf-8") as fh:
                self.data = json.load(fh)
        except FileNotFoundError:
            self.data = {}
        for section, entries in seed.items():  # new catalog entries appear, edits are never overwritten
            target = self.data.setdefault(section, {})
            for key, value in entries.items():
                if key not in target:
                    target[key] = copy.deepcopy(value)
                elif section == "apps":
                    for ver, info in value.get("versions", {}).items():
                        target[key].setdefault("versions", {}).setdefault(ver, info)
        self.data.setdefault("inventory", {})
        self.data.setdefault("desired", {})
        self.save()

    def save(self):
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, indent=2)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)


# ---------------------------------------------------------------- live hub
class Live:
    demo = False

    def __init__(self):
        env = {}
        with open(os.path.join(HUB_DIR, ".env"), encoding="utf-8") as fh:
            for line in fh:
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.strip().split("=", 1)
                    env[k] = v.strip().strip("\"'")
        self._hb_auth = "Basic " + base64.b64encode(
            f"{env['HAWKBIT_ADMIN_USER']}:{env['HAWKBIT_ADMIN_PASSWORD']}".encode()).decode()
        self._action_ds = {}
        self._sha = {}

    # ----- accounts and hub API
    def base(self):
        if getattr(self, "_base", None) != HUB_LOCAL:
            try:
                http_json(f"{HUB_LOCAL}/api/v1/healthz", timeout=2)
                self._base = HUB_LOCAL
            except (OSError, ValueError):
                self._base = HUB_OLD
        return self._base

    def login(self, email, password):
        try:
            res = http_json(f"{self.base()}/api/v1/auth/login", {"email": email, "password": password})
        except urllib.error.HTTPError as exc:
            raise Problem("Email or password is wrong" if exc.code in (401, 422) else f"Hub error {exc.code}", 401)
        except OSError:
            raise Problem("The hub is not reachable. Start it with docker compose.", 503)
        return res["token"], res["user"]

    def hub(self, token, path, data=None, timeout=12, method=None):
        try:
            return http_json(self.base() + path, data, {"Authorization": f"Bearer {token}"}, method, timeout)
        except urllib.error.HTTPError as exc:
            try:
                detail = json.loads(exc.read()).get("detail")
            except ValueError:
                detail = None
            if exc.code == 401:
                raise Problem("Your hub session expired. Sign in again.", 401)
            raise Problem(detail or f"Hub error {exc.code}", 502)
        except OSError:
            raise Problem("The hub is not reachable.", 503)

    def vehicles(self, token):
        return self.hub(token, "/api/v1/vehicles")

    def diag(self, token, vid, resource):
        res = self.hub(token, f"/api/v1/vehicles/{vid}/diag/{resource}", timeout=20)
        if not res or not res.get("ok"):
            raise Problem((res or {}).get("error") or "The vehicle returned no data", 502)
        return res["data"]

    def decide(self, token, vid, action):
        return self.hub(token, f"/api/v1/vehicles/{vid}/ota", {"action": action})

    # ----- vehicle owner accounts
    def owners_supported(self):
        return self.base() == HUB_LOCAL

    def owners(self, token):
        return [u for u in self.hub(token, "/api/v1/users") if u["role"] == "owner"]

    def mail_status(self, token):
        """True/False: email set up. None: the running hub has no invitation support yet."""
        try:
            return self.hub(token, "/api/v1/mail")["configured"]
        except Problem as exc:
            if exc.code == 401:
                raise
            return None

    def invite_owner(self, token, email, vehicles):
        body = {"email": email} if vehicles is None else {"email": email, "vehicles": vehicles}
        self.hub(token, "/api/v1/invites", body, timeout=40)

    def update_owner(self, token, email, changes):
        self.hub(token, "/api/v1/users/" + urllib.parse.quote(email, safe=""), changes, method="PUT")

    def delete_owner(self, token, email):
        self.hub(token, "/api/v1/users/" + urllib.parse.quote(email, safe=""), method="DELETE")

    # ----- hawkBit
    def hb(self, path, method=None):
        return http_json(HAWKBIT + path, headers={"Authorization": self._hb_auth}, method=method)

    def targets(self):
        return {t["controllerId"]: t for t in self.hb("/targets?limit=200")["content"]}

    def actions(self, vid, limit=15):
        try:
            rows = self.hb(f"/targets/{vid}/actions?limit={limit}&sort=id:DESC")["content"]
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return []
            raise
        out = []
        for a in rows:
            ds = self._action_ds.get(a["id"])
            if ds is None:
                full = self.hb(f"/targets/{vid}/actions/{a['id']}")
                link = full.get("_links", {}).get("distributionset", {})
                ds = {"name": "update", "version": "", "type": ""}
                if link.get("href"):
                    d = self.hb("/distributionsets/" + link["href"].rstrip("/").split("/")[-1])
                    ds = {"name": d["name"], "version": d["version"], "type": d.get("type", "")}
                self._action_ds[a["id"]] = ds
            out.append({"id": a["id"], "vid": vid, "name": ds["name"], "version": ds["version"],
                        "kind": "os" if ds["type"].startswith("os") else "app", "status": a.get("status"),
                        "active": bool(a.get("active")), "created": a.get("createdAt"),
                        "changed": a.get("lastModifiedAt")})
        return out

    def action_log(self, vid, aid):
        rows = self.hb(f"/targets/{vid}/actions/{aid}/status?limit=50&sort=id:DESC")["content"]
        return [{"type": r.get("type"), "t": r.get("reportedAt") or r.get("timestamp"),
                 "messages": r.get("messages", [])} for r in rows]

    def withdraw(self, vid, aid):
        self.hb(f"/targets/{vid}/actions/{aid}", method="DELETE")

    # ----- release material
    def image_tags(self, repo):
        try:
            return http_json(f"{REGISTRY}/v2/{repo}/tags/list", timeout=5).get("tags") or []
        except OSError:
            return []

    def app_manifests(self):
        found = {}
        if os.path.isdir(APP_RELEASES):
            for folder in sorted(os.listdir(APP_RELEASES)):
                full = os.path.join(APP_RELEASES, folder)
                if not os.path.isdir(full):
                    continue
                for name in os.listdir(full):
                    if not name.endswith(".json"):
                        continue
                    try:
                        with open(os.path.join(full, name), encoding="utf-8") as fh:
                            m = json.load(fh)
                        found[(m["name"], m["version"])] = {"path": os.path.join(full, name), "image": m["image"]}
                    except (OSError, ValueError, KeyError):
                        continue
        return found

    def os_bundles(self):
        out = []
        if os.path.isdir(OS_RELEASES):
            for name in os.listdir(OS_RELEASES):
                m = OS_FILE.match(name)
                if m:
                    st = os.stat(os.path.join(OS_RELEASES, name))
                    out.append({"file": name, "flavour": m[1], "version": m[2], "size": st.st_size,
                                "built": int(st.st_mtime * 1000)})
        return sorted(out, key=lambda b: (version_key(b["version"]), b["flavour"] == "minimal"), reverse=True)

    def sha256(self, path):
        st = os.stat(path)
        key = (path, st.st_size, st.st_mtime_ns)
        if key not in self._sha:
            h = hashlib.sha256()
            with open(path, "rb") as fh:
                for block in iter(lambda: fh.read(1 << 20), b""):
                    h.update(block)
            self._sha[key] = h.hexdigest()
        return self._sha[key]

    def check_same_bundle(self, version, path):
        """release.sh reuses an uploaded module with the same version; refuse if its content differs."""
        q = urllib.parse.quote(f"name==leda-os;version=={version}")
        mods = self.hb(f"/softwaremodules?q={q}&limit=1")["content"]
        if not mods:
            return
        arts = self.hb(f"/softwaremodules/{mods[0]['id']}/artifacts")
        hashes = [a.get("hashes", {}).get("sha256") for a in arts or []]
        if not hashes:
            raise Problem(f"hawkBit holds OS {version} without a file (an upload was interrupted). "
                          "Delete that software module in hawkBit, then publish again.", 409)
        if self.sha256(path) not in hashes:
            raise Problem(f"hawkBit already holds a different file as OS {version}. Give the new build a new "
                          "version number, or delete the old module in hawkBit.", 409)

    # ----- Eclipse Symphony (desired state). The standalone API listens on this machine only.
    def symphony(self, path, body=None, method=None, timeout=6):
        tok = http_json(f"{SYMPHONY}/users/auth", {"username": "admin", "password": ""}, timeout=3)["accessToken"]
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(f"{SYMPHONY}/{path}", data=data, method=method,
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return None

    def symphony_state(self):
        """{available, instances: {name: solution version reference}}"""
        try:
            rows = self.symphony("instances", timeout=3) or []
            return {"available": True, "instances": {r["metadata"]["name"]: r.get("spec", {}).get("solutionversion", "")
                                                     for r in rows}}
        except (OSError, ValueError, KeyError, TypeError):
            return {"available": False, "instances": {}}

    def symphony_set(self, vid, app, version):
        """Creates (or repeats) everything for "vehicle vid should run app version". Each vehicle gets its own
        solution, because the request sent to the bridge names the vehicle."""
        target, solution = vid.lower(), f"{app}-{vid.lower()}"
        sv, instance = f"{solution}-v-{version}", solution
        self.symphony(f"targets/registry/{target}", {"metadata": {"name": target}, "spec": {
            "displayName": vid, "forceRedeploy": True, "properties": {"vehicle-id": vid},
            "topologies": [{"bindings": [{"role": "sdv-app", "provider": "providers.target.http",
                                          "config": {"name": "hawkbit-bridge"}}]}]}})
        self.symphony(f"solutions/{solution}", {"metadata": {"name": solution}})
        body = json.dumps({"vid": vid, "app": app, "version": version, "manifest": f"{app}-{version}/{app}.json"})
        try:
            self.symphony(f"solutionversions/{sv}", {"metadata": {"name": sv}, "spec": {
                "displayName": sv, "rootResource": solution, "components": [{
                    "name": app, "type": "sdv-app", "properties": {
                        "http.url": "http://symphony-bridge:8090/deploy", "http.method": "POST", "http.body": body}}]}})
        except urllib.error.HTTPError:
            self.symphony(f"solutionversions/{sv}")  # fine if it exists already; raises if it does not
        self.symphony(f"instances/{instance}", {"metadata": {"name": instance}, "spec": {
            "displayName": instance, "solutionversion": f"{solution}:{version}", "parameters": {"vid": vid},
            "target": {"name": target}}})

    def symphony_remove(self, instance):
        try:
            self.symphony(f"instances/{instance}", method="DELETE")
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise

    def publish(self, vid, kind, name, version, path, log):
        cmd = ["bash", os.path.join(HUB_DIR, "scripts", "release.sh"), "--vid", vid,
               "--name", "leda-os" if kind == "os" else name, "--version", version]
        cmd += ["--os", path] if kind == "os" else ["--app", f"{path}@{version}"]
        proc = subprocess.Popen(cmd, cwd=HUB_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            log(line.rstrip())
        if proc.wait() != 0:
            raise RuntimeError(f"release.sh stopped with code {proc.returncode}")


# ---------------------------------------------------------------- demo data (nothing leaves this process)
class Demo(Live):
    demo = True

    def __init__(self):
        self._sha = {}
        self.accounts = {"owner@example.com": ["APM-DBW-01"]}
        self.instances = {}
        self.invited = set()
        t = now_ms()
        self.fleet = [
            {"vid": "APM-DBW-01", "presence": "online", "age_ms": 800, "ota": {"state": "idle", "current": {
                "os": "3.2.0", "apps": {"can-feeder": "1.0.1", "cockpit": "1.0.3", "opensovd": "0.1.1",
                                        "vehicle-gateway": "1.1.0"}}}},
            {"vid": "DEMO-BENCH-02", "presence": "offline", "age_ms": 86400000, "ota": {"state": "idle", "current": {
                "os": "3.1.4", "apps": {"can-feeder": "1.0.0", "cockpit": "1.0.2", "vehicle-gateway": "1.0.0"}}}},
        ]
        self.history = {"APM-DBW-01": [
            {"id": 3, "vid": "APM-DBW-01", "name": "cockpit", "version": "1.0.3", "kind": "app", "status": "finished",
             "active": False, "created": t - 7200000, "changed": t - 7100000},
            {"id": 2, "vid": "APM-DBW-01", "name": "leda-os", "version": "3.1.4", "kind": "os", "status": "error",
             "active": False, "created": t - 90000000, "changed": t - 89000000}]}
        self.next_id = 10

    def owners_supported(self):
        return True

    def owners(self, token):
        return [{"email": e, "role": "owner", "vehicles": v, "invited": e in self.invited}
                for e, v in sorted(self.accounts.items())]

    def mail_status(self, token):
        return True

    def invite_owner(self, token, email, vehicles):
        if vehicles is not None:
            self.accounts[email] = vehicles
        self.invited.add(email)

    def update_owner(self, token, email, changes):
        if "vehicles" in changes:
            self.accounts[email] = changes["vehicles"]

    def delete_owner(self, token, email):
        self.accounts.pop(email, None)

    def login(self, email, password):
        if email == "demo@local" and password == "demo-console":
            return "demo", {"email": email, "role": "admin"}
        raise Problem("Demo mode: use demo@local / demo-console", 401)

    def vehicles(self, token):
        self._advance()
        return copy.deepcopy(self.fleet)

    def _advance(self):
        for v in self.fleet:
            o = v["ota"]
            if "started" not in o:
                continue
            dt = (now_ms() - o["started"]) / 1000
            act = next(a for a in self.history[v["vid"]] if a["id"] == o["offer"]["action_id"])
            if o["state"] == "downloading":
                o["progress"] = min(1.0, dt / 12)
                if o["progress"] >= 1:
                    o.update(state="offered", message="Update ready. Install now, when parked, or later.")
            elif o["state"] == "installing" and dt > 6:
                if act["kind"] == "os":
                    o.update(state="restart_required", message="Installed. Restart to start the new version.")
                else:
                    self._finish(v, act)
            elif o["state"] == "verifying" and dt > 8:
                self._finish(v, act)

    def _finish(self, v, act):
        cur = v["ota"]["current"]
        if act["kind"] == "os":
            cur["os"] = act["version"]
        else:
            cur["apps"][act["name"]] = act["version"]
        act.update(status="finished", active=False, changed=now_ms())
        v["ota"] = {"state": "success", "current": cur, "message": "Update installed"}

    def diag(self, token, vid, resource):
        v = next(x for x in self.fleet if x["vid"] == vid)
        if v["presence"] != "online":
            raise Problem(f"{vid} is offline, so it cannot answer right now", 502)
        apps = v["ota"]["current"]["apps"]
        if resource == "components":
            names = ["databroker", "zenoh", "sua", "hvacservice-example", "seatservice-example", "feedergps",
                     "node-red-example", *apps]
            return {"os_version": v["ota"]["current"]["os"], "containers": {n: "Running" for n in names},
                    "services": {u: "active" for u in ("sdv-uplink", "sdv-ota-agent", "sdv-diag-agent",
                                                       "container-management", "mosquitto")}, "apps": apps}
        return {"rauc": {"booted": "A", "slots": [{"rootfs.0": {"bootname": "A", "state": "booted", "boot_status": "good"}},
                                                 {"rootfs.1": {"bootname": "B", "state": "inactive", "boot_status": "good"}}]}}

    def decide(self, token, vid, action):
        o = next(x for x in self.fleet if x["vid"] == vid)["ota"]
        if action in ("install_now", "install_when_parked") and o.get("state") == "offered":
            o.update(state="installing", started=now_ms(), message="Installing")
        elif action == "restart_now" and o.get("state") == "restart_required":
            o.update(state="verifying", started=now_ms(), message="Restarting into the new version")
        elif action == "skip" and o.get("state") == "offered":
            self.withdraw(vid, o["offer"]["action_id"])
        return {"sent": {"action": action}}

    def targets(self):
        return {v["vid"]: {"controllerId": v["vid"], "lastControllerRequestAt": now_ms() - v["age_ms"]} for v in self.fleet}

    def actions(self, vid, limit=15):
        return copy.deepcopy(self.history.get(vid, []))[:limit]

    def action_log(self, vid, aid):
        act = next((a for a in self.history.get(vid, []) if a["id"] == aid), None)
        return [{"type": act["status"], "t": act["changed"], "messages": ["Sample entry (demo mode)"]}] if act else []

    def withdraw(self, vid, aid):
        for a in self.history.get(vid, []):
            if a["id"] == aid:
                a.update(status="canceled", active=False)
        for v in self.fleet:
            if v["vid"] == vid:
                v["ota"] = {"state": "idle", "current": v["ota"]["current"], "message": "Update withdrawn"}

    def image_tags(self, repo):
        with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as fh:
            apps = json.load(fh)["apps"]
        return next((list(a["versions"]) for a in apps.values() if a["image"] == repo), [])

    def app_manifests(self):
        with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as fh:
            apps = json.load(fh)["apps"]
        return {(n, v): {"path": "", "image": f"hub.example/{a['image']}:{v}"}
                for n, a in apps.items() for v in a["versions"]}

    def os_bundles(self):
        t = now_ms()
        return [{"file": f"sdv-rauc-bundle-minimal-v{v}.raucb", "flavour": "minimal", "version": v, "size": s,
                 "built": t - age} for v, s, age in (("3.2.0", 214000000, 3600000), ("3.1.4", 213000000, 90000000))]

    def check_same_bundle(self, version, path):
        pass

    def symphony_state(self):
        return {"available": True, "instances": dict(self.instances)}

    def symphony_set(self, vid, app, version):
        self.instances[f"{app}-{vid.lower()}"] = f"{app}-{vid.lower()}:{version}"

    def symphony_remove(self, instance):
        self.instances.pop(instance, None)

    def publish(self, vid, kind, name, version, path, log):
        log("Demo mode: nothing is sent to a vehicle.")
        log(f"Uploading {name} {version}...")
        time.sleep(1.5)
        v = next((x for x in self.fleet if x["vid"] == vid), None)
        if v is None:
            raise RuntimeError(f"{vid} is not provisioned in hawkBit")
        for a in self.history.setdefault(vid, []):
            if a["active"]:
                a.update(status="canceled", active=False)
        self.next_id += 1
        self.history[vid].insert(0, {"id": self.next_id, "vid": vid, "name": "leda-os" if kind == "os" else name,
                                     "version": version, "kind": kind, "status": "running", "active": True,
                                     "created": now_ms(), "changed": now_ms()})
        if v["presence"] == "online":
            v["ota"] = {"state": "downloading", "progress": 0.0, "started": now_ms(), "current": v["ota"]["current"],
                        "offer": {"action_id": self.next_id}, "message": "Downloading in the background"}
        log(f"Offered '{name}' {version} to {vid} as a soft update.")


# ---------------------------------------------------------------- application logic
class Console:
    def __init__(self, backend, store):
        self.be, self.store = backend, store
        self.sessions = {}
        self.jobs = []
        self.job_lock = threading.Lock()   # one publish at a time
        self.syncing = set()
        self.fail_times = []

    # ----- sessions
    def login(self, email, password):
        t = time.time()
        self.fail_times = [x for x in self.fail_times if t - x < 60]
        if len(self.fail_times) >= 8:
            raise Problem("Too many attempts. Wait a minute.", 429)
        try:
            token, user = self.be.login(email, password)
        except Problem:
            self.fail_times.append(t)
            raise
        if user.get("role") not in ("admin", "engineer"):
            raise Problem("This console needs an admin or engineer account", 403)
        sid = secrets.token_urlsafe(32)
        self.sessions[sid] = {"token": token, "user": user, "until": t + SESSION_S}
        return {"session": sid, "user": user, "demo": self.be.demo}

    def session(self, sid):
        s = self.sessions.get(sid)
        if not s or s["until"] < time.time():
            raise Problem("Sign in again", 401)
        return s

    # ----- inventory
    def sync(self, token, vid):
        comp = self.be.diag(token, vid, "components")
        slots, booted = [], None
        try:
            rauc = self.be.diag(token, vid, "ota").get("rauc") or {}
            booted = rauc.get("booted")
            for entry in rauc.get("slots", []):
                for info in entry.values():
                    slots.append({k: info.get(k) for k in ("bootname", "state", "boot_status")})
        except Problem:
            pass
        with self.store.lock:
            self.store.data["inventory"][vid] = {
                "t": now_ms(), "os": comp.get("os_version"), "apps": comp.get("apps", {}),
                "containers": comp.get("containers") or {}, "services": comp.get("services", {}),
                "booted": booted, "slots": sorted(slots, key=lambda s: s.get("bootname") or "")}
            self.store.save()

    def auto_sync(self, token, vid):
        old = self.store.data["inventory"].get(vid, {}).get("t", 0)
        if vid in self.syncing or now_ms() - old < 120000:
            return
        self.syncing.add(vid)

        def work():
            try:
                self.sync(token, vid)
            except Exception:  # the next refresh tries again
                time.sleep(30)
            finally:
                self.syncing.discard(vid)
        threading.Thread(target=work, daemon=True).start()

    # ----- everything the UI shows
    def state(self, sid):
        s = self.session(sid)
        warnings = []
        try:
            hub = {v["vid"]: v for v in self.be.vehicles(s["token"])}
        except Problem as exc:
            if exc.code == 401:
                raise
            hub = {}
            warnings.append(str(exc))
        try:
            targets = self.be.targets()
        except (OSError, ValueError):
            targets = {}
            warnings.append("hawkBit is not reachable, so update history and publishing are unavailable.")
        manifests = self.be.app_manifests()
        with self.store.lock:
            data = copy.deepcopy(self.store.data)
        vids = sorted(set(data["vehicles"]) | set(hub) | set(targets))
        vehicles, updates = [], []
        for vid in vids:
            h = hub.get(vid, {})
            ota = h.get("ota") or {}
            inv = data["inventory"].get(vid)
            online = h.get("presence") == "online"
            if online:
                self.auto_sync(s["token"], vid)
            reported = ota.get("current") or {}
            if not reported and inv:
                reported = {"os": inv.get("os"), "apps": inv.get("apps", {})}
            try:
                acts = self.be.actions(vid) if vid in targets else []
            except (OSError, ValueError):
                acts = []
            updates += acts
            vehicles.append({
                "vid": vid, "info": data["vehicles"].get(vid, {}), "registered": vid in data["vehicles"],
                "provisioned": vid in targets, "online": online,
                "last_contact": (targets.get(vid) or {}).get("lastControllerRequestAt"),
                "os": reported.get("os"), "apps": reported.get("apps") or {}, "inventory": inv,
                "ota": {k: ota.get(k) for k in ("state", "progress", "message", "blocked_reason", "offer")},
                "active": next((a for a in acts if a["active"]), None)})
        apps = []
        for name, meta in data["apps"].items():
            tags = self.be.image_tags(meta["image"])
            versions = []
            for ver in sorted(set(meta.get("versions", {})) | set(tags) | {v for n, v in manifests if n == name},
                              key=version_key, reverse=True):
                info = meta.get("versions", {}).get(ver, {})
                versions.append({"version": ver, "status": info.get("status", "available"),
                                 "notes": info.get("notes", ""), "image": ver in tags,
                                 "manifest": (name, ver) in manifests})
            apps.append({**{k: meta.get(k, "") for k in ("title", "group", "eclipse", "description", "caution", "image")},
                         "name": name, "versions": versions})
        os_list = []
        for b in self.be.os_bundles():
            info = data["os"].get(b["version"], {})
            os_list.append({**b, "status": info.get("status", "available"), "notes": info.get("notes", "")})
        owners, owners_note, mail_ready = [], "", None
        if s["user"]["role"] != "admin":
            owners_note = "Only a hub admin can manage owner accounts."
        elif not self.be.owners_supported():
            owners_note = "Restart the hub with the new version to enable owner accounts."
        else:
            try:
                owners = [{"email": o["email"], "vehicles": o["vehicles"], "invited": bool(o.get("invited"))}
                          for o in self.be.owners(s["token"])]
                mail_ready = self.be.mail_status(s["token"])
            except Problem as exc:
                if exc.code == 401:
                    raise
                owners_note = str(exc)
        sym = self.be.symphony_state()
        reported_apps = {v["vid"]: v for v in vehicles}
        desired = []
        for name, d in sorted(data["desired"].items()):
            v = reported_apps.get(d["vid"], {})
            ref = sym["instances"].get(name, "")
            current = v.get("apps", {}).get(d["app"])
            pending = v.get("active")
            if not ref.endswith(":" + d["version"]):
                status = "missing"          # Symphony restarted (it keeps state in memory) or was changed elsewhere
            elif current == d["version"]:
                status = "in-sync"
            elif pending and pending["name"] == d["app"] and pending["version"] == d["version"]:
                status = "offered"
            elif pending:
                status = "waiting"
            else:
                status = "differs"
            desired.append({**d, "instance": name, "reported": current, "status": status})
        updates.sort(key=lambda a: a.get("created") or 0, reverse=True)
        return {"t": now_ms(), "demo": self.be.demo, "user": s["user"], "vehicles": vehicles, "apps": apps,
                "os": os_list, "containers": data["containers"], "updates": updates[:60],
                "jobs": [{k: j[k] for k in ("id", "kind", "name", "version", "vehicles", "status", "t", "log")}
                         for j in self.jobs[-6:]][::-1],
                "symphony": sorted(sym["instances"]), "symphony_up": sym["available"], "desired": desired,
                "warnings": warnings,
                "owners": owners, "owners_note": owners_note, "mail": mail_ready}

    # ----- registry edits
    def save_vehicle(self, vid, fields, create=False):
        if not SAFE.match(vid):
            raise Problem("Vehicle ID may use letters, digits, dot, dash and underscore")
        with self.store.lock:
            if create and vid in self.store.data["vehicles"]:
                raise Problem(f"{vid} is already in the registry", 409)
            rec = self.store.data["vehicles"].setdefault(vid, {k: "" for k in VEHICLE_FIELDS})
            for key in VEHICLE_FIELDS:
                if key in fields:
                    rec[key] = str(fields[key])[:600].strip()
            rec["lifecycle"] = rec.get("lifecycle") or "active"
            self.store.save()

    def remove_vehicle(self, vid):
        with self.store.lock:
            if self.store.data["vehicles"].pop(vid, None) is None:
                raise Problem("Not in the registry", 404)
            self.store.data["inventory"].pop(vid, None)
            self.store.save()

    def save_release(self, body):
        kind, name, ver = body.get("kind"), str(body.get("name", "")), str(body.get("version", ""))
        with self.store.lock:
            if kind == "app-info" and name in self.store.data["apps"]:
                self.store.data["apps"][name]["description"] = str(body.get("description", ""))[:600].strip()
            elif kind in ("app", "os") and SAFE.match(ver):
                if kind == "app":
                    if name not in self.store.data["apps"]:
                        raise Problem("Unknown app", 404)
                    rec = self.store.data["apps"][name].setdefault("versions", {}).setdefault(ver, {})
                else:
                    rec = self.store.data["os"].setdefault(ver, {})
                if body.get("status") not in STATUSES:
                    raise Problem("Unknown status")
                rec.update(status=body["status"], notes=str(body.get("notes", ""))[:600].strip())
            else:
                raise Problem("Nothing to save")
            self.store.save()

    # ----- owner accounts (the hub checks that the signed-in user is an admin)
    def owner(self, sid, method, body):
        token = self.session(sid)["token"]
        if not self.be.owners_supported():
            raise Problem("Restart the hub with the new version to enable owner accounts.", 409)
        email = str(body.get("email", "")).strip().lower()
        if not re.fullmatch(r"[^@\s/]+@[^@\s/]+", email):
            raise Problem("Enter a valid email address")
        vehicles = body.get("vehicles")
        if vehicles is not None and not (isinstance(vehicles, list) and all(SAFE.match(str(v)) for v in vehicles)):
            raise Problem("Invalid vehicle list")
        if method == "POST":      # new owner, or a fresh code for an existing one
            if vehicles is not None and not vehicles:
                raise Problem("Choose at least one vehicle for this owner")
            self.be.invite_owner(token, email, vehicles)
        elif method == "PUT":
            if vehicles is not None:
                self.be.update_owner(token, email, {"vehicles": vehicles})
        elif method == "DELETE":
            self.be.delete_owner(token, email)
        else:
            raise Problem("Not found", 404)
        return {}

    # ----- desired state through Eclipse Symphony
    def desired(self, sid, method, body):
        s = self.session(sid)
        if s["user"]["role"] != "admin":
            raise Problem("Only a hub admin can change desired state", 403)
        vid, app, version = (str(body.get(k, "")) for k in ("vid", "app", "version"))
        if not SAFE.match(vid) or not SAFE.match(app):
            raise Problem("Choose a vehicle and an application")
        name = f"{app}-{vid.lower()}"
        try:
            if method == "DELETE":
                self.be.symphony_remove(name)
                with self.store.lock:
                    self.store.data["desired"].pop(name, None)
                    self.store.save()
                return {}
            if method != "POST":
                raise Problem("Not found", 404)
            if (app, version) not in self.be.app_manifests():
                raise Problem(f"No release file for {app} {version} in vehicle/releases")
            meta = self.store.data["apps"].get(app)
            if not meta or version not in self.be.image_tags(meta["image"]):
                raise Problem(f"The container image for {app} {version} is not in the hub registry")
            vehicle = next((v for v in self.state(sid)["vehicles"] if v["vid"] == vid), None)
            if not vehicle or not vehicle["provisioned"]:
                raise Problem(f"{vid} is not provisioned")
            self.be.symphony_set(vid, app, version)
        except (OSError, KeyError, TypeError) as exc:
            raise Problem(f"Eclipse Symphony did not accept the request ({exc}). Is its container running?", 502)
        with self.store.lock:
            self.store.data["desired"][name] = {"vid": vid, "app": app, "version": version, "t": now_ms()}
            self.store.save()
        return {}

    # ----- publishing
    def preflight(self, sid, body):
        """Validates a publish request. Returns (errors, items needing confirmation, file path)."""
        state = self.state(sid)
        kind, version = body.get("kind"), str(body.get("version", ""))
        vids = body.get("vehicles")
        if kind not in ("app", "os") or not isinstance(vids, list) or not vids or not SAFE.match(version):
            raise Problem("Choose an update, a version and at least one vehicle")
        known = {v["vid"]: v for v in state["vehicles"]}
        errors, confirm = [], []
        if kind == "app":
            name = str(body.get("name", ""))
            app = next((a for a in state["apps"] if a["name"] == name), None)
            rel = next((r for r in (app or {}).get("versions", []) if r["version"] == version), None)
            if not rel or not rel["manifest"]:
                raise Problem(f"No release file for {name} {version} in vehicle/releases")
            if not rel["image"]:
                raise Problem(f"The container image for {name} {version} is not in the hub registry")
            path = self.be.app_manifests()[(name, version)]["path"]
            status, caution = rel["status"], app.get("caution")
            if caution:
                confirm.append(caution)
        else:
            name = "leda-os"
            bundle = next((b for b in state["os"] if b["file"] == body.get("file") and b["version"] == version), None)
            if not bundle:
                raise Problem("That OS bundle is not in ~/sdv-releases")
            path = os.path.join(OS_RELEASES, bundle["file"])
            status = bundle["status"]
            if state["symphony"]:
                confirm.append("Eclipse Symphony has desired-state instances. It can replace an OS offer with an app "
                               "offer; restart the symphony container before publishing an OS update.")
            if bundle["flavour"] == "full":
                confirm.append("This is the full bundle, a much larger download than the minimal one.")
        if status in ("superseded", "test"):
            confirm.append(f"{version} is marked “{status}” in the software catalog.")
        for vid in vids:
            v = known.get(vid)
            if not v or not v["provisioned"]:
                errors.append(f"{vid} is not provisioned in hawkBit. Run scripts/add-vehicle.sh {vid} first.")
                continue
            if v["info"].get("lifecycle") == "retired":
                errors.append(f"{vid} is retired.")
            if v["ota"].get("state") in ("installing", "restart_required", "verifying"):
                errors.append(f"{vid} is in the middle of an update ({v['ota']['state'].replace('_', ' ')}). Finish it first.")
            elif v["active"]:
                a = v["active"]
                confirm.append(f"{vid} already has {a['name']} {a['version']} pending. Publishing replaces it.")
            current = v["os"] if kind == "os" else v["apps"].get(name)
            if current == version:
                confirm.append(f"{vid} already reports {version}. This reinstalls it.")
            elif current and version_key(version) < version_key(current):
                confirm.append(f"{vid} runs {current}. Installing {version} is a downgrade.")
            if not v["online"]:
                confirm.append(f"{vid} is offline. It receives the offer when it next connects.")
        return errors, confirm, path, name

    def publish(self, sid, body):
        s = self.session(sid)
        errors, confirm, path, name = self.preflight(sid, body)
        if errors:
            raise Problem(" ".join(errors), 409)
        if body.get("dry"):
            return {"confirm": confirm}
        if confirm and body.get("accepted") != confirm:
            raise Problem("Review the warnings before publishing", 409, confirm=confirm)
        if not self.job_lock.acquire(blocking=False):
            raise Problem("Another publish is still running", 409)
        job = {"id": secrets.token_hex(4), "kind": body["kind"], "name": name, "version": body["version"],
               "vehicles": list(dict.fromkeys(body["vehicles"])), "status": "running", "t": now_ms(),
               "log": [f"Requested by {s['user']['email']}"]}
        self.jobs.append(job)

        def log(line):
            job["log"] = (job["log"] + [line])[-60:]

        def work():
            try:
                if job["kind"] == "os":
                    log("Checking the bundle...")
                    self.be.check_same_bundle(job["version"], path)
                for vid in job["vehicles"]:
                    self.be.publish(vid, job["kind"], job["name"], job["version"], path, log)
                job["status"] = "sent"
            except Exception as exc:
                log(f"Failed: {exc}")
                job["status"] = "failed"
            finally:
                self.job_lock.release()
        threading.Thread(target=work, daemon=True).start()
        return {"job": job["id"]}


# ---------------------------------------------------------------- web server
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".svg": "image/svg+xml"}


def make_handler(console, port):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body, ctype="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in (("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                         ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                         ("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def handle_any(self, method):
            try:
                if self.headers.get("Host") not in hosts:  # blocks DNS rebinding
                    raise Problem("Open this console as http://127.0.0.1", 403)
                url = urllib.parse.urlparse(self.path)
                if not url.path.startswith("/api/"):
                    if method != "GET":
                        raise Problem("Not found", 404)
                    name = "index.html" if url.path == "/" else url.path.lstrip("/")
                    full = os.path.join(STATIC, name)
                    if os.path.basename(name) != name or not os.path.isfile(full):
                        raise Problem("Not found", 404)
                    with open(full, "rb") as fh:
                        return self.send(200, fh.read(), TYPES.get(os.path.splitext(name)[1], "application/octet-stream"))
                body = {}
                if method != "GET":
                    if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                        raise Problem("JSON expected", 415)
                    length = int(self.headers.get("Content-Length") or 0)
                    if length > 65536:
                        raise Problem("Too large", 413)
                    body = json.loads(self.rfile.read(length) or b"{}")
                    if not isinstance(body, dict):
                        raise Problem("JSON object expected")
                return self.send(200, self.route(method, url.path.split("/")[2:], body))
            except Problem as exc:
                self.send(exc.code, {"error": str(exc), **exc.extra})
            except (ValueError, KeyError) as exc:
                self.send(400, {"error": f"Bad request: {exc}"})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as exc:
                print("error:", type(exc).__name__, exc, flush=True)
                self.send(500, {"error": f"{type(exc).__name__}: see the console terminal"})

        def route(self, method, p, body):
            if p == ["login"] and method == "POST":
                return console.login(str(body.get("email", "")).strip(), str(body.get("password", "")))
            sid = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
            s = console.session(sid)
            if p == ["state"] and method == "GET":
                return console.state(sid)
            if p == ["logout"] and method == "POST":
                console.sessions.pop(sid, None)
                return {}
            if p == ["owners"] and method != "GET":
                return console.owner(sid, method, body)
            if p == ["desired"] and method != "GET":
                return console.desired(sid, method, body)
            if p == ["publish"] and method == "POST":
                return console.publish(sid, body)
            if p == ["release"] and method == "PUT":
                console.save_release(body)
                return {}
            if p == ["vehicles"] and method == "POST":
                console.save_vehicle(str(body.get("vid", "")).strip(), body, create=True)
                return {}
            if len(p) >= 2 and p[0] == "vehicles" and SAFE.match(p[1]):
                vid = p[1]
                if len(p) == 2 and method == "PUT":
                    console.save_vehicle(vid, body)
                    return {}
                if len(p) == 2 and method == "DELETE":
                    console.remove_vehicle(vid)
                    return {}
                if p[2:] == ["sync"] and method == "POST":
                    console.sync(s["token"], vid)
                    return {}
                if p[2:] == ["decision"] and method == "POST":
                    if body.get("action") not in DECISIONS:
                        raise Problem("Unknown decision")
                    return console.be.decide(s["token"], vid, body["action"])
                if len(p) == 5 and p[2] == "actions" and p[3].isdigit():
                    aid = int(p[3])
                    if p[4] == "log" and method == "GET":
                        return console.be.action_log(vid, aid)
                    if p[4] == "withdraw" and method == "POST":
                        v = next((x for x in console.state(sid)["vehicles"] if x["vid"] == vid), None)
                        if v and v["ota"].get("state") in ("installing", "verifying"):
                            raise Problem("The vehicle is installing now; it cannot be withdrawn", 409)
                        console.be.withdraw(vid, aid)
                        return {}
            raise Problem("Not found", 404)

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

        def do_PUT(self):
            self.handle_any("PUT")

        def do_DELETE(self):
            self.handle_any("DELETE")

    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8890)
    ap.add_argument("--demo", action="store_true", help="sample data; nothing is sent to the hub or a vehicle")
    ap.add_argument("--data", help="folder for the registry file")
    args = ap.parse_args()
    store = Store(args.data or os.path.join(HERE, "data-demo" if args.demo else "data"))
    console = Console(Demo() if args.demo else Live(), store)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(console, args.port))
    print(f"SDV Fleet Console{' (demo)' if args.demo else ''}: http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
