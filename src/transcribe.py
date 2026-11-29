"""Speech recognition with Whisper models baked into the image."""

import os
import subprocess

import numpy as np

MODELS = {'standard': 'base', 'high': 'small'}


def _threads() -> int:
    # Apify gives one CPU core per 4 GB of memory.
    memory = int(os.environ.get('ACTOR_MEMORY_MBYTES') or 4096)
    return max(1, min(os.cpu_count() or 1, memory // 4096))


def load_audio(path: str) -> np.ndarray:
    # Decode with ffmpeg directly: 16 kHz mono float, what Whisper expects.
    pcm = subprocess.run(
        ['ffmpeg', '-nostdin', '-loglevel', 'error', '-i', path, '-f', 's16le', '-ac', '1', '-ar', '16000', '-'],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0


class Transcriber:
    def __init__(self) -> None:
        self._models: dict = {}

    def _model(self, quality: str):
        name = MODELS.get(quality, 'base')
        if name not in self._models:
            from faster_whisper import WhisperModel
            self._models[name] = WhisperModel(name, device='cpu', compute_type='int8', cpu_threads=_threads())
        return self._models[name]

    def transcribe(self, path: str, quality: str, language: str | None, translate: bool) -> tuple[list[dict], str | None]:
        audio = load_audio(path)
        segments, info = self._model(quality).transcribe(
            audio,
            language=language or None,
            task='translate' if translate else 'transcribe',
            vad_filter=True,
            beam_size=1 if quality == 'standard' else 5,
        )
        out = [{'start': round(s.start, 2), 'end': round(s.end, 2), 'text': s.text.strip()} for s in segments if s.text.strip()]
        return out, info.language
