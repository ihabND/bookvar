"""The installer contains the work of many people. Nothing may change unnoticed, and everybody must be named."""
import hashlib
import json
import re
from pathlib import Path

import pytest

from simplifier import settings, speech
from windows import build, start


def versions(path: str) -> dict[str, str]:
    return dict(re.findall(r"^([\w-]+)==(\S+)$", Path(path).read_text(encoding="utf-8"), flags=re.M))


def test_the_reader_uses_the_same_versions():
    everywhere, reader = versions("requirements.txt"), versions("windows/requirements-reader.txt")
    shared = everywhere.keys() & reader.keys()
    assert {"fastapi", "uvicorn", "wn", "numpy", "kokoro-onnx", "soundfile"} <= shared
    assert {name: reader[name] for name in shared} == {name: everywhere[name] for name in shared}
    assert not {"spacy", "mcp", "pytest"} & reader.keys()


@pytest.fixture
def part(tmp_path, monkeypatch):
    """A part whose address is a file on this computer."""
    source = tmp_path / "source" / "part.zip"
    source.parent.mkdir()
    source.write_bytes(b"the part")
    parts = {"part": {"address": source.as_uri(), "sha256": hashlib.sha256(b"the part").hexdigest()}}
    monkeypatch.setattr(build, "PARTS", parts)
    return source


def test_a_part_is_downloaded_only_once(part, tmp_path):
    assert build.fetch("part", tmp_path / "parts").read_bytes() == b"the part"
    part.unlink()
    assert build.fetch("part", tmp_path / "parts").read_bytes() == b"the part"


def test_a_changed_part_stops_the_build(part, tmp_path):
    part.write_bytes(b"something else")
    with pytest.raises(SystemExit, match="part.zip"):
        build.fetch("part", tmp_path / "parts")
    assert not list((tmp_path / "parts").iterdir())


def test_a_damaged_old_download_is_replaced(part, tmp_path):
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "part.zip").write_bytes(b"half of it")
    assert build.fetch("part", tmp_path / "parts").read_bytes() == b"the part"


def test_every_part_is_on_the_licence_page():
    page = Path("static/licences.html").read_text(encoding="utf-8").lower()
    others = ["Python", "Kokoro", "eSpeak NG", "libsndfile", "Microsoft", "Open English WordNet", "FrequencyWords",
              "Atkinson Hyperlegible", "Lexend", "OpenDyslexic", "GPL 3", "https://github.com/ihabND/bookvar"]
    missing = [name for name in [*versions("windows/requirements-reader.txt"), *others] if name.lower() not in page]
    assert not missing
    assert json.loads(Path("windows/parts.json").read_text(encoding="utf-8")).keys() == {
        "python", "msvc-runtime", "voice", "voices", "dictionary"}  # a new part needs a line on the page too


def test_the_voice_gets_a_path_without_special_letters(tmp_path, monkeypatch):
    """eSpeak ends the whole program if its folder is called Č."""
    from phonemizer.backend.espeak.api import EspeakAPI
    monkeypatch.setattr(EspeakAPI, "_data_path_argument", EspeakAPI._data_path_argument)  # brings it back afterwards
    data = tmp_path / "Čitač" / "python" / "espeak-ng-data"
    data.mkdir(parents=True)
    (data / "phontab").touch()
    speech.use_simple_path()
    monkeypatch.chdir(tmp_path / "Čitač")
    assert Path(EspeakAPI._data_path_argument(str(data), (1, 52)).decode("ascii")) == Path("python/espeak-ng-data")
    monkeypatch.chdir(tmp_path / "Čitač" / "python" / "espeak-ng-data")
    with pytest.raises(RuntimeError, match="no espeak data"):  # elsewhere its own rules stay
        EspeakAPI._data_path_argument(str(tmp_path), (1, 52))


def test_the_installer_and_the_starter_mean_the_same():
    """The installer waits for a running Bookvar, and the uninstaller offers to delete the reader's folder."""
    script = Path("windows/bookvar.iss").read_text(encoding="utf-8-sig")
    assert f"AppMutex={start.RUNNING}\n" in script
    assert f"{{localappdata}}\\{start.HOME.name}'" in script
    assert "{#Version}" in script and settings.VERSION not in script  # the workflow passes the version on


def test_the_included_books_come_from_known_files(part, tmp_path, monkeypatch):
    monkeypatch.setattr(build, "PARTS", {"book-1": build.PARTS["part"], "python": {}})
    monkeypatch.setattr(build, "DOWNLOADS", tmp_path / "parts")
    assert [path.read_bytes() for path in build.find_books(None)] == [b"the part"]
    (tmp_path / "own").mkdir()
    (tmp_path / "own" / "My.bookvar").touch()
    assert [path.name for path in build.find_books(tmp_path / "own")] == ["My.bookvar"]
    with pytest.raises(SystemExit, match="no book files"):
        build.find_books(tmp_path / "parts")
