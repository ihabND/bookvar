"""Admin command: prepares one Project Gutenberg book for the reader.

python prepare.py 11
"""
import argparse
import json
from pathlib import Path

from simplifier import clean

DATA = Path("data")


def load_or_build(book_id: str, folder: Path) -> dict:
    path = folder / "book.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    book = clean.build_book(clean.download(book_id, folder), book_id)
    save(book, folder)
    return book


def save(book: dict, folder: Path) -> None:
    (folder / "book.json").write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Prepare a Project Gutenberg book.")
    parser.add_argument("book", type=int, help="the number in the book's Gutenberg address, such as 11")
    args = parser.parse_args()
    book_id, folder = str(args.book), DATA / str(args.book)

    book = load_or_build(book_id, folder)
    parts = sum(len(c["parts"]) for c in book["chapters"])
    print(f"{book['title']} by {book['author']}: {len(book['chapters'])} chapters, {parts} parts, "
          f"{len(book['paragraphs'])} paragraphs")


if __name__ == "__main__":
    main()
