"""Collects everything the public demo needs in demo-data: books, character notes, recorded questions and the dictionary.

python make_demo.py     asks Claude Haiku for what is still missing, such as a new question in demo/examples.json
"""
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from prepare import people_in
from simplifier import agent, llm, search
from simplifier.tools import BookTools

DEMO_DATA = Path("demo-data")
EXAMPLES = Path("demo/examples.json")
NOVELS = ["11", "43", "2554", "4217"]


def find_books() -> list[str]:
    """The novels, and the pasted texts that the admin marked as free of copyright. Only if they are ready."""
    ready = sorted((path.parent.name for path in search.DATA.glob("*/vectors.npy")), key=int)
    return [n for n in ready if n in NOVELS or search.read_json(search.DATA / n / "book.json").get("public")]


def use_everything(book_id: str) -> None:
    """Asks for the note of everybody whom a reader of the demo can click on."""
    book, _ = search.load_book(book_id)
    parts = [part for chapter in book["chapters"] for part in chapter["parts"]]
    questions = [(person, last) for first, last in parts for person in sorted(people_in(book, first, last) - {None})]
    llm.run_all(f"Notes of {book['title']}", lambda q: search.who_is(book_id, *q, think=True), questions)


def main() -> None:
    llm.use_claude = True
    books = find_books()
    examples = [e for e in search.read_json(EXAMPLES) if str(e["book"]) in books]
    print("Everybody can read these texts in the demo:", *(search.load_book(n)[0]["title"] for n in books), sep="\n  ")
    for book_id in books:
        if "Project Gutenberg" in (search.DATA / book_id / "book.json").read_text(encoding="utf-8"):
            raise SystemExit(f"Book {book_id} still contains the name “Project Gutenberg”. Its license forbids that here.")

    used, load = set(), llm.load
    llm.load = lambda key: used.add(key) or load(key)  # remembers which stored answers are needed
    for book_id in books:
        use_everything(book_id)
    for example in examples:
        *_, answer = agent.answer(example["question"], BookTools(str(example["book"]), example["paragraph"]))
        print(f"\n{example['question']}\n  {answer['answer']}")
    llm.load = load

    shutil.rmtree(DEMO_DATA, ignore_errors=True)
    for book_id in books:
        (DEMO_DATA / book_id).mkdir(parents=True)
        for name in ("book.json", "characters.json", "vectors.npy"):
            shutil.copy(search.DATA / book_id / name, DEMO_DATA / book_id / name)
    shutil.copytree(search.DATA / "wordnet", DEMO_DATA / "wordnet")
    (DEMO_DATA / "examples.json").write_text(json.dumps(examples, ensure_ascii=False), encoding="utf-8")
    with closing(sqlite3.connect(DEMO_DATA / "cache.sqlite")) as demo, demo:
        demo.execute("CREATE TABLE answers (key TEXT PRIMARY KEY, answer)")
        demo.executemany("INSERT INTO answers VALUES (?, ?)", [(key, answer) for key in used if (answer := load(key))])
        count = demo.execute("SELECT count(*) FROM answers").fetchone()[0]
    size = sum(path.stat().st_size for path in DEMO_DATA.rglob("*") if path.is_file())
    print(f"\n{len(books)} books, {len(examples)} examples and {count} stored answers in {DEMO_DATA}, {size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
