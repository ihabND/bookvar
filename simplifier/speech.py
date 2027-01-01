"""Turns text into speech with Kokoro, on the processor."""
import hashlib
import tempfile
from functools import lru_cache
from pathlib import Path
from threading import Lock

import soundfile
from kokoro_onnx import Kokoro
from phonemizer.backend.espeak.api import EspeakAPI

from simplifier import settings

AUDIO = Path(tempfile.gettempdir()) / "bookvar" if settings.NO_AI else settings.DATA / "audio"
MOST_FILES = 200 if settings.NO_AI else None  # the demo has little space, and readers should not lose theirs
lock = Lock()


def use_simple_path() -> None:
    """eSpeak, which the voice needs, can't read a folder such as C:\\Users\\Čedomir and then ends the whole program.
    From the folder of the program, its data has a short and simple path."""
    usual = EspeakAPI._data_path_argument

    def argument(data_path, version, tempdir=None) -> bytes:
        path, here = Path(data_path).resolve(), Path.cwd().resolve()
        if (path / "phontab").exists() and path.is_relative_to(here) and path != here:
            return str(path.relative_to(here)).encode()
        return usual(data_path, version, tempdir)

    EspeakAPI._data_path_argument = staticmethod(argument)


@lru_cache(maxsize=1)
def load_voices() -> Kokoro:
    use_simple_path()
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
