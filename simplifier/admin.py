"""The server side of the admin panel: finds, adds, prepares and deletes books.
Books are prepared by prepare.py, one after another. Its log file tells how far it is."""
import csv
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
import urllib.request
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from simplifier import export, llm, search
from simplifier.clean import build_own_text
from simplifier.export import OWN_TEXTS

CATALOG_URL = "https://gutenberg.pglaf.org/cache/epub/feeds/pg_catalog.csv.gz"
STEPS = ["Short sentences", "Modern words", "Who is meant", "Summaries", "Character notes"]
LEAST_WORDS, MOST_WORDS, MOST_CHARACTERS = 50, 50_000, 500_000
PROGRESS = re.compile(rf"({'|'.join(STEPS)}): (\d+) of (\d+)")

router = APIRouter(prefix="/api/admin")


# ---------- Jobs: one book at a time ----------

waiting: list[tuple[int, list[str]]] = []  # the number of the book and the options for prepare.py
running: dict = {}                         # {"book": number, "process": ...} while a book is prepared
changed = threading.Condition()


def work() -> None:
    while True:
        with changed:
            changed.wait_for(lambda: waiting)
            number, options = waiting.pop(0)
            folder = search.DATA / str(number)
            folder.mkdir(parents=True, exist_ok=True)
            with open(folder / "prepare.log", "w", encoding="utf-8") as log:
                command = [sys.executable, "-u", "-X", "utf8", "prepare.py", str(number), *options]
                running.update(book=number, process=subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT))
        running["process"].wait()
        with changed:
            running.clear()
            forget_books()


def forget_books() -> None:
    search.load_book.cache_clear()
    search.load_index.cache_clear()


@asynccontextmanager
async def lifespan(app):
    search.DATA.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=work, daemon=True).start()
    yield
    if running:
        running["process"].terminate()  # finished answers are kept


def refuse_if_busy(number: int) -> None:
    if running.get("book") == number or any(book == number for book, _ in waiting):
        raise HTTPException(409, "This book is being prepared. Stop it first.")


# ---------- The list of all Gutenberg books ----------

