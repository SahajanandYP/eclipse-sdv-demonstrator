#!/usr/bin/env python3
"""Eclipse Symphony -> hawkBit bridge (UC2/UC4 orchestration).

Symphony's HTTP target provider POSTs here when an Instance (solution version on a vehicle target) is applied:
    POST /deploy  {"vid": "APM-DBW-01", "app": "vehicle-gateway", "version": "1.1.0",
                   "manifest": "vehicle-gateway-1.1.0/vehicle-gateway.json"}
The bridge offers that app update through hawkBit (software module with the app manifest as artifact,
distribution set of type "app", soft assignment). The vehicle's OTA agent then asks for consent and
Kanto installs it. Symphony re-applies on every reconcile and its HTTP provider keeps no state, so every
step here is idempotent: existing modules/sets are reused and an already-assigned set is not re-assigned.
Standard library only.
"""
import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MGMT = os.environ.get("HAWKBIT_MGMT", "http://hawkbit:8080/rest/v1")
AUTH = "Basic " + base64.b64encode(
    f"{os.environ['HAWKBIT_ADMIN_USER']}:{os.environ['HAWKBIT_ADMIN_PASSWORD']}".encode()).decode()
RELEASES = os.environ.get("RELEASES_DIR", "/releases")
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")


def call(method, path, body=None, ctype="application/json"):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    req = urllib.request.Request(MGMT + path, data=data, method=method,
                                 headers={"Authorization": AUTH, "Content-Type": ctype, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def find(kind, name, version):
    q = urllib.parse.quote(f"name=={name};version=={version}")
    content = call("GET", f"/{kind}?q={q}&limit=1")["content"]
    return content[0]["id"] if content else None


def upload(module_id, path):
    boundary = uuid.uuid4().hex
    fname = os.path.basename(path)
    with open(path, "rb") as f:
        payload = f.read()
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{fname}\"\r\n"
            f"Content-Type: application/json\r\n\r\n").encode() + payload + f"\r\n--{boundary}--\r\n".encode()
    call("POST", f"/softwaremodules/{module_id}/artifacts", body, f"multipart/form-data; boundary={boundary}")


def deploy(vid, app, version, manifest):
    for v in (vid, app, version):
        if not SAFE.match(v):
            raise ValueError(f"invalid value {v!r}")
    path = os.path.realpath(os.path.join(RELEASES, manifest))
    if not path.startswith(os.path.realpath(RELEASES) + os.sep) or not os.path.isfile(path):
        raise ValueError(f"manifest not found: {manifest}")
    sm = find("softwaremodules", app, version)
    if sm is None:
        sm = call("POST", "/softwaremodules", [{"name": app, "version": version, "type": "application"}])[0]["id"]
        upload(sm, path)
    ds = find("distributionsets", app, version)
    if ds is None:
        ds = call("POST", "/distributionsets",
                  [{"name": app, "version": version, "type": "app", "modules": [{"id": sm}]}])[0]["id"]
    status = decide(history(vid), app, ds)
    if status == "offer":
        call("POST", f"/distributionsets/{ds}/assignedTargets", [{"id": vid, "type": "soft"}])
        status = "offered"
    return {"status": status, "vid": vid, "app": app, "version": version, "distributionSet": ds}


_action_ds = {}  # an action's distribution set never changes


def history(vid):
    """The vehicle's hawkBit actions, newest first, each with the distribution set it carried."""
    base = f"/targets/{urllib.parse.quote(vid)}/actions"
    rows = []
    for a in call("GET", base + "?limit=50&sort=id:DESC")["content"]:
        if a["id"] not in _action_ds:
            href = call("GET", f"{base}/{a['id']}")["_links"]["distributionset"]["href"]
            d = call("GET", "/distributionsets/" + href.rstrip("/").split("/")[-1])
            _action_ds[a["id"]] = (d["id"], d["name"])
        rows.append({"active": bool(a.get("active")), "status": a.get("status"),
                     "ds": _action_ds[a["id"]][0], "name": _action_ds[a["id"]][1]})
    return rows


def decide(rows, app, ds):
    """Symphony re-applies desired state again and again, so this must never disturb an update in progress
    (assigning in hawkBit cancels the pending one) and must not repeat an offer the driver already answered."""
    for a in rows:
        if a["active"]:
            return "already-offered" if a["ds"] == ds else "waiting-for-other-update"
    for a in rows:
        if a["name"] == app and a["status"] != "canceled":
            if a["ds"] == ds:
                return "installed" if a["status"] == "finished" else "failed-or-declined"
            break
    return "offer"


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply(200 if self.path == "/healthz" else 404, {"ok": self.path == "/healthz"})

    def do_POST(self):
        if self.path != "/deploy":
            return self._reply(404, {"error": "not found"})
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            res = deploy(req["vid"], req["app"], req["version"], req["manifest"])
            print("symphony-bridge:", json.dumps(res), flush=True)
            self._reply(200, res)
        except (KeyError, ValueError) as e:
            self._reply(400, {"error": str(e)})
        except urllib.error.HTTPError as e:
            self._reply(502, {"error": f"hawkBit HTTP {e.code}", "detail": e.read()[:300].decode("utf-8", "replace")})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8090), Handler).serve_forever()
