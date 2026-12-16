#!/usr/bin/env python3
"""sdv-ota-agent: Eclipse hawkBit client with user consent, for OS (RAUC) and app (Kanto) updates.

Flow
  1. Poll hawkBit (DDI API, outbound HTTPS). A new action is downloaded and verified in the background.
  2. The offer is published on sdv/fleet/<vid>/ota/state; NOTHING is installed until the user decides
     (unless hawkBit marks the update as forced).
  3. User commands arrive on sdv/fleet/<vid>/ota/cmd: install_now | install_when_parked | later | skip |
     restart_now | restart_later. Installs wait for: Park, speed 0, SoC >= OTA_MIN_SOC.
  4. App modules: the container is replaced via Kanto and health-checked; on failure the old image is restored.
  5. OS module: RAUC installs into the inactive slot, then the CURRENT slot is re-marked active, so nothing
     changes until the user picks "restart now". Then the new slot is activated for the next boot and the
     system reboots. sdv-health-check marks the slot good, or bad and rolls back.
  6. Every step is reported to hawkBit (feedback) and to the app (ota/state).
"""
import hashlib
import json
import os
import shutil
import threading
import time

import requests

from sdvcommon import (APPS_DIR, STATE_DIR, LocalBus, app_manifests, kanto_apply, kanto_running, load_conf,
                       now_ms, os_version, read_json, run, setup_logging, topic, write_json)

log = setup_logging("sdv-ota-agent")
STATE_FILE = os.path.join(STATE_DIR, "ota-state.json")
DL_DIR = os.path.join(STATE_DIR, "ota-downloads")
FETCH_ATTEMPTS = 20
HEALTH_FILE = os.path.join(STATE_DIR, "health.json")
CMD_MAX_AGE_MS = 10 * 60 * 1000   # ignore stale commands delivered after a long offline period
OS_PARTS = {"os"}


