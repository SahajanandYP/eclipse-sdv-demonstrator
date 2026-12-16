import asyncio
import datetime
import logging
import os
import aiohttp
from kuksa_client.grpc.aio import VSSClient

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("TelemetryApp-v4")

# Configuration
VDB_HOST = os.environ.get("VDB_HOST", "127.0.0.1")
VDB_PORT = int(os.environ.get("VDB_PORT", "55555"))
JETSON_IP = os.environ.get("JETSON_IP", "192.0.2.224")
BACKEND_URL = os.environ.get("BACKEND_URL", f"http://{JETSON_IP}:8000/api/v1/telemetry")
VEHICLE_ID = os.environ.get("VEHICLE_ID", "APM-DBW-01")

GEAR_MAP = {
    0: "Park",
    1: "Reverse",
    2: "Neutral",
    3: "Drive",
    "0": "Park",
    "1": "Reverse",
    "2": "Neutral",
    "3": "Drive"
}

class TelemetryPublisher:
    def __init__(self):
        self.state = {
            "vehicle_id": VEHICLE_ID,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "speed_kmh": 0.0,
            "battery_soc": 100.0,
            "steering_angle": 0.0,
            "drive_mode": "Park",
            "emergency_stop": False
        }
        self.session = None

    async def send_telemetry(self):
        self.state["timestamp"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
        try:
            async with self.session.post(BACKEND_URL, json=self.state, timeout=aiohttp.ClientTimeout(total=2.0)) as resp:
                if resp.status in (200, 201):
                    logger.debug(f"Telemetry sent: {self.state}")
                else:
                    logger.warning(f"Backend returned status {resp.status}")
        except Exception as e:
            logger.warning(f"Failed to post telemetry to {BACKEND_URL}: {e}")

    async def run(self):
        logger.info(f"🚗 Telemetry App v4 Started for {VEHICLE_ID}")
        logger.info(f"🔌 Connecting to Kuksa Databroker at {VDB_HOST}:{VDB_PORT}")
        logger.info(f"☁️ Streaming to Backend at {BACKEND_URL}")

        paths_to_subscribe = [
            "Vehicle.Speed",
            "Vehicle.Powertrain.Battery.StateOfCharge.Current",
            "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current",
            "Vehicle.Chassis.SteeringWheel.Angle",
            "Vehicle.Powertrain.Transmission.CurrentGear",
            "Vehicle.Powertrain.Transmission.SelectedGear"
        ]

        while True:
            try:
                async with VSSClient(VDB_HOST, VDB_PORT) as client:
                    logger.info("Connected to Kuksa Databroker!")
                    periodic_task = asyncio.create_task(self._periodic_sender())
                    
                    try:
                        async for updates in client.subscribe_current_values(paths_to_subscribe):
                            for path, dp in updates.items():
                                if dp is None or dp.value is None:
                                    continue
                                
                                if path == "Vehicle.Speed":
                                    self.state["speed_kmh"] = round(float(dp.value), 2)
                                elif path in ("Vehicle.Powertrain.Battery.StateOfCharge.Current", "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current"):
                                    self.state["battery_soc"] = round(float(dp.value), 1)
                                elif path == "Vehicle.Chassis.SteeringWheel.Angle":
                                    self.state["steering_angle"] = round(float(dp.value), 1)
                                elif path in ("Vehicle.Powertrain.Transmission.CurrentGear", "Vehicle.Powertrain.Transmission.SelectedGear"):
                                    val = dp.value
                                    self.state["drive_mode"] = GEAR_MAP.get(val, str(val))
                            
                            await self.send_telemetry()
                    finally:
                        periodic_task.cancel()
            except Exception as e:
                logger.error(f"Kuksa connection/subscription error: {e}. Reconnecting in 3s...")
                await asyncio.sleep(3)

    async def _periodic_sender(self):
        while True:
            await asyncio.sleep(1.0)
            await self.send_telemetry()

if __name__ == "__main__":
    publisher = TelemetryPublisher()
    asyncio.run(publisher.run())
