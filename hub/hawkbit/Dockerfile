# Eclipse hawkBit update server for linux/arm64 (Jetson).
# Upstream publishes amd64-only images. hawkBit is pure Java, so we copy the application files from the
# official image (a file copy, no emulation needed) onto a multi-arch Eclipse Temurin JRE.
ARG HAWKBIT_VERSION=1.2.1
FROM --platform=linux/amd64 hawkbit/hawkbit-update-server:${HAWKBIT_VERSION} AS upstream

FROM eclipse-temurin:25-jre
RUN groupadd --system hawkbit_group && useradd --system --gid hawkbit_group --home /app hawkbit
WORKDIR /app
COPY --from=upstream --chown=hawkbit:hawkbit_group /app /app
RUN mkdir -p /app/artifactrepo && chown hawkbit:hawkbit_group /app/artifactrepo
USER hawkbit
ENV PROFILES=postgresql X_MS=512m X_MX=1g XX_MAX_METASPACE_SIZE=250m XX_METASPACE_SIZE=250m XSS=300K GC=G1
EXPOSE 8080
VOLUME /app/artifactrepo
ENTRYPOINT ["sh", "-c", "exec java ${JAVA_OPTS} -Dspring.profiles.active=${PROFILES} -Xms${X_MS} -Xmx${X_MX} -XX:MaxMetaspaceSize=${XX_MAX_METASPACE_SIZE} -XX:MetaspaceSize=${XX_METASPACE_SIZE} -Xss${XSS} -XX:+Use${GC}GC -XX:+UseStringDeduplication -XX:+HeapDumpOnOutOfMemoryError org.springframework.boot.loader.launch.JarLauncher \"$@\"", "--"]