class Agent:
    def __init__(self, conf: dict):
        self.conf = conf
        self.vid = conf["VEHICLE_ID"]
        self.base = f"{conf['HAWKBIT_URL'].rstrip('/')}/{conf.get('HAWKBIT_TENANT', 'DEFAULT')}/controller/v1/{self.vid}"
        self.http = requests.Session()
        self.http.headers.update({"Authorization": f"TargetToken {conf['HAWKBIT_TOKEN']}",
                                  "Accept": "application/hal+json"})
        self.lock = threading.RLock()
        self.st = read_json(STATE_FILE, {"state": "idle", "skipped": []})
        if self.st.get("state") == "downloading":
            # The agent was stopped mid-download. Forget the action so the next poll fetches it again;
            # otherwise it matches the stored action_id and is ignored forever.
            log.warning("interrupted download of action %s: will retry", self.st.get("action_id"))
            self.st.update(state="idle", action_id=None, offer=None, progress=0.0, files={})
            write_json(STATE_FILE, self.st)
        self.summary: dict = {}
        self.sleep_s = 30
        self.bus = LocalBus(conf, "sdv-ota-agent", [topic(conf, "ota/cmd"), topic(conf, "summary")], self._on_msg)

    # ---------------- state ----------------
    def save(self, **changes):
        with self.lock:
            self.st.update(changes)
            write_json(STATE_FILE, self.st)
            self.publish()

    def current_versions(self) -> dict:
        apps = {name: m.get("version", "?") for name, m in app_manifests().items()}
        return {"os": os_version(), "apps": apps}

    def publish(self):
        st = self.st
        msg = {"vid": self.vid, "t": now_ms(), "state": st.get("state", "idle"), "current": self.current_versions(),
               "offer": st.get("offer"), "progress": st.get("progress", 0.0),
               "snoozed_until": st.get("snoozed_until"), "blocked_reason": st.get("blocked_reason"),
               "message": st.get("message", "")}
        self.bus.publish(topic(self.conf, "ota/state"), msg, qos=1, retain=True)

    # ---------------- hawkBit DDI ----------------
    def feedback(self, action_id: str, execution: str, finished: str = "none", details=None):
        url = f"{self.base}/deploymentBase/{action_id}/feedback"
        body = {"id": str(action_id), "status": {"execution": execution, "result": {"finished": finished},
                                                 "details": details or []}}
        try:
            r = self.http.post(url, json=body, timeout=20)
            if r.status_code >= 400:
                log.warning("feedback %s/%s rejected: %s %s", execution, finished, r.status_code, r.text[:200])
        except requests.RequestException as exc:
            log.warning("feedback failed (will not retry): %s", exc)

    def poll(self):
        r = self.http.get(self.base, timeout=20)
        r.raise_for_status()
        data = r.json()
        sleep = ((data.get("config") or {}).get("polling") or {}).get("sleep", "00:00:30")
        h, m, s = (int(x) for x in sleep.split(":"))
        self.sleep_s = max(10, h * 3600 + m * 60 + s)
        links = data.get("_links", {})
        if "configData" in links:
            cur = self.current_versions()
            attrs = {"os_version": cur["os"], **{f"app.{k}": v for k, v in cur["apps"].items()}}
            self.http.put(links["configData"]["href"], json={"mode": "merge", "data": attrs}, timeout=20)
        if "cancelAction" in links:
            self.handle_cancel(links["cancelAction"]["href"])
        if "deploymentBase" in links:
            self.handle_deployment(links["deploymentBase"]["href"])

    def handle_cancel(self, href: str):
        cancel = self.http.get(href, timeout=20).json()
        stop_id = str((cancel.get("cancelAction") or {}).get("stopId", ""))
        with self.lock:
            busy = self.st.get("state") in ("installing", "verifying")
            if not busy and self.st.get("action_id") == stop_id:
                self.save(state="idle", offer=None, message="Update was withdrawn by the fleet operator")
        self.http.post(f"{href}/feedback", json={"id": cancel.get("id"), "status": {
            "execution": "rejected" if busy else "closed", "result": {"finished": "success"}}}, timeout=20)

    def handle_deployment(self, href: str):
        dep = self.http.get(href, timeout=60).json()
        action_id = str(dep.get("id"))
        with self.lock:
            if action_id == self.st.get("action_id") or action_id in self.st.get("skipped", []):
                return
            if self.st.get("state") in ("installing", "restart_required", "verifying"):
                log.info("new action %s ignored while another update is in progress", action_id)
                return
        d = dep.get("deployment", {})
        chunks = d.get("chunks", [])
        modules = [{"type": "os" if c.get("part") in OS_PARTS else "app", "name": c.get("name"),
                    "version": c.get("version"),
                    "size": sum(a.get("size", 0) for a in c.get("artifacts", []))} for c in chunks]
        offer = {"action_id": action_id, "name": f"{chunks[0].get('name', 'update')} {chunks[0].get('version', '')}"
                 if len(chunks) == 1 else "Platform update", "modules": modules,
                 "needs_restart": any(m["type"] == "os" for m in modules),
                 "mandatory": d.get("update") == "forced"}
        log.info("new update offered: %s", offer)
        self.save(state="downloading", action_id=action_id, offer=offer, progress=0.0, files={},
                  snoozed_until=None, blocked_reason=None, message="Downloading in the background")
        self.feedback(action_id, "proceeding", details=["Download started"])
        try:
            files = self.download(action_id, chunks)
        except Exception as exc:  # network or checksum problem
            log.error("download failed: %s", exc)
            self.feedback(action_id, "closed", "failure", [f"Download failed: {exc}"])
            self.save(state="failed", message=f"Download failed: {exc}")
            return
        self.feedback(action_id, "downloaded", details=["Downloaded and verified; waiting for user consent"])
        if offer["mandatory"]:
            self.save(files=files, state="waiting_conditions", message="Mandatory update: installs when parked")
        else:
            self.save(files=files, state="offered", progress=1.0,
                      message="Update ready. Install now, when parked, or later.")

    def download(self, action_id: str, chunks: list) -> dict:
        target = os.path.join(DL_DIR, action_id)
        for old in os.listdir(DL_DIR) if os.path.isdir(DL_DIR) else []:  # keep /data from filling up
            if old != str(action_id):
                shutil.rmtree(os.path.join(DL_DIR, old), ignore_errors=True)
        os.makedirs(target, exist_ok=True)
        total = sum(a.get("size", 0) for c in chunks for a in c.get("artifacts", [])) or 1
        done, files = 0, {}
        for c in chunks:
            for a in c.get("artifacts", []):
                links = a.get("_links", {})
                url = (links.get("download") or links.get("download-http") or {}).get("href")
                path = os.path.join(target, os.path.basename(a["filename"]))
                self.fetch(url, path, int(a.get("size") or 0), done, total)
                done += os.path.getsize(path)
                sha = hashlib.sha256()
                with open(path, "rb") as fh:
                    for block in iter(lambda: fh.read(1 << 20), b""):
                        sha.update(block)
                expected = (a.get("hashes") or {}).get("sha256")
                if expected and expected.lower() != sha.hexdigest():
                    os.remove(path)  # corrupt: never resume from it
                    raise ValueError(f"checksum mismatch for {a['filename']}")
                if path.endswith(".raucb"):
                    code, out = run(["rauc", "info", path], timeout=120)
                    if code != 0:
                        raise ValueError(f"RAUC rejected the bundle signature/compatibility: {out[-300:]}")
                files.setdefault(c.get("name"), {"type": "os" if c.get("part") in OS_PARTS else "app",
                                                 "version": c.get("version"), "paths": []})["paths"].append(path)
        return files

    def fetch(self, url: str, path: str, size: int, done_before: int, total: int):
        """Downloads url to path, continuing from what is already on disk after any interruption.
        Gives up only after FETCH_ATTEMPTS attempts in a row that bring no new data."""
        stalled = 0
        while True:
            have = os.path.getsize(path) if os.path.exists(path) else 0
            if size and have > size:
                os.remove(path)
                continue
            if size and have == size:
                return
            try:
                headers = {"Range": f"bytes={have}-"} if have else {}
                with self.http.get(url, stream=True, timeout=60, headers=headers) as r:
                    r.raise_for_status()
                    resumed = have and r.status_code == 206
                    pos = have if resumed else 0  # a server that ignores Range sends the whole file again
                    mark = pos
                    with open(path, "ab" if resumed else "wb") as fh:
                        for block in r.iter_content(1 << 17):
                            fh.write(block)
                            pos += len(block)
                            if pos - mark >= 4 << 20:
                                mark = pos
                                self.st["progress"] = round((done_before + pos) / total, 3)
                                self.publish()
                if not size:
                    return
                problem = "connection closed early"
            except (requests.RequestException, OSError) as exc:
                problem = str(exc)
            now = os.path.getsize(path) if os.path.exists(path) else 0
            if size and now >= size:
                continue
            stalled = 0 if now > have else stalled + 1
            if stalled >= FETCH_ATTEMPTS:
                raise IOError(f"no progress after {stalled} attempts at {now}/{size} bytes: {problem}")
            log.warning("download interrupted at %d/%d bytes (%s); resuming", now, size, problem[:200])
            self.save(progress=round((done_before + now) / total, 3), message="Connection interrupted; resuming")
            time.sleep(min(5 * (stalled + 1), 30))

    # ---------------- user commands ----------------
    def _on_msg(self, t, payload):
        if t.endswith("/summary"):
            if isinstance(payload, dict):
                self.summary = payload
            return
        if not isinstance(payload, dict):
            return
        if payload.get("t") and now_ms() - int(payload["t"]) > CMD_MAX_AGE_MS:
            log.info("ignoring stale command %s", payload)
            return
        action = payload.get("action")
        log.info("user command: %s", payload)
        with self.lock:
            state = self.st.get("state")
            if action in ("install_now", "install_when_parked") and state in ("offered", "waiting_conditions"):
                self.save(state="waiting_conditions", snoozed_until=None,
                          message="Will install as soon as the vehicle is parked")
            elif action == "later" and state in ("offered", "waiting_conditions"):
                until = now_ms() + int(payload.get("minutes") or 60) * 60000
                self.save(state="offered", snoozed_until=until, message="Postponed")
            elif action == "skip" and state in ("offered", "waiting_conditions") and not self.st["offer"]["mandatory"]:
                aid = self.st["action_id"]
                self.feedback(aid, "closed", "failure", ["Skipped by user"])
                self.save(state="idle", offer=None, skipped=(self.st.get("skipped", []) + [aid])[-20:],
                          message="Update skipped")
                shutil.rmtree(os.path.join(DL_DIR, aid), ignore_errors=True)
            elif action == "restart_now" and state == "restart_required":
                threading.Thread(target=self.activate_and_reboot, daemon=True).start()
            elif action == "restart_later" and state == "restart_required":
                self.save(message="Installed. The new version starts at the next restart you choose.")

    def conditions_ok(self) -> str | None:
        s = self.summary
        if not s or now_ms() - int(s.get("t", 0)) > 5000:
            return "No current vehicle data"
        if s.get("soc") is None or s.get("can_source") in (None, "none"):
            return "No vehicle CAN data (check the PCAN adapter and vehicle power)"
        if (s.get("gear") or 0) != 0:
            return "Shift to Neutral"
        if (s.get("speed") or 0) > 0.2:
            return "Vehicle is moving"
        if (s.get("soc") or 0) < float(self.conf.get("OTA_MIN_SOC", 30)):
            return f"Battery below {self.conf.get('OTA_MIN_SOC', 30)} %"
        return None

    # ---------------- install ----------------
    def install(self):
        aid, files = self.st["action_id"], self.st.get("files", {})
        self.save(state="installing", blocked_reason=None, message="Installing")
        self.feedback(aid, "proceeding", details=["User approved; installing"])
        for name, f in files.items():  # apps first: no restart needed
            if f["type"] == "app" and not self.install_app(name, f):
                self.feedback(aid, "closed", "failure", [f"App {name} failed its health check; previous version restored"])
                self.save(state="failed", message=f"{name} {f['version']} failed and was rolled back")
                return
        os_files = [f for f in files.values() if f["type"] == "os"]
        if not os_files:
            self.feedback(aid, "closed", "success", ["Apps updated without restart"])
            self.save(state="success", offer=None, message="Update installed")
            return
        bundle = os_files[0]["paths"][0]
        code, out = run(["rauc", "install", bundle], timeout=1800)
        if code != 0:
            self.feedback(aid, "closed", "failure", [f"rauc install failed: {out[-300:]}"])
            self.save(state="failed", message="OS installation failed; current version unchanged")
            return
        # Keep booting the current slot until the user chooses to restart.
        run(["rauc", "status", "mark-active", "booted"], timeout=30)
        self.feedback(aid, "proceeding", details=["OS installed to inactive slot; waiting for user restart"])
        self.save(state="restart_required", os_version_target=os_files[0]["version"],
                  message="Installed. Restart now or later to start the new version.")

    def install_app(self, name: str, f: dict) -> bool:
        old = app_manifests().get(name)
        new = read_json(f["paths"][0], None)
        if not new or "image" not in new:
            return False
        new.setdefault("name", name)
        new["version"] = f["version"]
        ok, out = kanto_apply(new)
        time.sleep(15)
        if ok and kanto_running(name):
            os.makedirs(APPS_DIR, exist_ok=True)
            write_json(os.path.join(APPS_DIR, f"{name}.json"), new)
            return True
        log.error("app %s failed: %s", name, out[-400:])
        if old:
            kanto_apply(old)
        return False

    def activate_and_reboot(self):
        reason = self.conditions_ok()
        if reason:
            self.save(blocked_reason=reason, message=f"Cannot restart now: {reason}")
            return
        code, out = run(["rauc", "status", "mark-active", "other"], timeout=30)
        if code != 0:
            self.save(message=f"Could not activate the new slot: {out[-200:]}")
            return
        self.save(state="verifying", verify_started=now_ms(), message="Restarting into the new version")
        run(["sync"])
        time.sleep(2)
        run(["systemctl", "reboot"])

    def after_boot(self):
        """Called at start: finish an OS update that was waiting for the post-reboot health check."""
        if self.st.get("state") != "verifying":
            return
        for _ in range(60):  # sdv-health-check writes its verdict within ~3 minutes
            health = read_json(HEALTH_FILE, {})
            if health.get("t", 0) > self.st.get("verify_started", 0):
                break
            time.sleep(5)
        aid = self.st.get("action_id")
        target = self.st.get("os_version_target")
        if os_version() == target and health.get("ok"):
            self.feedback(aid, "closed", "success", [f"Running OS {target}; health check passed"])
            self.save(state="success", offer=None, message=f"Updated to {target}")
        else:
            self.feedback(aid, "closed", "failure", [f"Rolled back; running {os_version()}", health.get("detail", "")])
            self.save(state="rolled_back", offer=None, message=f"New version failed its checks; back on {os_version()}")

    # ---------------- main loop ----------------
    def loop(self):
        self.publish()
        self.after_boot()
        last_poll = 0.0
        while True:
            with self.lock:
                state = self.st.get("state")
                snooze = self.st.get("snoozed_until")
            if state == "offered" and snooze and now_ms() > snooze:
                self.save(snoozed_until=None, message="Reminder: an update is ready to install")
            if state == "waiting_conditions":
                reason = self.conditions_ok()
                if reason:
                    if reason != self.st.get("blocked_reason"):
                        self.save(blocked_reason=reason, message=f"Waiting: {reason}")
                else:
                    self.install()
            if time.monotonic() - last_poll >= self.sleep_s:
                last_poll = time.monotonic()
                try:
                    self.poll()
                except Exception as exc:  # offline or hub down: try again next cycle
                    log.warning("hawkBit poll failed: %s", exc)
            time.sleep(2)


def main():
    conf = load_conf()
    missing = [k for k in ("HAWKBIT_URL", "HAWKBIT_TOKEN") if not conf.get(k)]
    if missing:
        log.error("sdv.conf is missing %s; OTA disabled until configured", ", ".join(missing))
        while True:
            time.sleep(60)
    Agent(conf).loop()


if __name__ == "__main__":
    main()
