#!/usr/bin/env bash
set -euo pipefail

OPTIONS_FILE="/data/options.json"
MODEL_ROOT="/data/model"
TTS_PART_DIR="${MODEL_ROOT}/tts"
TTS_MODEL_DIR="${TTS_PART_DIR}/model"

VOICE="female"
THREADS="2"
DEBUG="false"

if [[ -f "${OPTIONS_FILE}" ]]; then
  VOICE="$(jq -r '.voice // "female"' "${OPTIONS_FILE}")"
  THREADS="$(jq -r '.threads // 2' "${OPTIONS_FILE}")"
  DEBUG="$(jq -r '.debug // false' "${OPTIONS_FILE}")"
fi

if [[ ! -f "${TTS_MODEL_DIR}/config.yaml" ]]; then
  echo "[noema-tts] Downloading TTS models (~267 MB)..."
  mkdir -p "${MODEL_ROOT}"
  /opt/venv/bin/hf download ai-sage/GigaEdge-Models --include "tts/*" --local-dir "${MODEL_ROOT}"
fi

if [[ -f "${TTS_MODEL_DIR}/config.yaml" ]]; then
  sed -i -E "s/^([[:space:]]*threads:[[:space:]]*)[0-9]+/\1${THREADS}/" "${TTS_MODEL_DIR}/config.yaml"
fi

ARGS=(
  --worker /usr/local/bin/noema-tts-worker
  --core-dir /opt/noema_tts/core
  --tts-dir "${TTS_PART_DIR}"
  --uri "tcp://0.0.0.0:10200"
  --voice "${VOICE}"
)
if [[ "${DEBUG}" == "true" ]]; then
  ARGS+=(--debug)
fi

exec /opt/venv/bin/python3 /opt/noema_tts/wyoming_noema_tts.py "${ARGS[@]}"
