# Vehicle SOVD server image: the OpenSOVD gateway image (distroless, already mirrored in the hub registry) with our
# program in place of the upstream binary. Build:  ./build.sh && docker buildx build --platform linux/amd64 \
#   -t localhost:5000/sdv/opensovd:0.2.0 --push -f Dockerfile .
FROM localhost:5000/sdv/opensovd:0.1.1
COPY --chmod=755 dist/sdv-sovd /usr/local/bin/opensovd-gateway
