FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake pkgconf python3 libevent-dev libsqlite3-dev \
    libboost-dev libzmq3-dev zstd ca-certificates \
 && rm -rf /var/lib/apt/lists/*
