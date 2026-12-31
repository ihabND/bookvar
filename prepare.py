"""Admin command: prepares one Project Gutenberg book for the reader.

python prepare.py 11             uses Ollama on this computer: free, but takes hours
python prepare.py 11 --claude    uses Claude Code: much faster, counts towards your Claude plan
python prepare.py 11 --parts 1   prepares only the first part, as a trial
python prepare.py 11 --characters    stops after finding the characters, so that you can correct them first
python prepare.py 11 --search-only   only what the evaluation needs, in data/eval, so that readers don't see the book
"""
import argparse
import json
import random
import sys
import time
import urllib.error
from pathlib import Path

import numpy as np

from simplifier import clean, llm, people, search, simplify, tracing, vocabulary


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
        characters = people.group_forms(forms, text) if forms else []  # a short text may have no names
        if forms and not characters:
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


def print_marks(paragraphs: list[dict]) -> None:
    marks = [(p, mark) for p in paragraphs for mark in p["marks"]["original"] if mark[4] != "name"]
    marks += [(p, None) for p in paragraphs if p["speaker"]]
    for paragraph, mark in random.Random(1).sample(marks, min(30, len(marks))):
        if mark:
            index, start, end, character, _ = mark
            sentence = paragraph["original"][index]
            print(f"{character}: {sentence[:start]}[{sentence[start:end]}]{sentence[end:]}")
        else:
            print(f"{paragraph['speaker']} says: {' '.join(paragraph['original'])[:150]}")


def add_summaries(book: dict, chapters: list[dict]) -> None:
    texts = [search.get_text(book, c["parts"][0][0], c["parts"][-1][1]) for c in chapters]
    for chapter, summary in zip(chapters, llm.run_all("Summaries", simplify.summarise, texts)):
        chapter["summary"] = summary


def save_index(book: dict) -> None:
    np.save(search.DATA / book["id"] / "vectors.npy", llm.embed([c["text"] for c in search.build_chunks(book)]))


def people_in(book: dict, first: int, last: int) -> set[str]:
    """Everybody whom the reader can click on in this part, also behind "he" and "she"."""
    paragraphs = book["paragraphs"][first:last + 1]
    marks = [mark for p in paragraphs for version in p["marks"].values() for mark in version]
    return {mark[3] for mark in marks} | {p["speaker"] for p in paragraphs}


def prepare_notes(book: dict, characters: list[dict], parts: list[list[int]], think: bool) -> None:
    """Asks "who is this?" for every character in every part, so that readers get the answer at once."""
    save_index(book)
    questions = [(person["id"], last) for first, last in parts for person in characters
                 if person["id"] in people_in(book, first, last)
                 or search.mentions(search.get_text(book, first, last), person["forms"])]
    llm.run_all("Character notes", lambda q: search.who_is(book["id"], *q, think=think), questions)


def prepare(book_id: str, part_limit: int | None, think: bool, only_characters: bool = False,
            search_only: bool = False) -> None:
    folder = search.DATA / book_id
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
    if only_characters:
        print("Characters found.")
        return
    if search_only:
        save_index(book)
        print("Ready to search.")
        return

    chosen_parts = [part for chapter in book["chapters"] for part in chapter["parts"]][:part_limit]
    paragraphs = book["paragraphs"][:chosen_parts[-1][1] + 1]
    shorten_and_modernise(paragraphs, characters)
    save(book, folder)
    if part_limit:
        print_samples(paragraphs)

    people.mark_people(book, characters, part_limit, think)
    save(book, folder)
    if part_limit:
        print_marks(paragraphs)

    add_summaries(book, [c for c in book["chapters"] if c["parts"][0] in chosen_parts])
    save(book, folder)
    prepare_notes(book, characters, chosen_parts, think)
    print("Ready to read.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare a Project Gutenberg book.")
    parser.add_argument("book", type=int, help="the number in the book's Gutenberg address, such as 11")
    parser.add_argument("--claude", action="store_true", help="use Claude Code instead of Ollama")
    parser.add_argument("--parts", type=int, help="prepare only the first parts, as a trial")
    parser.add_argument("--fast", action="store_true", help="skip the model's thinking time (more mistakes)")
    parser.add_argument("--characters", action="store_true", help="stop after finding the characters")
    parser.add_argument("--search-only", action="store_true", help="only characters and search index, in data/eval")
    args = parser.parse_args()
    if args.search_only:
        search.DATA = search.DATA / "eval"
    llm.use_claude = args.claude
    tracing.start()
    start = time.perf_counter()
    try:
        with tracing.span(f"prepare book {args.book}"):
            prepare(str(args.book), args.parts, not args.fast, args.characters, args.search_only)
    except urllib.error.URLError as problem:
        sys.exit(f"Problem: The book could not be downloaded. {problem}")
    except (llm.NotAvailable, ValueError) as problem:
        sys.exit(f"Problem: {problem}")
    finally:
        used = llm.usage
        print(f"{used['calls']} model calls and {used['stored']} stored answers, {used['input_tokens']:,} tokens read, "
              f"{used['output_tokens']:,} written, {(time.perf_counter() - start) / 60:.0f} minutes")
        if llm.plan_usage:
            print("Used of your Claude plan:", ", ".join(f"{k} {v:.0%}" for k, v in llm.plan_usage.items()))


if __name__ == "__main__":
    main()
