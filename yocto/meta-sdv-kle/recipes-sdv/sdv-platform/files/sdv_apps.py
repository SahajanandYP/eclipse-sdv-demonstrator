#!/usr/bin/env python3
"""sdv-apps: makes sure every vehicle app in the manifests exists and runs as a Kanto container.

  sdv_apps.py ensure   create containers that are missing (boot time); running containers are left alone
  sdv_apps.py list     show manifests and container status
Manifests: /etc/sdv/apps/*.json (shipped with the OS) overridden by /data/etc/sdv/apps/*.json (installed by OTA).
"""
import sys
import time

from sdvcommon import app_manifests, kanto_apply, kanto_list, kanto_remove_all, kanto_status, setup_logging

log = setup_logging("sdv-apps")
# Prototype containers replaced by v3 apps; their Kanto auto-deployer manifests are removed too.
LEGACY = {"feedercan": "/data/var/containers/manifests/feedercan.json",
          "telemetry": "/data/var/containers/manifests/telemetry.json"}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    apps = app_manifests()
    if cmd == "ensure":
        # Acting on an empty list while container management is still starting creates duplicate containers.
        for _ in range(60):
            if kanto_list() is not None:
                break
            time.sleep(3)
        else:
            sys.exit("container management not ready yet")
        for name in apps:
            same = [r for r in kanto_list() or [] if r[1] == name]
            if len(same) > 1:
                log.warning("removing %d duplicate containers of %s", len(same), name)
                kanto_remove_all(name)
    status = kanto_status()
    if cmd == "list":
        for name, m in apps.items():
            print(f"{name:20} {m.get('version', '?'):10} {status.get(name, 'missing'):12} {m['image']}")
        return
    if cmd == "ensure":
        import os
        from sdvcommon import run
        for name, manifest in LEGACY.items():
            if os.path.exists(manifest):
                os.remove(manifest)
            if name in status:
                log.info("removing prototype container %s", name)
                run(["kanto-cm", "remove", "-n", name, "-f"], timeout=60)
        failed = []
        for name, m in apps.items():
            if name in status:
                if "running" not in status[name].lower():
                    log.info("starting existing container %s", name)
                    from sdvcommon import run
                    run(["kanto-cm", "start", "-n", name], timeout=60)
                continue
            log.info("creating %s from %s", name, m["image"])
            ok, out = kanto_apply(m)
            log.info("%s: %s", name, "ok" if ok else f"FAILED {out[-300:]}")
            if not ok:
                failed.append(name)
        if failed:  # exit non-zero so systemd runs "ensure" again
            sys.exit(f"apps not created yet: {', '.join(failed)}")


if __name__ == "__main__":
    main()
