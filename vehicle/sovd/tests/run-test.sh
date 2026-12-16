#!/usr/bin/env bash
# Tests the sdv-sovd program (built for x86-64, run under emulation) against a throwaway local MQTT broker and a fake
# diagnostics agent. Nothing touches a vehicle. Run on the Jetson after ./build.sh:  vehicle/sovd/tests/run-test.sh
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
BIN=$HERE/dist/sdv-sovd; MQ=sovd-test-mqtt; SV=sovd-test-server; PORT=18830; HTTP=17690
FAILS=0; check() { if [ "$2" = "1" ]; then echo "PASS $1"; else echo "FAIL $1"; FAILS=$((FAILS+1)); fi; }
cleanup() { docker rm -f $MQ $SV >/dev/null 2>&1; }; trap cleanup EXIT; cleanup
docker run -d --name $MQ --network host --entrypoint sh eclipse-mosquitto:2 -c "printf 'listener $PORT 127.0.0.1\nallow_anonymous true\n' > /tmp/m.conf && exec mosquitto -c /tmp/m.conf" >/dev/null
sleep 2
P() { docker exec $MQ mosquitto_pub -p $PORT "$@"; }
# fake diagnostics agent: answers diag/req on the vehicle's topic
docker exec -d $MQ sh -c "mosquitto_sub -p $PORT -t 'sdv/fleet/TEST-1/diag/req' | while read -r msg; do
  id=\$(echo \"\$msg\" | sed -n 's/.*\"id\": *\"\\([^\"]*\\)\".*/\\1/p'); res=\$(echo \"\$msg\" | sed -n 's/.*\"resource\": *\"\\([^\"]*\\)\".*/\\1/p');
  case \$res in
   faults) d='{\"active\":[{\"code\":\"F-BATT-LOW\",\"severity\":\"warning\",\"text\":\"Traction battery below 15 %\"}],\"history\":[]}';;
   components) d='{\"os_version\":\"3.2.0\",\"containers\":{\"databroker\":\"Running\",\"can-feeder\":\"Running\"},\"services\":{\"sdv-uplink\":\"active\"},\"apps\":{\"can-feeder\":\"1.0.3\",\"cockpit\":\"1.0.4\"}}';;
   system) d='{\"uptime_s\":1234.5,\"data_free_mb\":1500,\"data_total_mb\":6000}';;
  esac
  mosquitto_pub -p $PORT -t \"sdv/fleet/TEST-1/diag/res/\$id\" -m \"{\\\"id\\\":\\\"\$id\\\",\\\"ok\\\":true,\\\"data\\\":\$d}\"
done"
sleep 1
docker run -d --name $SV --platform linux/amd64 --network host -v "$BIN":/sdv-sovd:ro --entrypoint /sdv-sovd -e LOCAL_MQTT_PORT=$PORT -e VEHICLE_ID=TEST-1 \
  localhost:5000/sdv/opensovd:0.1.1 --url http://127.0.0.1:$HTTP/sovd >/dev/null
for i in $(seq 40); do curl -sf -m 2 http://127.0.0.1:$HTTP/sovd/version-info >/dev/null && break; sleep 1; done
sleep 1
P -r -t sdv/fleet/TEST-1/summary -m '{"vid":"TEST-1","t":1,"speed":12.5,"soc":81.0,"gear":1,"steer":-12,"park_brake":false,"can_source":"pcan"}'
P -t sdv/fleet/TEST-1/live -m '{"s":{"Vehicle.Chassis.Brake.PedalPosition":100}}'
P -r -t sdv/fleet/TEST-1/ota/state -m '{"state":"waiting_conditions","blocked_reason":"Shift to Neutral"}'
sleep 1.5
G() { curl -s -m 15 "http://127.0.0.1:$HTTP/sovd/v1/$1"; }
V=$(curl -s -m 10 "http://127.0.0.1:$HTTP/sovd/version-info"); echo "   version-info: $(echo "$V" | cut -c1-200)"; check "server answers version-info" "$(echo "$V" | grep -q "SOVD" && echo 1 || echo 0)"
C=$(G components); check "two components listed" "$(echo "$C" | grep -q 'apm-dbw' && echo "$C" | grep -q 'vehicle-computer' && echo 1 || echo 0)"
D=$(G components/apm-dbw/data); check "vehicle data list" "$(echo "$D" | grep -q 'vehicle.speed' && echo 1 || echo 0)"
chk() { echo "$(G "components/$1/data/$2")" | python3 -c "import sys,json; d=json.load(sys.stdin); v=d.get('data',d).get('value',d.get('value')) if isinstance(d,dict) else None; print(1 if v==$3 else 0)" 2>/dev/null || echo 0; }
check "speed 12.5" "$(chk apm-dbw vehicle.speed 12.5)"
check "battery 81" "$(chk apm-dbw vehicle.battery 81.0)"
check "steering -12" "$(chk apm-dbw vehicle.steering_angle -12.0)"
check "gear forward" "$(chk apm-dbw vehicle.gear "'forward'")"
check "brake applied" "$(chk apm-dbw vehicle.brake_applied True)"
check "parking brake off" "$(chk apm-dbw vehicle.parking_brake False)"
check "data source real vehicle" "$(chk apm-dbw vehicle.data_source "'pcan'")"
check "vehicle id from the broker" "$(chk apm-dbw vehicle.id "'TEST-1'")"
F=$(G components/apm-dbw/data/faults.active); check "active fault from the diagnostics agent" "$(echo "$F" | grep -q 'F-BATT-LOW' && echo 1 || echo 0)"
check "platform version" "$(chk vehicle-computer os.version "'3.2.0'")"
A=$(G components/vehicle-computer/data/apps.versions); check "app versions" "$(echo "$A" | grep -q '1.0.3' && echo 1 || echo 0)"
check "storage free 25 %" "$(chk vehicle-computer system.storage_free_percent 25.0)"
check "update state" "$(chk vehicle-computer updates.state "'waiting_conditions'")"
check "update blocked reason" "$(chk vehicle-computer updates.blocked_reason "'Shift to Neutral'")"
S=$(G components/apm-dbw/data/vehicle.speed); echo "   sample: $S" | cut -c1-200
# diagnostics agent goes away: faults must be an ERROR (never an empty list)
docker exec $MQ pkill mosquitto_sub; sleep 4.5   # the diagnostics answers are cached for 3 s
F2=$(curl -s -m 15 -w ' http=%{http_code}' "http://127.0.0.1:$HTTP/sovd/v1/components/apm-dbw/data/faults.active"); echo "   no agent: $F2" | cut -c1-240
check "no diagnostics answer is an error, not 'no faults'" "$(echo "$F2" | grep -qE 'http=5|nternal|did not answer' && echo 1 || echo 0)"
check "live signals still readable without the agent" "$(chk apm-dbw vehicle.speed 12.5)"
check "write attempts are refused" "$(curl -s -m 10 -o /dev/null -w '%{http_code}' -X PUT -H 'Content-Type: application/json' -d '{"value":1}' "http://127.0.0.1:$HTTP/sovd/v1/components/apm-dbw/data/vehicle.speed" | grep -qE '^(4|5)' && echo 1 || echo 0)"
docker logs $SV 2>&1 | grep -ciE 'panic' | xargs -I{} sh -c 'test {} = 0 && echo "PASS no panics" || echo "FAIL panics in the log"'
echo; [ $FAILS = 0 ] && echo "ALL PASSED" || echo "FAILED: $FAILS"
