#!/usr/bin/env bash
# Copies the upstream Eclipse OpenSOVD gateway image (amd64 + arm64) into the hub registry, pinned by digest,
# so vehicles pull it from https://<HUB_HOST>/sdv/opensovd:<version>. Registry-to-registry copy: nothing is built.
# Usage: ./scripts/mirror-opensovd.sh [version]
set -euo pipefail
VERSION="${1:-0.1.1}"
SRC="ghcr.io/eclipse-opensovd/opensovd-gateway@sha256:ff0362d134989d6a8a86182bce04bd7caf169ff804e0ef7804b235ede864eec0"
docker buildx imagetools create --tag "localhost:5000/sdv/opensovd:$VERSION" "$SRC"
curl -fsS "http://127.0.0.1:5000/v2/sdv/opensovd/tags/list"; echo
