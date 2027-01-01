"""A prepared book as one file that other people can open without any AI model. It is a ZIP with five JSON files."""
import json
import re
import shutil
import time
import zipfile
import zlib
from pathlib import Path

from pydantic import BaseModel, Field, NonNegativeInt, PositiveInt, TypeAdapter, ValidationError

FORMAT = 1  # a higher number means that this version can't read the file
NAMES = {"info.json", "book.json", "characters.json", "notes.json", "questions.json"}
MOST_BYTES = 50_000_000  # of all files together. The longest novel so far has 7 million
DAMAGED = "This book file is damaged. Please download it again."
PATIENCE = 3  # seconds. A virus scanner can hold new files for a moment


class BadBookFile(Exception):
    """The file can't be used. The message tells the reader what to do."""


# ---------- What must be in the files ----------

class Info(BaseModel):
    format: int
    id: PositiveInt
    title: str
    author: str
    made: str


class Chapter(BaseModel):
    title: str
    parts: list[tuple[NonNegativeInt, NonNegativeInt]] = Field(min_length=1)


class Paragraph(BaseModel):
    original: list[str]
    short: list[str]
    words: dict[str, str]
    speaker: str | None
    marks: dict[str, list]


class Book(BaseModel):
    id: str
    title: str
    author: str
    vocabulary: dict
    chapters: list[Chapter] = Field(min_length=1)
    paragraphs: list[Paragraph] = Field(min_length=1)


class Character(BaseModel):
    id: str
    name: str
    full_name: str
    forms: list[str]


class Quote(BaseModel):
    paragraph: NonNegativeInt
    text: str


class Question(BaseModel):
    paragraph: NonNegativeInt
    question: str
    answer: str
    quotes: list[Quote]


def check(files: dict[str, bytes]) -> None:
    """Raises ValueError if something is missing or doesn't fit together."""
    info, book = Info.model_validate_json(files["info.json"]), Book.model_validate_json(files["book.json"])
    TypeAdapter(list[Character]).validate_json(files["characters.json"])
    TypeAdapter(dict[str, dict[str, str]]).validate_json(files["notes.json"])
    questions = TypeAdapter(list[Question]).validate_json(files["questions.json"])
    parts = [part for chapter in book.chapters for part in chapter.parts]
    places = [q.paragraph for q in questions] + [quote.paragraph for q in questions for quote in q.quotes]
    if book.id != str(info.id) or any(first > last for first, last in parts):
        raise ValueError
    if max(last for _, last in parts) >= len(book.paragraphs) or max(places, default=0) >= len(book.paragraphs):
        raise ValueError


# ---------- Writing and reading ----------

def write_book_file(info: dict, folder: Path, target: Path) -> Path:
    """folder holds the other four files. The new file gets the title of the book as its name."""
    title = " ".join(re.sub(r'[\\/:*?"<>|]', "", info["title"]).split())
    path = target / f"{title}.bookvar"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr("info.json", json.dumps(info, ensure_ascii=False))
        for name in sorted(NAMES - {"info.json"}):
            book.write(folder / name, name)
    return path


def unpack(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as book:
        listed = book.infolist()
        # The others are unpacked in one go, so a file of 20 KB could fill the whole memory
        if any(f.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for f in listed):
            raise ValueError
        # the format first, because a newer one can have other files
        if sum(f.file_size for f in listed) <= MOST_BYTES and json.loads(book.read("info.json"))["format"] > FORMAT:
            raise BadBookFile("This book needs the newest Bookvar.")
        if sorted(f.filename for f in listed) != sorted(NAMES):
            raise ValueError
        files, left = {}, MOST_BYTES
        for file in listed:
            with book.open(file) as content:
                files[file.filename] = content.read(left + 1)  # the sizes in the list could be wrong
            left -= len(files[file.filename])
            if left < 0:
                raise BadBookFile("This book file is too large.")
        return files


def read_book_file(path: Path) -> dict[str, bytes]:
    try:
        files = unpack(path)
        check(files)
    # NotImplementedError and RuntimeError: a ZIP with a password or an unknown version
    except (OSError, EOFError, ValueError, KeyError, TypeError, ValidationError, zipfile.BadZipFile, zlib.error,
            NotImplementedError, RuntimeError):
        raise BadBookFile(DAMAGED) from None
    return files


def read_added(folder: Path) -> Info | None:
    """What is known about a book that was added earlier. None if it isn't there or is damaged."""
    try:
        files = {name: (folder / name).read_bytes() for name in NAMES}
        check(files)
    except (OSError, ValueError):
        return None
    return Info.model_validate_json(files["info.json"])


def move(source: Path, target: Path) -> None:
    end = time.monotonic() + PATIENCE
    while True:
        try:
            source.rename(target)
            return
        except PermissionError:
            if time.monotonic() > end:
                raise
            time.sleep(0.1)


def add_book_file(path: Path, data: Path, included: bool = False) -> int:
    """Puts the book into its own folder in data. An older version of it stays until the new one is complete.
    Only a book that is included in the program may have another title than before."""
    files = read_book_file(path)
    info = Info.model_validate_json(files["info.json"])
    book, new, old = data / str(info.id), data / f"{info.id}.new", data / f"{info.id}.old"
    if existing := read_added(book):
        if not included and existing.title.casefold() != info.title.casefold():
            raise BadBookFile(f"This book can't be added, because it has the same number as “{existing.title}”. "
                              "Your books have not changed.")
        if existing.made > info.made:
            return info.id
    for folder in (new, old):
        shutil.rmtree(folder, ignore_errors=True)
    new.mkdir(parents=True)
    for name, content in files.items():
        (new / name).write_bytes(content)
    if book.exists():
        move(book, old)
    try:
        move(new, book)
    except OSError:
        if old.exists():
            move(old, book)
        raise
    shutil.rmtree(old, ignore_errors=True)
    return info.id
