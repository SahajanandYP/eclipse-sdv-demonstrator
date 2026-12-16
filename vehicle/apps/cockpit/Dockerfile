# In-vehicle cockpit app. Base pinned to the digest the other vehicle apps use, so the vehicle already has it.
FROM python:3.11-slim@sha256:61e01f72680f86a5279ad510818ab7b2ee9f049822589d4e34e33e044360356c
ENV PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir pillow==10.4.0 paho-mqtt==2.1.0
COPY cockpit.py ./
CMD ["python", "/app/cockpit.py"]
