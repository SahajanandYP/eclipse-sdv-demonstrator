"""Shared helpers for SDV vehicle services: config, local MQTT, Kanto app management, small utilities.

Works with paho-mqtt 1.6 and 2.x (Yocto images ship either).
"""
import json
import logging
import os
import shlex
import subprocess
import time

import paho.mqtt.client as mqtt

CONF_PATHS = ["/data/etc/sdv/sdv.conf", "/etc/sdv/sdv.conf"]
STATE_DIR = os.environ.get("SDV_STATE_DIR", "/data/sdv")
APPS_DIR = os.environ.get("SDV_APPS_DIR", "/data/etc/sdv/apps")
DEFAULT_APPS_DIR = "/etc/sdv/apps"

log = logging.getLogger("sdv")


def setup_logging(name: str) -> logging.Logger:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper(),
                        format=f"%(asctime)s {name} %(levelname)s: %(message)s")
    return logging.getLogger(name)


def load_conf() -> dict:
    """KEY=VALUE file; later files override earlier ones; environment overrides both."""
    conf = {
        "VEHICLE_ID": "APM-DBW-01",
        "LOCAL_MQTT_HOST": "127.0.0.1",
        "LOCAL_MQTT_PORT": "1883",
        "KUKSA_HOST": "127.0.0.1",
        "KUKSA_PORT": "55555",
        "CAN_REAL": "can0",
        "CAN_SIM": "vcan0",
        "CAN_BITRATE": "500000",
        "OTA_MIN_SOC": "30",
    }
    for path in reversed(CONF_PATHS):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, value = line.split("=", 1)
                        conf[key.strip()] = value.strip()
    for key in list(conf):
        if key in os.environ:
            conf[key] = os.environ[key]
    return conf


def now_ms() -> int:
    return int(time.time() * 1000)


def topic(conf: dict, suffix: str) -> str:
    return f"sdv/fleet/{conf['VEHICLE_ID']}/{suffix}"


def new_client(client_id: str, clean: bool = True, transport: str = "tcp") -> mqtt.Client:
    try:  # paho-mqtt >= 2.0
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id,
                           clean_session=clean, transport=transport)
    except AttributeError:  # paho-mqtt 1.x
        return mqtt.Client(client_id=client_id, clean_session=clean, transport=transport)


def rc_ok(args) -> bool:
    """on_connect reason code is args[2] in paho 1.x (int) and args[2] in 2.x (ReasonCode)."""
    rc = args[2] if len(args) > 2 else 0
    try:
        return int(getattr(rc, "value", rc)) == 0
    except (TypeError, ValueError):
        return not getattr(rc, "is_failure", False)


class LocalBus:
    """Connection to the vehicle-local Mosquitto (Leda's broker on 127.0.0.1:1883)."""

    def __init__(self, conf: dict, name: str, subscriptions=None, on_message=None):
        self.conf = conf
        self.subs = subscriptions or []
        self.handler = on_message
        self.client = new_client(f"{name}-{conf['VEHICLE_ID']}")
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 10)
        self.client.connect_async(conf["LOCAL_MQTT_HOST"], int(conf["LOCAL_MQTT_PORT"]), keepalive=30)
        self.client.loop_start()

    def _on_connect(self, *args):
        for t in self.subs:
            self.client.subscribe(t, qos=1)

    def _on_message(self, _client, _userdata, msg):
        if self.handler:
            try:
                payload = json.loads(msg.payload.decode() or "null")
            except (ValueError, UnicodeDecodeError):
                payload = None
            try:
                self.handler(msg.topic, payload)
            except Exception:  # keep the service alive on bad input
                logging.getLogger("sdv").exception("handler failed for %s", msg.topic)

    def publish(self, topic_name: str, payload, qos: int = 0, retain: bool = False):
        data = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"))
        self.client.publish(topic_name, data, qos=qos, retain=retain)


def run(cmd, timeout: int = 60) -> tuple[int, str]:
    """Runs a command and returns (exit code, combined output). Never raises for a failing command."""
    if isinstance(cmd, str):
        cmd = shlex.split(cmd)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)


def read_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def os_version() -> str:
    for path in ("/etc/sdv-release",):
        try:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("VERSION="):
                        return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
    return "unknown"


# ---------------- Kanto app management ----------------
# An "app manifest" is a small JSON file: {"name", "version", "image", "args": [...], "cmd": [...]}
# Apps live as Kanto containers; their manifests live in APPS_DIR (defaults copied from /etc/sdv/apps).

def app_manifests() -> dict:
    apps = {}
    for directory in (DEFAULT_APPS_DIR, APPS_DIR):
        if os.path.isdir(directory):
            for fn in sorted(os.listdir(directory)):
                if fn.endswith(".json"):
                    data = read_json(os.path.join(directory, fn), None)
                    if data and "name" in data and "image" in data:
                        apps[data["name"]] = data
    return apps


def kanto_list() -> list | None:
    """[(id, name, status)] from `kanto-cm list`, or None when container management cannot be asked."""
    code, out = run(["kanto-cm", "list"], timeout=20)
    if code != 0:
        return None
    rows = []
    for line in out.splitlines():
        cols = [c.strip() for c in line.split("|")]
        if len(cols) >= 4 and cols[0] and cols[0].lower() != "id" and not cols[0].startswith("-"):
            rows.append((cols[0], cols[1] or cols[0], cols[3]))
    return rows


def kanto_status() -> dict:
    """{container_name: status_text}; if a name exists more than once, a running one wins."""
    result = {}
    for _cid, name, status in kanto_list() or []:
        if name not in result or "running" in status.lower():
            result[name] = status
    return result


def kanto_remove_all(name: str):
    """Removes every container called `name` (by ID, which still works when duplicates exist)."""
    for cid, cname, _status in kanto_list() or []:
        if cname == name:
            run(["kanto-cm", "stop", cid, "-t", "10"], timeout=30)
            run(["kanto-cm", "remove", cid, "-f"], timeout=30)


APP_ENV_KEYS = ("VEHICLE_ID", "LOCAL_MQTT_HOST", "LOCAL_MQTT_PORT", "KUKSA_HOST", "KUKSA_PORT",
                "CAN_REAL", "CAN_SIM", "BATTERY_SCALE", "LOG_LEVEL")  # non-secret settings handed to app containers


def kanto_apply(manifest: dict) -> tuple[bool, str]:
    """(Re)creates one app container from its manifest. Returns (ok, output).
    Apps get the non-secret vehicle settings as environment variables (no credentials enter app containers)."""
    name = manifest["name"]
    conf = load_conf()
    env_args = []
    if manifest.get("sdv_env", True):
        for key in APP_ENV_KEYS:
            if conf.get(key):
                env_args += ["--e", f"{key}={conf[key]}"]
    kanto_remove_all(name)
    cmd = ["kanto-cm", "create", "--name", name] + list(manifest.get("args", [])) + env_args \
        + [manifest["image"]] + list(manifest.get("cmd", []))
    for attempt in range(1, 4):  # first create pulls the image; finished layers are kept between attempts
        code, out = run(cmd, timeout=600)
        if code == 0:
            break
        logging.getLogger("sdv").warning("create %s failed (attempt %d of 3): %s", name, attempt, out[-300:])
        if attempt < 3:
            time.sleep(20)
            kanto_remove_all(name)  # clear a half-created container
    else:
        return False, out
    code, out2 = run(["kanto-cm", "start", "-n", name], timeout=60)
    return code == 0, out + "\n" + out2


def kanto_running(name: str) -> bool:
    status = kanto_status().get(name, "")
    return "running" in status.lower()
