# One Dockerfile, one image per app:  docker buildx build --platform linux/amd64 --build-arg APP=can_sim -t <reg>/sdv-can-sim:1.0.0 .
FROM python:3.11-slim
ARG APP
ENV PYTHONUNBUFFERED=1 APP=${APP}
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sdvcommon.py ${APP}.py can_profile.py modbus_client.py ./
COPY profiles ./profiles
CMD ["sh", "-c", "exec python /app/${APP}.py"]
