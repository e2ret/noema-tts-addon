# Stage 1: Build TTS runtime + ONNX Runtime and noema-tts-worker
FROM ubuntu:24.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    cmake \
    git \
    ninja-build \
    perl \
    pkg-config \
    python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt
RUN git clone --depth 1 https://github.com/salute-developers/giga-edge-sdk.git /opt/giga-edge-sdk

WORKDIR /opt/giga-edge-sdk
RUN ./tools/scripts/build_giga_edge.sh \
    --target-os linux_x86_64 \
    --module "tts" \
    --build-onnxruntime \
    --skip-tests \
    --giga-edge-args "-DUSE_VITS_BACKEND=ON -DUSE_PRE_SYNTHESIZED_BACKEND=OFF -DONNXRUNTIME_ENABLED=ON"

COPY tts_cli /opt/tts_cli
RUN cmake -S /opt/tts_cli -B /opt/tts_cli/build \
    -DCMAKE_BUILD_TYPE=Release \
    -DGIGA_EDGE_SDK_ROOT=/opt/giga-edge-sdk \
    -DGIGA_EDGE_DEPS_BUILD=/opt/giga-edge-sdk/build_linux_x86_64 \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    && cmake --build /opt/tts_cli/build -j"$(nproc)" --target noema-tts-worker \
    && strip /opt/tts_cli/build/noema-tts-worker

# Stage 2: Self-contained runtime image with embedded TTS models
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    jq \
    libstdc++6 \
    python3 \
    python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir wyoming huggingface_hub \
    && /opt/venv/bin/hf download ai-sage/GigaEdge-Models --include "tts/*" --local-dir /opt/noema_tts/model \
    && rm -rf /opt/noema_tts/model/.cache /root/.cache

COPY --from=builder /opt/tts_cli/build/noema-tts-worker /usr/local/bin/noema-tts-worker
COPY core /opt/noema_tts/core
COPY wyoming_noema_tts.py /opt/noema_tts/wyoming_noema_tts.py
COPY run.sh /run.sh
RUN chmod +x /run.sh /usr/local/bin/noema-tts-worker

EXPOSE 10200
CMD ["/run.sh"]
