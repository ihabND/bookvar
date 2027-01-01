"""Turns text into speech with Kokoro, on the processor."""
import hashlib
import tempfile
from functools import lru_cache
from pathlib import Path
from threading import Lock

import soundfile
from kokoro_onnx import Kokoro

from simplifier import settings

AUDIO = Path(tempfile.gettempdir()) / "bookvar" if settings.NO_AI else settings.DATA / "audio"
MOST_FILES = 200 if settings.NO_AI else None  # the demo has little space, and readers should not lose theirs
lock = Lock()


@lru_cache(maxsize=1)
def load_voices() -> Kokoro:
    return Kokoro("models/kokoro-v1.0.int8.onnx", "models/voices-v1.0.bin")


def delete_old_files() -> None:
    if MOST_FILES:
        for old in sorted(AUDIO.glob("*.wav"), key=lambda file: file.stat().st_mtime)[:-MOST_FILES]:
            old.unlink()


def speak(text: str, voice: str) -> Path:
    file = AUDIO / f"{hashlib.sha256(f'{voice}|{text}'.encode()).hexdigest()}.wav"
    with lock:  # one text after another
        if not file.exists():
            language = "en-gb" if voice.startswith("b") else "en-us"
            samples, rate = load_voices().create(text.replace("–", "—"), voice=voice, lang=language)
            AUDIO.mkdir(parents=True, exist_ok=True)
            soundfile.write(file, samples, rate)
            delete_old_files()
    return file
