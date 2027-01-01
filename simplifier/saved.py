"""The questions of a book file, which were answered beforehand."""
from simplifier import search


def load_questions(book_id: str) -> list[dict]:
    return search.read_json(search.DATA / book_id / "questions.json")


def questions(book_id: str, read: int | None) -> dict:
    """The questions up to the last paragraph that has been read, the newest first, and where the next one comes.
    A later question could give something away. None shows all of them."""
    found = sorted(load_questions(book_id), key=lambda q: -q["paragraph"])
    later = [q["paragraph"] for q in found if read is not None and q["paragraph"] > read]
    return {"questions": [{"paragraph": q["paragraph"], "question": q["question"]} for q in found[len(later):]],
            "next": min(later, default=None)}


def answer(book_id: str, question: str, read: int) -> dict | None:
    """Only if the reader has come far enough for this question."""
    found = next((q for q in load_questions(book_id) if q["question"] == question and q["paragraph"] <= read), None)
    return found and {"answer": found["answer"], "quotes": found["quotes"]}
