# Eclipse Velocitas vehicle app: vehicle-gateway 1.1.1
# Build from vehicle/apps/velocitas (build-images.sh copies sdvcommon.py and vehicle_gateway.py in first).
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 \
    SDV_MIDDLEWARE_TYPE=native \
    SDV_VEHICLEDATABROKER_ADDRESS=grpc://127.0.0.1:55555 \
    SDV_MQTT_ADDRESS=mqtt://127.0.0.1:1883
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY vehicle_model /tmp/vehicle_model
RUN pip install --no-cache-dir /tmp/vehicle_model && rm -rf /tmp/vehicle_model
COPY sdvcommon.py vehicle_gateway.py app/src/main.py app/AppManifest.json ./
CMD ["python", "/app/main.py"]
