"""Finds what was prepared for a book: notes about its characters, and questions with their answers."""
from simplifier import search


def note(book_id: str, person_id: str, part_start: int) -> str | None:
    """Each part of the book has one note for each character. part_start is the first paragraph of the part."""
    notes = search.read_json(search.DATA / book_id / "notes.json")
    return notes.get(person_id, {}).get(str(part_start))


def load_questions(book_id: str) -> list[dict]:
    return search.read_json(search.DATA / book_id / "questions.json")


def questions(book_id: str, read: int | None) -> dict:
    """The questions up to the last paragraph that has been read, the newest first, and where the next one comes.
    A later question could give something away. None shows all of them."""
    found = sorted(load_questions(book_id), key=lambda q: -q["paragraph"])
    later = [q["paragraph"] for q in found if read is not None and q["paragraph"] > read]
    return {"questions": [{"paragraph": q["paragraph"], "question": q["question"]} for q in found[len(later):]],
            "next": min(later, default=None)}


def answer(book_id: str, question: str) -> dict | None:
    found = next((q for q in load_questions(book_id) if q["question"] == question), None)
    return found and {"answer": found["answer"], "quotes": found["quotes"]}
