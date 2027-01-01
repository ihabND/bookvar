"""The reader. Start it with: uvicorn app:app"""
import logging
import shutil
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from simplifier import answers, dictionary, llm, people, saved, search, settings, speech, tracing
from simplifier.tools import BookTools

if not settings.NO_AI:  # the admin panel prepares books, for which it loads spaCy
    from simplifier import admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Claude Haiku answers new questions in seconds. Without Claude Code, Ollama does it."""
    llm.use_claude = shutil.which("claude") is not None
    async with admin.lifespan(app):
        yield


tracing.start()
app = FastAPI(title="Bookvar", lifespan=None if settings.NO_AI else lifespan)
if not settings.NO_AI:
    app.include_router(admin.router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)


@app.middleware("http")
async def only_from_this_page(request, call_next):
    """Another website that is open in the browser must not be able to change or delete books."""
    if request.method not in ("GET", "HEAD") and request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return JSONResponse({"detail": "This is only allowed from the admin panel."}, 403)
    return await call_next(request)


@app.middleware("http")
async def no_admin_without_ai(request, call_next):
    if settings.NO_AI and request.url.path.startswith(("/api/admin", "/admin")):
        return JSONResponse({"detail": "Not found"}, 404)
    return await call_next(request)


def load(book_id: int) -> tuple[dict, list[dict]]:
    try:
        return search.load_book(str(book_id))
    except FileNotFoundError:
        raise HTTPException(404, "This book has not been prepared yet.") from None


def without_words(vocabulary: dict) -> dict:
    return {key: value for key, value in vocabulary.items() if key != "words"}


def chapter_name(book: dict, chapter: dict) -> str:
    """Many books have the name of the chapter in the line after "Chapter I"."""
    line = book["paragraphs"][chapter["parts"][0][0]]["original"]
    return line[0] if len(line) == 1 and len(line[0].split()) <= 12 and line[0][-1] not in ".,;:”" else ""


@app.middleware("http")
async def always_fresh(request, call_next):
    """The browser asks each time if a file has changed, so nobody sees an old version."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/api/settings")
def get_settings() -> dict:
    """What the pages show depends on this. The Windows starter recognises a running Bookvar by its name."""
    return {"app": "Bookvar", "version": settings.VERSION, "ai": not settings.NO_AI, "demo": settings.DEMO}


@app.get("/api/books")
def list_books() -> list[dict]:
    books = []
    for number in search.ready_books():
        try:
            book, _ = search.load_book(str(number))
            books.append({"id": book["id"], "title": book["title"], "author": book["author"],
                          "chapters": len(book["chapters"]), "paragraphs": len(book["paragraphs"]),
                          "vocabulary": without_words(book["vocabulary"])})
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            logging.exception("Book %s is damaged", number)  # the others must stay readable
    return books


@app.get("/api/books/{book_id}")
def get_book(book_id: int) -> dict:
    book, characters = load(book_id)
    chapters = [chapter | {"name": chapter_name(book, chapter)} for chapter in book["chapters"]]
    first = people.first_places(book["paragraphs"])
    shown = [{"id": c["id"], "names": people.names_over_time(first, c),
              "usual": people.names_over_time(first, c | {"full_name": c["name"]})} for c in characters]
    return {"id": book["id"], "title": book["title"], "author": book["author"], "chapters": chapters,
            "characters": shown}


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
        note = search.who_is(str(book_id), name, paragraph)
    except llm.NotAvailable as problem:
        raise HTTPException(503, str(problem)) from None
    if note["answer"] is None:
        raise HTTPException(503, llm.NO_ANSWER)
    return note


@app.get("/api/books/{book_id}/questions")
def get_questions(book_id: int, read: Annotated[int, Query(ge=0)]) -> dict:
    """Without AI: the saved questions for the part that has been read."""
    if book_id not in search.ready_books() or not settings.NO_AI:
        raise HTTPException(404, "This book has no saved questions.")
    return saved.questions(str(book_id), None if settings.DEMO else read)


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    paragraph: Annotated[int, Field(ge=0)]  # the last one that has been read


@app.post("/api/books/{book_id}/ask")
def ask(book_id: int, asked: Question) -> dict:
    book, _ = load(book_id)
    if asked.paragraph >= len(book["paragraphs"]):
        raise HTTPException(404, "There is no such paragraph.")
    if settings.NO_AI:
        if not (found := saved.answer(str(book_id), asked.question, asked.paragraph)):
            raise HTTPException(404, "This question was not answered beforehand.")
        return found
    try:
        tools = BookTools(str(book_id), asked.paragraph)
    except FileNotFoundError:
        raise HTTPException(404, "This book has not been prepared yet.") from None

    try:
        return answers.answer(asked.question, tools)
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
