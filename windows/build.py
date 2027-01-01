"""Puts everything for the Windows reader into build/Bookvar, which the installer then packs.

python windows/build.py [--books books]     needs uv. Takes the published novels, or the book files in this folder
"""
import argparse
import gzip
import hashlib
import json
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

import wn

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
PARTS = json.loads((HERE / "parts.json").read_text(encoding="utf-8"))
DOWNLOADS = PROJECT / "build" / "parts"
TARGET = PROJECT / "build" / "Bookvar"
# Packages without their own licence text, and the package that has the same one: eSpeak NG is under the GPL 3.
SAME_LICENCE = {"espeakng_loader": "phonemizer"}
MICROSOFT = "msvc-licence.txt"


def checksum(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(name: str, folder: Path | None = None) -> Path:
    """Downloads a part once. A part that is not exactly the one we know stops the build."""
    address, expected = PARTS[name]["address"], PARTS[name]["sha256"]
    folder = folder or DOWNLOADS
    path = folder / address.rsplit("/", 1)[1]
    if path.exists() and checksum(path) == expected:
        return path
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {path.name}", flush=True)
    with urllib.request.urlopen(address) as source, path.open("wb") as target:
        shutil.copyfileobj(source, target)
    if checksum(path) != expected:
        path.unlink()
        raise SystemExit(f"{path.name} is not the file that we know. Somebody has changed it, or the download broke off.")
    return path


def find_books(folder: Path | None) -> list[Path]:
    books = sorted(folder.glob("*.bookvar")) if folder else [fetch(name) for name in PARTS if name.startswith("book-")]
    if not books:
        raise SystemExit("There are no book files.")
    return books


def add_python(python: Path) -> None:
    """The small Python for other programs. It looks only into its own folders, never for another Python."""
    with zipfile.ZipFile(fetch("python")) as file:
        file.extractall(python)
    (python / "python313._pth").write_text("python313.zip\n.\nsite-packages\n..\n", encoding="utf-8")
    with zipfile.ZipFile(fetch("msvc-runtime")) as file:  # the voice needs these two, and not every Windows has them
        for name in file.namelist():
            if Path(name).name.lower() in ("msvcp140.dll", "msvcp140_1.dll"):
                (python / Path(name).name.lower()).write_bytes(file.read(name))
            elif name.endswith("licenses/LICENSE"):
                (python / MICROSOFT).write_bytes(file.read(name))
    subprocess.run(["uv", "pip", "install", "--quiet", "--no-deps", "--only-binary", ":all:", "--python-version", "3.13",
                    "--python-platform", "x86_64-pc-windows-msvc", "--link-mode", "copy",
                    "--target", python / "site-packages", "-r", HERE / "requirements-reader.txt"], check=True)
    for folder in (python / "site-packages" / "bin", python / "site-packages" / "Scripts"):
        shutil.rmtree(folder, ignore_errors=True)  # commands that the reader never uses


def make_dictionary(target: Path) -> None:
    """One file with the English dictionary. It takes a minute, so it is kept for the next build."""
    ready = DOWNLOADS / f"dictionary-{PARTS['dictionary']['sha256'][:12]}"
    if not (ready / "wn.db").exists():
        new = ready.with_suffix(".new")
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        wn.config.data_directory = new
        xml = new / "english.xml"
        with gzip.open(fetch("dictionary")) as source, xml.open("wb") as unpacked:
            shutil.copyfileobj(source, unpacked)
        wn.add(xml, progress_handler=None)
        xml.unlink()
        wn._db.clear_connections()
        new.rename(ready)
    target.mkdir()
    shutil.copy(ready / "wn.db", target)


def add_licences(target: Path, packages: Path) -> None:
    """The licence texts. The page static/licences.html lists them. It links to those of Creative Commons, which allow that."""
    found = {}
    for info in sorted(packages.glob("*.dist-info")):
        name = info.name.split("-")[0]
        texts = [path for folder in (info, packages / name) for path in folder.rglob("*") if path.is_file()
                 and path.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE", "THIRDPARTY"))]
        found[name] = texts
    for name, other in SAME_LICENCE.items():
        found[name] = found[name] or found[other]
    if without := [name for name, texts in found.items() if not texts]:
        raise SystemExit(f"No licence text for {', '.join(without)}")
    for name, texts in found.items():
        for number, path in enumerate(texts):
            (target / name).mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target / name / (f"{number}-{path.name}" if number else path.name))
    shutil.copy(PROJECT / "LICENSE", target / "Bookvar.txt")
    shutil.copy(packages.parent / "LICENSE.txt", target / "Python.txt")
    shutil.copy(next(path for path in found["opentelemetry_api"]), target / "Kokoro voice, Apache 2.0.txt")
    shutil.copy(packages / "_soundfile_data" / "COPYING", target / "libsndfile, LGPL 2.1.txt")
    shutil.move(packages.parent / MICROSOFT, target / "Microsoft Visual C++ runtime.txt")
    for path in (*(PROJECT / "static" / "fonts").glob("*LICENSE*"), *(HERE / "licences").iterdir()):
        shutil.copy(path, target)


def main() -> None:
    parser = argparse.ArgumentParser(description="Puts everything for the Windows reader into build/Bookvar.")
    parser.add_argument("--books", type=Path, help="a folder with book files, instead of the published novels")
    args = parser.parse_args()
    books = find_books(args.books)

    shutil.rmtree(TARGET, ignore_errors=True)
    python = TARGET / "python"
    add_python(python)
    for name in ("simplifier", "static"):
        shutil.copytree(PROJECT / name, TARGET / name, ignore=shutil.ignore_patterns("__pycache__"))
    for path in (PROJECT / "app.py", HERE / "start.py"):
        shutil.copy(path, TARGET)
    (TARGET / "models").mkdir()
    for name in ("voice", "voices"):
        shutil.copy(fetch(name), TARGET / "models")
    make_dictionary(TARGET / "dictionary")
    (TARGET / "books").mkdir()
    for path in books:
        shutil.copy(path, TARGET / "books")
    add_licences(TARGET / "licences", python / "site-packages")
    # Python would otherwise write these files while somebody reads. Then the uninstaller wouldn't know them.
    subprocess.run([python / "python.exe", "-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", TARGET],
                   check=True)
    files = [path for path in TARGET.rglob("*") if path.is_file()]
    print(f"{TARGET}: {len(files)} files, {sum(path.stat().st_size for path in files) / 1e6:.0f} MB, {len(books)} books")


if __name__ == "__main__":
    main()
