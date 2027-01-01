"""Answers "who is this?" from the text the reader has already read."""
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from simplifier import llm, settings

DATA = settings.DATA
CHUNK_CHARACTERS = 2000
NOT_YET = "The story has not explained this yet."
NOTE_PROMPT = f"""Tell a reader who a character is, in two or three short sentences with everyday words. Use only the passages. State only what a passage says directly about this person. If you are not sure that a detail is about this person, leave it out. Never add anything you know from elsewhere. If the passages do not help, answer: {NOT_YET}"""
TEXT_PROMPT = f"""A reader of a novel has selected some words and wants to know who or what they mean. Explain it in two or three short sentences with everyday words. Use only the passages. The last passage ends where the reader is. Never add anything you know from elsewhere. If the passages do not help, answer: {NOT_YET}"""
NOTE = llm.make_object(answer={"type": "string"})


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def load_book(book_id: str) -> tuple[dict, list[dict]]:
    return read_json(DATA / book_id / "book.json"), read_json(DATA / book_id / "characters.json")


@lru_cache(maxsize=None)
def load_index(book_id: str) -> tuple[list[dict], np.ndarray]:
    return build_chunks(load_book(book_id)[0]), np.load(DATA / book_id / "vectors.npy")


def ready_books() -> list[int]:
    last_file = "info.json" if settings.NO_AI else "vectors.npy"  # the last one that is written
    names = (path.parent.name for path in DATA.glob(f"*/{last_file}"))
    return sorted(int(name) for name in names if name.isdecimal() and name == str(int(name)))


def story_start(book: dict) -> int:
    """The first paragraph after a preface. A preface can give away the whole story, and most readers skip it."""
    chapters = book["chapters"]
    return chapters[1]["parts"][0][0] if len(chapters) > 1 and chapters[0]["title"] == "Opening" else 0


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


def is_known(form: str, person: dict, read_so_far: str) -> bool:
    """Has the book used this name yet? "Miss Anna" is known after "Anna", but not her real name "Countess Orlova"."""
    return any(mentions(read_so_far, [seen]) for seen in person["forms"] if seen in form)


def names_too_early(answer: str, characters: list[dict], read_so_far: str) -> bool:
    """Does the answer use a name that has not appeared yet? Then the model used something it knows from elsewhere."""
    return any(mentions(answer, [form]) and not is_known(form, c, read_so_far) for c in characters for form in c["forms"])


def passages(chunks: list[dict], vectors: np.ndarray, query_vector: np.ndarray, forms: list[str], limit: int,
             start: int = 0) -> list[dict]:
    """The first and latest passages with the name and the most similar ones, all before the limit."""
    allowed = [i for i, chunk in enumerate(chunks) if start <= chunk["first"] and chunk["last"] <= limit]
    named = [i for i in allowed if mentions(chunks[i]["text"], forms)]
    similar = sorted(allowed, key=lambda i: -float(vectors[i] @ query_vector))
    return [chunks[i] for i in sorted({*named[:2], *named[-3:], *similar[:3]})]


def find_text(book_id: str, name: str, forms: list[str], limit: int) -> list[str]:
    chunks, vectors = load_index(book_id)
    query = llm.embed([f"Who is {name}?"])[0]
    start = story_start(load_book(book_id)[0])
    return [c["text"][:3000] for c in passages(chunks, vectors, query, forms, limit, start)]


def saved_note(book_id: str, person_id: str, part_start: int) -> str:
    """From a book file. Each part of the book has one note for each character whom the reader can click on."""
    note = read_json(DATA / book_id / "notes.json").get(person_id, {}).get(str(part_start))
    if not note:
        raise llm.NotAvailable("There is no note about this person here.")
    return note


def who_is(book_id: str, name: str, paragraph: int, think: bool = False) -> dict:
    """name is a character's id or name, or any text that the reader has selected."""
    book, characters = load_book(book_id)
    name = re.sub(r"^(?:the|an?) ", "", name, flags=re.I)
    part_start = next(a for c in book["chapters"] for a, b in c["parts"] if a <= paragraph <= b)
    person = next((c for c in characters if name in (c["id"], c["name"], *c["forms"])), None)
    first_seen = next((i for i, p in enumerate(book["paragraphs"][:paragraph + 1])
                       if mentions(" ".join(p["original"]), person["forms"] if person else [name])), None)
    if person:
        if first_seen is None:
            return {"first_seen": None, "answer": NOT_YET}
        if settings.NO_AI:
            return {"first_seen": first_seen, "answer": saved_note(book_id, person["id"], part_start)}
        # The text before the reader's part, or up to the first appearance if the name is new in this part.
        # So each part has one answer for each character, which can be prepared.
        limit = part_start - 1 if first_seen < part_start else first_seen
        found = (find_text(book_id, person["name"], person["forms"], limit) if first_seen < part_start
                 else [get_text(book, part_start, limit)])
    else:
        llm.refuse_if_offline()
        limit = paragraph
        found = find_text(book_id, name, [name], part_start - 1) + [get_text(book, part_start, limit)[-3000:]]

    read_so_far = get_text(book, 0, limit)
    if person:
        names = [form for form in person["forms"] if mentions(read_so_far, [form])]
        prompt, question = NOTE_PROMPT, f"Who is {' or '.join(names)}?"
    else:
        prompt, question = TEXT_PROMPT, f"Who or what is “{name}”?"
    question = "\n---\n".join(found) + f"\n\n{question}"
    note = llm.cached(prompt, question, NOTE, think=True) or llm.ask(
        prompt, question, NOTE, think=think, purpose="who is this")
    if not note:
        return {"first_seen": first_seen, "answer": None}
    answer = note["answer"]
    if names_too_early(answer, characters, read_so_far):
        answer = NOT_YET
    return {"first_seen": first_seen, "answer": answer}
