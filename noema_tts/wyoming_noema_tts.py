#!/usr/bin/env python3
"""Wyoming TTS server for NOEMA TTS."""

import argparse
import asyncio
import logging
import struct
import subprocess
from functools import partial
from pathlib import Path

from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.error import Error
from wyoming.event import Event
from wyoming.info import Attribution, Describe, Info, TtsProgram, TtsVoice
from wyoming.server import AsyncEventHandler, AsyncServer
from wyoming.tts import Synthesize

_LOGGER = logging.getLogger("wyoming_noema_tts")

SAMPLES_PER_CHUNK = 2048  # 4096 bytes per chunk (16-bit mono)
VOICE_MAP = {
    "female": "voice_1",
    "male": "voice_2",
    "voice_1": "voice_1",
    "voice_2": "voice_2",
}


class WorkerClient:
    """Async-safe wrapper around persistent noema-tts-worker."""

    def __init__(self, worker_bin: str, core_dir: str, tts_dir: str) -> None:
        self.worker_bin = worker_bin
        self.core_dir = core_dir
        self.tts_dir = tts_dir
        self._lock = asyncio.Lock()
        self._proc: subprocess.Popen[bytes] | None = None

    def _ensure_started(self) -> subprocess.Popen[bytes]:
        if self._proc is None or self._proc.poll() is not None:
            _LOGGER.info("Starting noema-tts-worker (tts_dir=%s)", self.tts_dir)
            self._proc = subprocess.Popen(
                [self.worker_bin, self.core_dir, self.tts_dir],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=None,
            )
        return self._proc

    def _synth_sync(self, voice: str, text: str) -> tuple[int, bytes]:
        proc = self._ensure_started()
        assert proc.stdin is not None and proc.stdout is not None

        clean_text = " ".join(text.replace("\t", " ").splitlines()).strip()
        internal_voice = VOICE_MAP.get(voice.strip(), "voice_1")
        payload = f"{internal_voice}\t{clean_text}\n".encode("utf-8")

        proc.stdin.write(payload)
        proc.stdin.flush()

        header = proc.stdout.read(8)
        if len(header) < 8:
            raise RuntimeError("noema-tts-worker exited unexpectedly while reading header")

        sample_rate, byte_len = struct.unpack("<II", header)
        pcm = b""
        if byte_len > 0:
            pcm = proc.stdout.read(byte_len)
            if len(pcm) < byte_len:
                raise RuntimeError(f"Expected {byte_len} PCM bytes, got {len(pcm)}")
        return sample_rate, pcm

    async def synthesize(self, voice: str, text: str) -> tuple[int, bytes]:
        async with self._lock:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(None, self._synth_sync, voice, text)


class NoemaTtsEventHandler(AsyncEventHandler):
    def __init__(
        self,
        wyoming_info: Info,
        worker: WorkerClient,
        default_voice: str,
        *args,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.wyoming_info = wyoming_info
        self.worker = worker
        self.default_voice = default_voice

    async def handle_event(self, event: Event) -> bool:
        if Describe.is_type(event.type):
            await self.write_event(self.wyoming_info.event())
            _LOGGER.debug("Sent Wyoming info")
            return True

        if Synthesize.is_type(event.type):
            synthesize = Synthesize.from_event(event)
            voice = self.default_voice
            if synthesize.voice and synthesize.voice.name in VOICE_MAP:
                voice = synthesize.voice.name

            text = synthesize.text.strip()
            _LOGGER.info("Synthesizing (%s): %s", voice, text[:120])

            try:
                sample_rate, pcm = await self.worker.synthesize(voice, text)
                await self.write_event(
                    AudioStart(rate=sample_rate, width=2, channels=1).event()
                )

                bytes_per_chunk = SAMPLES_PER_CHUNK * 2
                for offset in range(0, len(pcm), bytes_per_chunk):
                    chunk = pcm[offset : offset + bytes_per_chunk]
                    await self.write_event(
                        AudioChunk(
                            audio=chunk,
                            rate=sample_rate,
                            width=2,
                            channels=1,
                        ).event()
                    )

                await self.write_event(AudioStop().event())
            except Exception as exc:
                _LOGGER.exception("Synthesis failed")
                await self.write_event(
                    Error(text=str(exc), code=exc.__class__.__name__).event()
                )
            return True

        return True


def build_info() -> Info:
    attribution = Attribution(
        name="NOEMA",
        url="https://github.com/e2ret/noema-alice",
    )
    voices = [
        TtsVoice(
            name="female",
            description="NOEMA Женский",
            attribution=attribution,
            installed=True,
            languages=["ru", "ru-RU"],
            version="1.0.0",
        ),
        TtsVoice(
            name="male",
            description="NOEMA Мужской",
            attribution=attribution,
            installed=True,
            languages=["ru", "ru-RU"],
            version="1.0.0",
        ),
    ]
    return Info(
        tts=[
            TtsProgram(
                name="noema-tts",
                description="NOEMA Russian Neural TTS",
                attribution=attribution,
                installed=True,
                voices=voices,
                version="1.0.0",
            )
        ]
    )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", required=True, help="Path to noema-tts-worker")
    parser.add_argument("--core-dir", required=True, help="Path to core config dir")
    parser.add_argument("--tts-dir", required=True, help="Path to tts part dir")
    parser.add_argument("--uri", default="tcp://0.0.0.0:10200")
    parser.add_argument("--voice", default="female", choices=list(VOICE_MAP.keys()))
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not Path(args.core_dir, "meta.json").is_file():
        raise FileNotFoundError(f"Missing meta.json in {args.core_dir}")
    if not Path(args.tts_dir, "meta.json").is_file():
        raise FileNotFoundError(f"Missing meta.json in {args.tts_dir}")

    worker = WorkerClient(args.worker, args.core_dir, args.tts_dir)
    await worker.synthesize(args.voice, "Готов.")

    wyoming_info = build_info()
    server = AsyncServer.from_uri(args.uri)
    _LOGGER.info("Wyoming NOEMA TTS listening on %s (default voice: %s)", args.uri, args.voice)
    await server.run(partial(NoemaTtsEventHandler, wyoming_info, worker, args.voice))


if __name__ == "__main__":
    asyncio.run(main())