def simple(text: str) -> str:
    """Small letters without accents, so that "bronte" finds "Brontë"."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def readable_author(text: str) -> str:
    """"Austen, Jane, 1775-1817; ..." becomes "Jane Austen"."""
    names = [n.strip() for n in text.split(";")[0].split(",")]
    names = [re.sub(r"\s*\(.*?\)", "", n) for n in names if not re.search(r"\d", n)]
    return " ".join([*names[1:2], *names[:1], *names[2:]])


@lru_cache
def catalog() -> dict[int, tuple[str, str]]:
    """The number, title and author of every English book."""
    path = search.DATA / "catalog.csv.gz"
    if not path.exists():
        raise HTTPException(404, "The list of books has not been downloaded yet.")
    with gzip.open(path, "rt", encoding="utf-8", newline="") as file:
        return {int(row["Text#"]): (" ".join(row["Title"].split()), readable_author(row["Authors"]))
                for row in csv.DictReader(file) if row["Type"] == "Text" and "en" in row["Language"].split("; ")}


@lru_cache
def searchable() -> dict[int, str]:
    return {number: simple(f"{title} {author}") for number, (title, author) in catalog().items()}


def find(text: str) -> list[dict]:
    if text.strip().isdigit():
        number = int(text)
        return [{"id": number, "title": catalog()[number][0], "author": catalog()[number][1]}] if number in catalog() else []
    words = simple(text).split()
    found = [n for n, line in searchable().items() if words and all(w in line for w in words)]
    # first the titles that begin with the words; well-known books often have low numbers
    found.sort(key=lambda n: (not searchable()[n].startswith(simple(text).strip()), n))
    return [{"id": n, "title": catalog()[n][0], "author": catalog()[n][1]} for n in found[:20]]


@router.get("/search")
def search_catalog(text: str) -> list[dict]:
    return find(text)


@router.post("/catalog")
def download_catalog() -> dict:
    with urllib.request.urlopen(CATALOG_URL, timeout=60) as response:
        data = response.read()
    search.DATA.mkdir(exist_ok=True)
    (search.DATA / "catalog.csv.gz").write_bytes(data)
    catalog.cache_clear()
    searchable.cache_clear()
    return {"books": len(catalog())}


# ---------- Books ----------

known: dict[int, tuple[float, dict]] = {}  # what was last read from each book.json, and when that file had changed


def describe(number: int) -> dict:
    path = search.DATA / str(number) / "book.json"
    if path.exists() and known.get(number, (0,))[0] != path.stat().st_mtime:
        try:
            book = search.read_json(path)
            words = book["vocabulary"].get("total") or sum(len(s.split()) for p in book["paragraphs"] for s in p["original"])
            known[number] = (path.stat().st_mtime, {"title": book["title"], "author": book["author"],
                                                    "chapters": len(book["chapters"]), "words": words})
        except ValueError:
            pass  # prepare.py is writing the file right now
    if number in known and path.exists():
        return known[number][1]
    try:
        title, author = catalog().get(number, (f"Book {number}", ""))
    except HTTPException:
        title, author = f"Book {number}", ""
    return {"title": title, "author": author, "chapters": 0, "words": 0}


def progress(number: int) -> dict:
    folder = search.DATA / str(number)
    log = folder / "prepare.log"
    lines = [line for line in re.split(r"[\r\n]+", log.read_text(encoding="utf-8", errors="replace")) if line] if log.exists() else []
    found = next((m for line in reversed(lines) if (m := PROGRESS.match(line))), None)
    result = {"step": STEPS.index(found[1]) + 1 if found else 0, "done": int(found[2]) if found else 0,
              "total": int(found[3]) if found else 0, "message": "",
              "warnings": [line.removeprefix("Warning: ") for line in lines if line.startswith("Warning: ")]}
    if running.get("book") == number:
        return result | {"state": "running"}
    if any(book == number for book, _ in waiting):
        return result | {"state": "waiting"}
    if "Ready to read." in lines:
        return result | {"state": "ready"}
    if "Characters found." in lines or (not lines and (folder / "characters.json").exists()):
        return result | {"state": "characters"}
    if lines and (lines[-1].startswith("Problem: ") or any(line.startswith("Traceback") for line in lines)):
        result["message"] = lines[-1].removeprefix("Problem: ")
    return result | {"state": "stopped"}


@router.get("/books")
def list_books() -> list[dict]:
    with changed:
        numbers = {int(p.name) for p in search.DATA.iterdir() if p.is_dir() and p.name.isdigit()}
        numbers |= {number for number, _ in waiting}
        return [{"id": n, **describe(n), **progress(n), "readable": (search.DATA / str(n) / "vectors.npy").exists(),
                 "has_characters": (search.DATA / str(n) / "characters.json").exists()} for n in sorted(numbers)]


class OwnText(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    author: str = Field("", max_length=200)
    text: str
    public: bool = False  # free of copyright, so the public demo may show it


def own_number(own: OwnText) -> int:
    """Made from the text, because counting would give the same number to different texts on two computers."""
    content = "\n".join((own.title.strip(), own.author.strip(), own.text)).encode("utf-8", "replace")
    number = OWN_TEXTS + 1 + int.from_bytes(hashlib.sha256(content).digest()[:4])
    while (search.DATA / str(number)).exists():
        number += 1
    return number


@router.post("/texts")
def add_text(own: OwnText) -> dict:
    words = sum(any(c.isalpha() for c in word) for word in own.text.split())
    if not own.title.strip():
        raise HTTPException(400, "The text needs a title.")
    if len(own.text) > MOST_CHARACTERS:
        raise HTTPException(400, f"The text is too long. It can have {MOST_CHARACTERS:,} letters.")
    if not LEAST_WORDS <= words <= MOST_WORDS:
        raise HTTPException(400, f"The text has {words:,} words. It needs {LEAST_WORDS} to {MOST_WORDS:,}.")
    with changed:
        number = own_number(own)
        try:
            book = build_own_text(own.text, str(number), own.title.strip(), own.author.strip()) | {"public": own.public}
        except ValueError as problem:
            raise HTTPException(400, str(problem)) from None
        folder = search.DATA / str(number)
        folder.mkdir()
        (folder / "book.json").write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
    return {"id": number}


class Order(BaseModel):
    model: Literal["claude", "ollama"]
    only_characters: bool = False


@router.post("/books/{number}/prepare")
def prepare(number: int, order: Order) -> dict:
    with changed:
        refuse_if_busy(number)
        waiting.append((number, ["--claude"] * (order.model == "claude") + ["--characters"] * order.only_characters))
        changed.notify()
    return {}


@router.post("/books/{number}/stop")
def stop(number: int) -> dict:
    with changed:
        waiting[:] = [job for job in waiting if job[0] != number]
        if running.get("book") == number:
            running["process"].terminate()
    return {}


@router.delete("/books/{number}")
def delete(number: int) -> dict:
    with changed:
        refuse_if_busy(number)
        if not (search.DATA / str(number)).is_dir():
            raise HTTPException(404, "There is no such book.")
        shutil.rmtree(search.DATA / str(number))
        forget_books()
    return {}


@router.post("/books/{number}/export")
def export_book(number: int) -> FileResponse:
    """A book file for people without AI. The answer says why if the book isn't ready for that."""
    refuse_if_busy(number)
    folder = Path(tempfile.mkdtemp())
    try:
        path = export.make(str(number), folder)
    except (export.NotReady, llm.NotAvailable) as problem:
        shutil.rmtree(folder)
        raise HTTPException(409, str(problem)) from None
    return FileResponse(path, filename=path.name, background=BackgroundTask(shutil.rmtree, folder))


# ---------- Characters ----------

class Character(BaseModel):
    id: str = ""
    name: str = Field(min_length=1)
    full_name: str = ""
    gender: Literal["m", "f", ""] = ""
    forms: list[str] = Field(min_length=1)


def count_uses(number: int, characters: list[dict]) -> dict[str, int]:
    book = search.read_json(search.DATA / str(number) / "book.json")
    text = "\n".join(" ".join(p["original"]) for p in book["paragraphs"])
    return {form: len(re.findall(rf"(?<!\w){re.escape(form)}(?!\w)", text)) for c in characters for form in c["forms"]}


@router.get("/books/{number}/characters")
def get_characters(number: int) -> dict:
    path = search.DATA / str(number) / "characters.json"
    if not path.exists():
        raise HTTPException(404, "The characters have not been found yet.")
    characters = search.read_json(path)
    return {"characters": characters, "uses": count_uses(number, characters)}


@router.put("/books/{number}/characters")
def save_characters(number: int, characters: list[Character]) -> dict:
    if len({c.name for c in characters}) < len(characters):
        raise HTTPException(400, "Two people have the same short name. Give each person a different one.")
    ids = [int(c.id[1:]) for c in characters if re.fullmatch(r"c\d+", c.id)]
    for character in characters:
        if not re.fullmatch(r"c\d+", character.id):
            ids.append(max(ids, default=0) + 1)
            character.id = f"c{ids[-1]}"
        character.full_name = character.full_name or character.name
    result = [c.model_dump() for c in characters]
    with changed:
        refuse_if_busy(number)
        (search.DATA / str(number) / "characters.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        forget_books()
    return {"unused": [form for form, uses in count_uses(number, result).items() if not uses]}
