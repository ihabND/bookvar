"""Answers "who is this?" from the text the reader has already read."""
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from simplifier import llm

DATA = Path("data")
CHUNK_CHARACTERS = 2000
NOT_YET = "The story has not explained this yet."
NOTE_PROMPT = f"""Tell a reader who a character is, in two or three short sentences with everyday words. Use only the passages. State only what a passage says directly about this person. If you are not sure that a detail is about this person, leave it out. Never add anything you know from elsewhere. If the passages do not help, answer: {NOT_YET}"""
NOTE = llm.make_object(answer={"type": "string"})


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def load_book(book_id: str) -> tuple[dict, list[dict]]:
    return read_json(DATA / book_id / "book.json"), read_json(DATA / book_id / "characters.json")


@lru_cache(maxsize=4)
def load_index(book_id: str) -> tuple[list[dict], np.ndarray]:
    return build_chunks(load_book(book_id)[0]), np.load(DATA / book_id / "vectors.npy")


def get_text(book: dict, first: int, last: int) -> str:
    return "\n".join(" ".join(p["original"]) for p in book["paragraphs"][first:last + 1])


def build_chunks(book: dict) -> list[dict]:
    """Groups paragraphs up to 2,000 characters, never across the border between two parts."""
    chunks = []
    for first, last in (part for chapter in book["chapters"] for part in chapter["parts"]):
        start = first
        for number in range(first, last + 1):
            if number == last or len(get_text(book, start, number + 1)) > CHUNK_CHARACTERS:
                chunks.append({"first": start, "last": number, "text": get_text(book, start, number)})
                start = number + 1
    return chunks


def mentions(text: str, forms: list[str]) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(form)}(?!\w)", text) for form in forms)


def passages(chunks: list[dict], vectors: np.ndarray, query_vector: np.ndarray, forms: list[str], limit: int) -> list[dict]:
    """The first and latest passages with the name and the most similar ones, all before the limit."""
    allowed = [i for i, chunk in enumerate(chunks) if chunk["last"] <= limit]
    named = [i for i in allowed if mentions(chunks[i]["text"], forms)]
    similar = sorted(allowed, key=lambda i: -float(vectors[i] @ query_vector))
    return [chunks[i] for i in sorted({*named[:2], *named[-3:], *similar[:3]})]


def who_is(book_id: str, name: str, paragraph: int, think: bool = False) -> dict:
    """name is a character's id or any text, such as a place. Uses the text before the
    reader's part. If the name is new in this part, it uses the part up to the first appearance.
    So each part has one answer for each character, which can be prepared."""
    book, characters = load_book(book_id)
    person = next((c for c in characters if name in (c["id"], c["name"], *c["forms"])), {"name": name, "forms": [name]})
    first_seen = next((i for i, p in enumerate(book["paragraphs"][:paragraph + 1])
                       if mentions(" ".join(p["original"]), person["forms"])), None)
    if first_seen is None:
        return {"first_seen": None, "answer": NOT_YET}

    part_start = next(a for c in book["chapters"] for a, b in c["parts"] if a <= paragraph <= b)
    if first_seen < part_start:
        limit = part_start - 1
        chunks, vectors = load_index(book_id)
        query = llm.embed([f"Who is {person['name']}?"])[0]
        found = [c["text"][:3000] for c in passages(chunks, vectors, query, person["forms"], limit)]
    else:
        limit = first_seen
        found = [get_text(book, part_start, limit)]

    read_so_far = get_text(book, 0, limit)
    names = [form for form in person["forms"] if mentions(read_so_far, [form])]
    question = "\n---\n".join(found) + f"\n\nWho is {' or '.join(names)}?"
    note = llm.cached(NOTE_PROMPT, question, NOTE, think=True) or llm.ask(NOTE_PROMPT, question, NOTE, think=think)
    answer = note["answer"] if note else NOT_YET
    for other in characters:
        if mentions(answer, other["forms"]) and not mentions(read_so_far, other["forms"]):
            answer = NOT_YET  # the model used something it knows from elsewhere
    return {"first_seen": first_seen, "answer": answer}
