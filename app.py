"""The reader. Start it with: uvicorn app:app"""
import json
import shutil
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from simplifier import admin, agent, dictionary, llm, people, search, settings, speech, tracing
from simplifier.tools import BookTools


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Claude Haiku answers new questions in seconds. Without Claude Code, Ollama does it."""
    llm.use_claude = shutil.which("claude") is not None
    async with admin.lifespan(app):
        yield


tracing.start()
app = FastAPI(title="Book Simplifier", lifespan=None if settings.DEMO else lifespan)
if not settings.DEMO:
    app.include_router(admin.router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)


@app.middleware("http")
async def only_from_this_page(request, call_next):
    """Another website that is open in the browser must not be able to change or delete books."""
    if request.method not in ("GET", "HEAD") and request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return JSONResponse({"detail": "This is only allowed from the admin panel."}, 403)
    return await call_next(request)


@app.middleware("http")
async def no_admin_in_the_demo(request, call_next):
    if settings.DEMO and request.url.path.startswith(("/api/admin", "/admin")):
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
    """The demo has recorded examples of questions, because it can't answer new ones."""
    return {"demo": settings.DEMO, "examples": search.read_json(search.DATA / "examples.json") if settings.DEMO else []}


@app.get("/api/books")
def list_books() -> list[dict]:
    ids = sorted(int(path.parent.name) for path in search.DATA.glob("*/vectors.npy"))  # the last step writes it
    books = [load(book_id)[0] for book_id in ids]
    return [{"id": b["id"], "title": b["title"], "author": b["author"], "chapters": len(b["chapters"]),
             "paragraphs": len(b["paragraphs"]), "vocabulary": without_words(b["vocabulary"])} for b in books]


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


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    paragraph: Annotated[int, Field(ge=0)]  # the last one that has been read


@app.post("/api/books/{book_id}/ask")
def ask(book_id: int, asked: Question) -> StreamingResponse:
    """One JSON object per line: first the steps, then the answer or an error."""
    book, _ = load(book_id)
    if asked.paragraph >= len(book["paragraphs"]):
        raise HTTPException(404, "There is no such paragraph.")
    try:
        tools = BookTools(str(book_id), asked.paragraph)
    except FileNotFoundError:
        raise HTTPException(404, "This book has not been prepared yet.") from None

    def lines():
        try:
            for event in agent.answer(asked.question, tools):
                yield json.dumps(event) + "\n"
        except llm.NotAvailable as problem:
            yield json.dumps({"error": str(problem)}) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.get("/api/define")
def define(word: Annotated[str, Query(max_length=100)]) -> dict:
    return dictionary.define(word)


@app.get("/api/speak")
def speak(text: Annotated[str, Query(min_length=1, max_length=1000)],
          voice: Literal["af_heart", "am_michael", "bf_emma", "bm_george"]) -> FileResponse:
    return FileResponse(speech.speak(text, voice))


app.mount("/", StaticFiles(directory="static", html=True))
