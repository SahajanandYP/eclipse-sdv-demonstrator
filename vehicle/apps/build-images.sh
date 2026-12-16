#!/usr/bin/env bash
# Builds the vehicle app images for the x86-64 Leda VM and pushes them to the registry.
# Usage: ./build-images.sh [version]   (pushes to the hub registry localhost:5000/sdv; vehicles pull <HUB_HOST>/sdv/...)
set -euo pipefail
cd "$(dirname "$0")"
VERSION="${1:-1.0.0}"; REGISTRY="${REGISTRY:-localhost:5000/sdv}"
cp ../services/sdvcommon.py .
for app in can_sim can_feeder vehicle_gateway; do
  name="sdv-$(echo "$app" | tr _ -)"
  docker buildx build --platform linux/amd64 --build-arg APP="$app" -t "$REGISTRY/$name:$VERSION" --push .
done
# Eclipse Velocitas edition of the gateway (UC4 app update): same topics, Velocitas SDK + VSS vehicle model.
VELOCITAS_VERSION="${VELOCITAS_VERSION:-1.1.0}"
cp sdvcommon.py vehicle_gateway.py velocitas/
docker buildx build --platform linux/amd64 -t "$REGISTRY/sdv-vehicle-gateway:$VELOCITAS_VERSION" --push velocitas
rm -f velocitas/sdvcommon.py velocitas/vehicle_gateway.py
docker buildx build --platform linux/amd64 -t "$REGISTRY/sdv-cockpit:1.0.3" --push cockpit
rm -f sdvcommon.py
