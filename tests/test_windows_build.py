"""The installer contains the work of many people. Nothing may change unnoticed, and everybody must be named."""
import ctypes
import hashlib
import json
import re
from pathlib import Path

import pytest

import make_demo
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
    parts = json.loads(Path("windows/parts.json").read_text(encoding="utf-8"))
    assert {name for name in parts if not name.startswith("book-")} == {
        "python", "msvc-runtime", "voice", "voices", "dictionary"}  # a new part needs a line on the page too


def test_every_novel_of_the_demo_is_in_the_installer():
    parts = json.loads(Path("windows/parts.json").read_text(encoding="utf-8"))
    assert len([name for name in parts if name.startswith("book-")]) == len(make_demo.NOVELS)


def test_the_licence_page_names_the_exact_versions():
    """The GPL and the LGPL want the source code of exactly these versions."""
    import espeakng_loader
    import soundfile
    espeak = ctypes.CDLL(espeakng_loader.get_library_path())
    espeak.espeak_Info.restype = ctypes.c_char_p
    page = Path("static/licences.html").read_text(encoding="utf-8")
    assert f"/espeak-ng/tree/{espeak.espeak_Info(None).decode()}\"" in page
    assert f"/libsndfile/tree/{soundfile.__libsndfile_version__}\"" in page
    assert f"/phonemizer/{versions('windows/requirements-reader.txt')['phonemizer']}/" in page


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


def section(script: str, name: str) -> list[str]:
    """The lines of one part of the installer, without comments."""
    lines = script.split(f"[{name}]\n")[1].split("\n[")[0].splitlines()
    return [line for line in lines if line and not line.startswith(";")]


def test_the_installer_never_touches_notes_without_asking():
    script = Path("windows/bookvar.iss").read_text(encoding="utf-8-sig")
    assert all('Name: "{app}\\' in line for line in section(script, "InstallDelete"))  # an update
    assert section(script, "UninstallDelete") == ['Type: filesandordirs; Name: "{%TEMP}\\bookvar"']
    code = "\n".join(section(script, "Code"))
    assert code.count("DelTree") == 1
    question, _, delete = code.partition("IDYES then")
    assert "DelTree" in delete
    assert "not UninstallSilent" in question and "MB_DEFBUTTON2" in question  # "No" is chosen beforehand


@pytest.fixture
def packages(tmp_path) -> Path:
    """Python with two packages. One has its licence text, and the other one contains somebody else's work."""
    folder = tmp_path / "python" / "site-packages"
    for name in ("opentelemetry_api", "soundfile", "phonemizer", "espeakng_loader"):
        (folder / f"{name}-1.0.dist-info").mkdir(parents=True)
        (folder / f"{name}-1.0.dist-info" / "LICENSE").write_text(name, encoding="utf-8")
    (folder / "_soundfile_data").mkdir()
    (folder / "_soundfile_data" / "COPYING").write_text("LGPL", encoding="utf-8")
    (tmp_path / "python" / "LICENSE.txt").write_text("PSF", encoding="utf-8")
    (tmp_path / "python" / "msvc-licence.txt").write_text("Microsoft", encoding="utf-8")
    return folder


def test_all_licence_texts_are_included(packages, tmp_path):
    build.add_licences(tmp_path / "licences", packages)
    texts = {path.relative_to(tmp_path / "licences").as_posix(): path.read_text(encoding="utf-8")
             for path in (tmp_path / "licences").rglob("*") if path.is_file()}
    assert texts["libsndfile, LGPL 2.1.txt"] == "LGPL"
    assert texts["Microsoft Visual C++ runtime.txt"] == "Microsoft"
    assert "Princeton University" in texts["WordNet.txt"]
    assert not (packages.parent / "msvc-licence.txt").exists()


def test_a_missing_licence_text_stops_the_build(packages, tmp_path):
    (packages / "_soundfile_data" / "COPYING").unlink()
    with pytest.raises((SystemExit, OSError)):
        build.add_licences(tmp_path / "licences", packages)


def test_the_included_books_come_from_known_files(part, tmp_path, monkeypatch):
    monkeypatch.setattr(build, "PARTS", {"book-1": build.PARTS["part"], "python": {}})
    monkeypatch.setattr(build, "DOWNLOADS", tmp_path / "parts")
    assert [path.read_bytes() for path in build.find_books(None)] == [b"the part"]
    (tmp_path / "own").mkdir()
    (tmp_path / "own" / "My.bookvar").touch()
    assert [path.name for path in build.find_books(tmp_path / "own")] == ["My.bookvar"]
    with pytest.raises(SystemExit, match="no book files"):
        build.find_books(tmp_path / "parts")
