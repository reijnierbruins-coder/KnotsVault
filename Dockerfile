ARG TOOLCHAIN=ghcr.io/reijnierbruins-coder/knotsvault-toolchain@sha256:ccf7dbfdf7961fb2e5d747a3a8ed0444acdda08c29a3e6fb64d516babe6f478c
FROM ${TOOLCHAIN} AS build
WORKDIR /src
COPY native/ /tmp/kv-native/
COPY vendor/bitcoin-knots-b4c8f9f4.tar.gz /tmp/knots.tar.gz
RUN --network=none echo '1aa37d87d35657c88d96e2bf9c0a2e5adceb512e9d7938fa7db2a8582a9bda3f  /tmp/knots.tar.gz' | sha256sum -c - \
 && tar -xzf /tmp/knots.tar.gz --strip-components=1 -C /src \
 && python3 /tmp/kv-native/apply.py /src \
 && cmake -S . -B /build -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DBUILD_TESTS=OFF -DBUILD_BENCH=OFF -DBUILD_FUZZ_BINARY=OFF -DENABLE_WALLET=ON -DWITH_ZMQ=ON \
 && cmake --build /build --parallel 2 --target bitcoind bitcoin-cli

FROM ${TOOLCHAIN}
COPY --from=build /build/bin/bitcoind /build/bin/bitcoin-cli /usr/local/bin/
COPY app/ /opt/knotsvault/
COPY experimental/indexed-archive/app/indexed_archive.py /opt/knotsvault/indexed_archive.py
ENV PYTHONUNBUFFERED=1
WORKDIR /opt/knotsvault
USER 1000:1000
ENTRYPOINT ["python3", "/opt/knotsvault/server.py"]
