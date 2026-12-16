#!/usr/bin/env bash
# Publishes the hub on the internet with Tailscale Funnel (needs Tailscale installed, logged in,
# and Funnel allowed in the tailnet policy). Settings persist across reboots.
#   Public  : https://<machine>.<tailnet>.example.net        -> Caddy 127.0.0.1:8080 (vehicles + apps)
#   Private : https://<machine>.<tailnet>.example.net:8443   -> hawkBit UI 127.0.0.1:8081 (tailnet members only)
# Flag syntax changed between Tailscale versions; check `tailscale funnel --help` if a command is rejected.
set -euo pipefail
sudo tailscale funnel --bg 8080
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8081
tailscale funnel status
