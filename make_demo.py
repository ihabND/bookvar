"""Collects everything the public demo needs in demo-data: the books with their notes and questions, and the dictionary.

python make_demo.py     asks Claude Haiku for what is still missing, such as a new question in the folder questions
"""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from simplifier import book_file, export, llm, search

DEMO_DATA = Path("demo-data")
NOVELS = ["11", "43", "2554", "4217", "64317"]


def find_books() -> list[str]:
    """The novels, and the pasted texts that the admin marked as free of copyright. Only if they are ready."""
    ready = sorted((path.parent.name for path in search.DATA.glob("*/vectors.npy")), key=int)
    return [n for n in ready if n in NOVELS or search.read_json(search.DATA / n / "book.json").get("public")]


def main() -> None:
    llm.use_claude = True
    books = find_books()
    print("Everybody can read these texts in the demo:", *(search.load_book(n)[0]["title"] for n in books), sep="\n  ")
    with TemporaryDirectory() as folder:
        files = [export.make(book_id, Path(folder)) for book_id in books]
        shutil.rmtree(DEMO_DATA, ignore_errors=True)
        for file in files:
            book_file.add_book_file(file, DEMO_DATA)
    shutil.copytree(search.DATA / "wordnet", DEMO_DATA / "wordnet", ignore=shutil.ignore_patterns("downloads"))
    size = sum(path.stat().st_size for path in DEMO_DATA.rglob("*") if path.is_file())
    print(f"\n{len(books)} books in {DEMO_DATA}, {size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
