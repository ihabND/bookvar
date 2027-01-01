"""Makes a book file from a prepared book, so that other people can read it without any AI model.

python -m simplifier.export 2554 [--to books] [--claude]
"""
import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from simplifier import answers, llm, search
from simplifier.book_file import FORMAT, read_book_file, write_book_file
from simplifier.people import people_in
from simplifier.search import NOT_YET
from simplifier.tools import BookTools

# For each book [{"paragraph": 5, "question": "...", "unknown": true}]. "unknown" is for a question that the story has not
# answered by then. It shows readers that the answers don't spoil anything.
QUESTIONS = Path("questions")
OWN_TEXTS = 1_000_000  # texts that the admin has pasted get numbers above this, Gutenberg is far below


class NotReady(Exception):
    """The book can't be exported. The message tells the admin why."""


def check(book_id: str) -> None:
    folder = search.DATA / book_id
    if not (folder / "vectors.npy").exists():
        raise NotReady("This book is not prepared yet.")
    book = search.load_book(book_id)[0]
    if int(book_id) > OWN_TEXTS and not book.get("public"):
        raise NotReady("This text is not marked as free of copyright, so it can't be given to other people.")
    if "Project Gutenberg" in (folder / "book.json").read_text(encoding="utf-8"):
        raise NotReady("The text still contains the name “Project Gutenberg”. Its licence forbids that in a changed book.")


def find_notes(book_id: str) -> dict[str, dict[str, str]]:
    """The note of everybody whom a reader can click on: {person: {first paragraph of the part: note}}."""
    book, _ = search.load_book(book_id)
    parts = [part for chapter in book["chapters"] for part in chapter["parts"]]
    places = [(person, first, last) for first, last in parts for person in sorted(people_in(book, first, last))]
    found = llm.run_all(f"Notes of {book['title']}", lambda p: search.who_is(book_id, p[0], p[2], think=True), places)
    notes = {}
    for (person, first, _), note in zip(places, found):
        if note["first_seen"] is None:
            continue  # the reader sees this without a note
        if not note["answer"]:
            raise NotReady(f"{llm.NO_ANSWER} It was about “{person}” in paragraph {first}.")
        notes.setdefault(person, {})[str(first)] = note["answer"]
    return notes


def answer_questions(book_id: str) -> list[dict]:
    path = QUESTIONS / f"{book_id}.json"
    asked = search.read_json(path) if path.exists() else []
    found = llm.run_all("Questions", lambda q: answers.answer(q["question"], BookTools(book_id, q["paragraph"])), asked)
    for question, answer in zip(asked, found):
        is_unknown = answer["answer"] == NOT_YET
        if is_unknown != question.get("unknown", False):
            raise NotReady(f"The book {'gave no answer to' if is_unknown else 'should not know an answer to'}: "
                           f"“{question['question']}” (paragraph {question['paragraph']})")
    return [{"paragraph": q["paragraph"], "question": q["question"]} | answer for q, answer in zip(asked, found)]


def make(book_id: str, target: Path) -> Path:
    """Uses stored answers. A model is only asked for what is missing."""
    check(book_id)
    book, _ = search.load_book(book_id)
    info = {"format": FORMAT, "id": int(book_id), "title": book["title"], "author": book["author"],
            "made": datetime.now().isoformat(timespec="seconds")}
    with TemporaryDirectory() as folder:
        for name in ("book.json", "characters.json"):
            shutil.copy(search.DATA / book_id / name, folder)
        for name, content in (("notes.json", find_notes(book_id)), ("questions.json", answer_questions(book_id))):
            (Path(folder) / name).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        target.mkdir(parents=True, exist_ok=True)
        path = write_book_file(info, Path(folder), target)
    read_book_file(path)  # exactly as a reader will open it
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Makes a book file that other people can read without AI.")
    parser.add_argument("book", help="the number of the book")
    parser.add_argument("--to", type=Path, default=Path("books"), help="the folder for the file")
    parser.add_argument("--claude", action="store_true", help="use Claude Code instead of Ollama for what is missing")
    args = parser.parse_args()
    llm.use_claude = args.claude
    try:
        path = make(args.book, args.to)
    except (NotReady, llm.NotAvailable) as problem:
        raise SystemExit(f"Problem: {problem}") from None
    print(f"{path}, {path.stat().st_size / 1e6:.1f} MB. Asked a model {llm.usage['calls']} times.")


if __name__ == "__main__":
    main()
