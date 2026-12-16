#!/usr/bin/env bash
# Publishes an update through hawkBit and offers it to one vehicle as a SOFT update
# (the vehicle asks the user before installing).
#
#   OS update : ./scripts/release.sh --vid APM-DBW-01 --name "Platform 3.1" --version 3.1.0 \
#                   --os ./bundles/sdv-image-v3.1.raucb
#   App update: ./scripts/release.sh --vid APM-DBW-01 --name "Gateway 1.1" --version 1.1.0 \
#                   --app ../vehicle/kanto/vehicle-gateway.json@1.1.0
#   Both      : pass --os and one or more --app
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .env
MGMT="http://127.0.0.1:8081/rest/v1"
AUTH=(-u "${HAWKBIT_ADMIN_USER}:${HAWKBIT_ADMIN_PASSWORD}")

VID="" NAME="" VERSION="" OS="" APPS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --vid) VID="$2"; shift 2 ;;
    --name) NAME="$2"; shift 2 ;;
    --version) VERSION="$2"; shift 2 ;;
    --os) OS="$2"; shift 2 ;;
    --app) APPS+=("$2"); shift 2 ;;
    *) echo "unknown option $1"; exit 1 ;;
  esac
done
[ -n "$VID" ] && [ -n "$NAME" ] && [ -n "$VERSION" ] || { echo "need --vid, --name and --version"; exit 1; }
[ -n "$OS" ] || [ ${#APPS[@]} -gt 0 ] || { echo "need --os and/or --app"; exit 1; }

json_id() { python3 -c 'import json,sys; d=json.load(sys.stdin); print((d[0] if isinstance(d,list) else d)["id"])'; }
find_id() {
  python3 -c 'import json,sys,urllib.parse,urllib.request,base64
u,p,kind,name,ver=sys.argv[1:6]
q=urllib.parse.quote(f"name=={name};version=={ver}")
req=urllib.request.Request(f"http://127.0.0.1:8081/rest/v1/{kind}?q={q}&limit=1", headers={"Authorization":"Basic "+base64.b64encode(f"{u}:{p}".encode()).decode()})
c=json.loads(urllib.request.urlopen(req).read()).get("content",[])
print(c[0]["id"] if c else "")' "${HAWKBIT_ADMIN_USER}" "${HAWKBIT_ADMIN_PASSWORD}" "$1" "$2" "$3"
}

create_module() {  # name version type file
  local id
  id=$(find_id softwaremodules "$1" "$2")
  if [ -n "$id" ]; then
    echo "$id"
    return
  fi
  id=$(curl -sf "${AUTH[@]}" -X POST -H 'Content-Type: application/json' \
       -d "[{\"name\":\"$1\",\"version\":\"$2\",\"type\":\"$3\"}]" "$MGMT/softwaremodules" | json_id)
  curl -sf "${AUTH[@]}" -X POST -F "file=@$4" "$MGMT/softwaremodules/$id/artifacts" >/dev/null
  echo "$id"
}

MODULES=()
DS_TYPE="app"
if [ -n "$OS" ]; then
  echo "Uploading OS bundle $(basename "$OS") ($(du -h "$OS" | cut -f1))..."
  MODULES+=("$(create_module leda-os "$VERSION" os "$OS")")
  DS_TYPE="os"
fi
for spec in "${APPS[@]}"; do
  file="${spec%@*}"; appver="${spec##*@}"; appname="$(basename "$file" .json)"
  echo "Uploading app $appname $appver..."
  MODULES+=("$(create_module "$appname" "$appver" application "$file")")
done
[ -n "$OS" ] && [ ${#APPS[@]} -gt 0 ] && DS_TYPE="os_app"

mods=$(printf '{"id":%s},' "${MODULES[@]}"); mods="[${mods%,}]"
DS=$(find_id distributionsets "$NAME" "$VERSION")
if [ -z "$DS" ]; then
  DS=$(curl -sf "${AUTH[@]}" -X POST -H 'Content-Type: application/json' \
       -d "[{\"name\":\"$NAME\",\"version\":\"$VERSION\",\"type\":\"$DS_TYPE\",\"modules\":$mods}]" \
       "$MGMT/distributionsets" | json_id)
fi

curl -sf "${AUTH[@]}" -X POST -H 'Content-Type: application/json' \
  -d "[{\"id\":\"$VID\",\"type\":\"soft\"}]" "$MGMT/distributionsets/$DS/assignedTargets" >/dev/null
echo "Offered '$NAME' $VERSION (distribution set $DS, type $DS_TYPE) to $VID as a soft update."
