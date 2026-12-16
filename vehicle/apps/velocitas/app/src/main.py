#!/usr/bin/env python3
"""vehicle-gateway 1.1.0 as an Eclipse Velocitas vehicle app (UC4 app update).

Same contract as vehicle_gateway.py 1.0.0 (docs/CONTRACT.md): it publishes the same local MQTT topics and
payloads (live, summary, meta). The difference is the data access: signals come through the Velocitas SDK
and its vehicle model generated from COVESA VSS, instead of a hand-written KUKSA client.
"""
import asyncio
import threading

from velocitas_sdk.vdb.reply import DataPointReply
from velocitas_sdk.vehicle_app import VehicleApp
from vehicle import Vehicle, vehicle

import vehicle_gateway as gw_mod
from sdvcommon import load_conf, setup_logging

APP_VERSION = "1.1.1"
gw_mod.APP_VERSION = APP_VERSION  # meta reports 1.1.0
log = setup_logging("vehicle-gateway")


def _ts_ms(result):
    ts = getattr(result, "timestamp", None)
    if ts is None:
        return None
    if hasattr(ts, "ToMilliseconds"):
        return ts.ToMilliseconds()
    if hasattr(ts, "timestamp"):
        return int(ts.timestamp() * 1000)
    return None


class GatewayApp(VehicleApp):
    def __init__(self, vehicle_client: Vehicle, gateway: gw_mod.Gateway):
        super().__init__()
        self.Vehicle = vehicle_client
        self.gw = gateway
        v = vehicle_client
        self.nodes = {  # VSS path -> generated vehicle-model data point
            "Vehicle.Speed": v.Speed,
            "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current": v.Powertrain.TractionBattery.StateOfCharge.Current,
            "Vehicle.Powertrain.Transmission.CurrentGear": v.Powertrain.Transmission.CurrentGear,
            "Vehicle.Chassis.SteeringWheel.Angle": v.Chassis.SteeringWheel.Angle,
            "Vehicle.OBD.ThrottlePosition": v.OBD.ThrottlePosition,
            "Vehicle.Chassis.Brake.PedalPosition": v.Chassis.Brake.PedalPosition,
            "Vehicle.Chassis.ParkingBrake.IsEngaged": v.Chassis.ParkingBrake.IsEngaged,
        }
        assert set(self.nodes) == set(gw_mod.SIGNALS), "signal list drifted from vehicle_gateway.SIGNALS"

    def _handler(self, path, node):
        async def on_change(reply: DataPointReply):
            result = reply.get(node)
            if result is not None and result.value is not None:
                self.gw.update({path: result.value}, _ts_ms(result))
        return on_change

    async def on_start(self):
        for path, node in self.nodes.items():
            try:
                await node.subscribe(self._handler(path, node))
            except Exception as exc:  # one signal must never stop the others (optional signals may not exist)
                if path in gw_mod.OPTIONAL:
                    log.warning("could not subscribe to %s: %s", path, exc)
                else:
                    raise
        log.info("Velocitas app %s subscribed to %d VSS signals", APP_VERSION, len(self.nodes))


async def main():
    conf = load_conf()
    gateway = gw_mod.Gateway(conf)
    gateway.publish_meta()
    threading.Thread(target=gateway.publisher, daemon=True).start()
    await GatewayApp(vehicle, gateway).run()


if __name__ == "__main__":
    asyncio.run(main())
