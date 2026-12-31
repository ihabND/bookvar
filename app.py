"""The reader. Start it with: uvicorn app:app"""
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from simplifier import dictionary, llm, search, speech

app = FastAPI(title="Book Simplifier")


def load(book_id: int) -> tuple[dict, list[dict]]:
    try:
        return search.load_book(str(book_id))
    except FileNotFoundError:
        raise HTTPException(404, "This book has not been prepared yet.") from None


def without_words(vocabulary: dict) -> dict:
    return {key: value for key, value in vocabulary.items() if key != "words"}


@app.get("/api/books")
def list_books() -> list[dict]:
    ids = sorted(int(path.parent.name) for path in search.DATA.glob("*/vectors.npy"))  # the last step writes it
    books = [load(book_id)[0] for book_id in ids]
    return [{"id": b["id"], "title": b["title"], "author": b["author"], "chapters": len(b["chapters"]),
             "vocabulary": without_words(b["vocabulary"])} for b in books]


@app.get("/api/books/{book_id}")
def get_book(book_id: int) -> dict:
    book, characters = load(book_id)
    return {"id": book["id"], "title": book["title"], "author": book["author"], "chapters": book["chapters"],
            "characters": characters}


@app.get("/api/books/{book_id}/words")
def get_words(book_id: int) -> list:
    return load(book_id)[0]["vocabulary"]["words"]


@app.get("/api/books/{book_id}/parts/{number}")
def get_part(book_id: int, number: int) -> dict:
    book, _ = load(book_id)
    parts = [(chapter, part) for chapter, c in enumerate(book["chapters"]) for part in c["parts"]]
    if not 0 <= number < len(parts):
        raise HTTPException(404, "There is no such part.")
    chapter, (first, last) = parts[number]
    return {"first": first, "chapter": chapter, "paragraphs": book["paragraphs"][first:last + 1]}


@app.get("/api/books/{book_id}/who")
def who(book_id: int, name: Annotated[str, Query(max_length=200)], paragraph: Annotated[int, Query(ge=0)]) -> dict:
    book, _ = load(book_id)
    if paragraph >= len(book["paragraphs"]):
        raise HTTPException(404, "There is no such paragraph.")
    try:
        return search.who_is(str(book_id), name, paragraph)
    except llm.NotAvailable as problem:
        raise HTTPException(503, str(problem)) from None


@app.get("/api/define")
def define(word: Annotated[str, Query(max_length=100)]) -> dict:
    return dictionary.define(word)


@app.get("/api/speak")
def speak(text: Annotated[str, Query(min_length=1, max_length=1000)],
          voice: Literal["af_heart", "am_michael", "bf_emma", "bm_george"]) -> FileResponse:
    return FileResponse(speech.speak(text, voice))


app.mount("/", StaticFiles(directory="static", html=True))
