"""Admin command: prepares one Project Gutenberg book for the reader.

python prepare.py 11             uses Ollama on this computer: free, but takes hours
python prepare.py 11 --claude    uses Claude: much faster, but costs money
python prepare.py 11 --parts 1   prepares only the first part, as a trial
"""
import argparse
import json
import random
import sys
from pathlib import Path

from simplifier import clean, llm, people, simplify, vocabulary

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


def print_vocabulary(words: dict) -> None:
    print(f"{words['total']} words, {words['unique']} different ones, variety {words['variety']}, "
          f"{words['hard_share']:.1%} hard, {words['average_sentence']} words per sentence")
    print("Hardest words:", ", ".join(w[0] for w in words["words"][:20]))


def load_or_find_characters(book: dict, folder: Path) -> list[dict]:
    path = folder / "characters.json"
    if not path.exists():  # never overwritten, because the admin can edit it
        text = "\n".join(" ".join(p["original"]) for p in book["paragraphs"])
        forms = people.find_forms(text)
        characters = people.group_forms(forms, text)
        if not characters:
            raise llm.NotAvailable("The model could not group the characters. Run the same command again.")
        people.print_doubts(characters, forms, text)
        path.write_text(json.dumps(characters, ensure_ascii=False, indent=1), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def shorten_and_modernise(paragraphs: list[dict], characters: list[dict]) -> None:
    for paragraph, short in zip(paragraphs, llm.run_all("Short sentences", simplify.shorten_paragraph, paragraphs)):
        paragraph["short"] = short
    print(f"Long pieces: {simplify.counts['split']} split, {simplify.counts['kept']} kept their wording")
    simplify.modern_words(paragraphs, {form for person in characters for form in person["forms"]})


def print_samples(paragraphs: list[dict]) -> None:
    changed = [p for p in paragraphs if p["short"] != p["original"]]
    for paragraph in random.Random(1).sample(changed, min(10, len(changed))):
        print("\nBEFORE:", " ".join(paragraph["original"]), "\nAFTER: ", " | ".join(paragraph["short"]))
    print("\nModern words:", {old: new for p in paragraphs for old, new in p["words"].items()})


def prepare(book_id: str, part_limit: int | None) -> None:
    folder = DATA / book_id
    book = load_or_build(book_id, folder)
    parts = sum(len(c["parts"]) for c in book["chapters"])
    print(f"{book['title']} by {book['author']}: {len(book['chapters'])} chapters, {parts} parts, "
          f"{len(book['paragraphs'])} paragraphs")

    if not book["vocabulary"]:
        book["vocabulary"] = vocabulary.measure(book["paragraphs"])
        save(book, folder)
    print_vocabulary(book["vocabulary"])

    characters = load_or_find_characters(book, folder)
    print(f"{len(characters)} characters. Check them in {folder / 'characters.json'}")

    chosen_parts = [part for chapter in book["chapters"] for part in chapter["parts"]][:part_limit]
    paragraphs = book["paragraphs"][:chosen_parts[-1][1] + 1]
    shorten_and_modernise(paragraphs, characters)
    save(book, folder)
    if part_limit:
        print_samples(paragraphs)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare a Project Gutenberg book.")
    parser.add_argument("book", type=int, help="the number in the book's Gutenberg address, such as 11")
    parser.add_argument("--claude", action="store_true", help="use Claude instead of Ollama (costs money)")
    parser.add_argument("--parts", type=int, help="prepare only the first parts, as a trial")
    args = parser.parse_args()
    llm.use_claude = args.claude
    try:
        prepare(str(args.book), args.parts)
    except llm.NotAvailable as problem:
        sys.exit(str(problem))
    finally:
        if llm.claude_tokens:
            print(llm.claude_cost())


if __name__ == "__main__":
    main()
