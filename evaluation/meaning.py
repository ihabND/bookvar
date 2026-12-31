"""Does the short version still mean the same? A person says so for 51 examples.

The model's own meaning check is tested with sentences that are broken on purpose.
"""
import json
import random
import re
from pathlib import Path

from evaluation import labels
from evaluation.report import measurement
from simplifier import llm, search
from simplifier.simplify import (
    MAX_WORDS,
    SENTENCES,
    SPEECH_PROMPT,
    SPLIT_PROMPT,
    keeps_content,
    pieces,
    same_meaning,
    speech_continues,
    split_text,
    torn_apart,
)

PAIRS = Path("eval/meaning_pairs.json")
REPAIRS = Path("eval/repaired_pairs.json")
REPAIRED = 15
HOW_MANY = {"2554": 13, "4217": 13, "43": 13, "11": 12}
QUESTION = "Does the short version mean the same?"
BROKEN_OF_EACH_KIND = UNCHANGED = 30


def letters(text: str) -> str:
    return re.sub(r"\W+", "", text.lower())


def long_pieces(book: dict):
    """(id, original, whether it is speech) of everything that was too long."""
    for number, paragraph in enumerate(book["paragraphs"]):
        inside = paragraph["original"][0].startswith("—")
        for index, sentence in enumerate(paragraph["original"]):
            for place, piece in enumerate(pieces(sentence, inside)):
                core = piece.strip(" “”").lstrip("—")
                if len(piece.split()) > MAX_WORDS:
                    yield f"{book['id']}-{number}-{index}-{place}", core, piece.startswith("“") or (inside and not place)
            inside = speech_continues(sentence, inside)


def choose_pairs() -> list[dict]:
    """The same random examples every time. Only sentences that a model has rewritten."""
    if PAIRS.exists():
        return json.loads(PAIRS.read_text(encoding="utf-8"))
    chosen = []
    llm.offline = True
    try:
        for book_id, amount in HOW_MANY.items():
            book = search.load_book(book_id)[0]
            found, candidates = [], list(long_pieces(book))
            random.Random(7).shuffle(candidates)
            for id_, original, is_speech in candidates:
                try:
                    new = split_text(original, is_speech)
                except llm.NotAvailable:
                    continue
                if letters(original) != letters(" ".join(new)):
                    found.append({"id": id_, "book": book["title"], "original": original, "new": list(new)})
                if len(found) == amount:
                    break
            chosen += found
    finally:
        llm.offline = False
    return shuffle_and_save(chosen, PAIRS)


def shuffle_and_save(chosen: list[dict], path: Path) -> list[dict]:
    random.Random(7).shuffle(chosen)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(chosen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return chosen


def choose_repairs() -> list[dict]:
    """Sentences that the rule against torn connections has changed, each in its old and its new version."""
    if REPAIRS.exists():
        return json.loads(REPAIRS.read_text(encoding="utf-8"))
    found, kept = [], 0
    checked = {pair["id"] for pair in choose_pairs()}  # the rule was made from these
    llm.offline = True
    try:
        for book_id in HOW_MANY:
            book = search.load_book(book_id)[0]
            for id_, original, is_speech in long_pieces(book):
                first = llm.cached(SPLIT_PROMPT + (SPEECH_PROMPT if is_speech else ""), original, SENTENCES)
                old = [s.strip(" “”") for s in first["sentences"] if s.strip(" “”")] if first else []
                if not old or not torn_apart(original, old) or not keeps_content(original, old) or not same_meaning(original, old)[0]:
                    continue  # readers never saw it
                new = split_text(original, is_speech)
                if letters(original) == letters(" ".join(new)):
                    kept += 1
                    continue
                if id_ in checked:
                    continue
                pair = {"book": book["title"], "original": original}
                found.append([{"id": f"{id_}-old", **pair, "new": old}, {"id": f"{id_}-new", **pair, "new": list(new)}])
    finally:
        llm.offline = False
    print(f"The rule changed {len(found) + kept} sentences, and {kept} of them kept their wording")
    return shuffle_and_save(sum(random.Random(7).sample(found, min(len(found), REPAIRED)), []), REPAIRS)


def check(name: str) -> None:
    items = [{"id": p["id"], "text": f"ORIGINAL ({p['book']})\n{p['original']}\n\nSHORT VERSION\n"
              + "\n".join(f"- {s}" for s in p["new"])} for p in choose(name)]
    labels.ask(name, items, QUESTION)


def choose(name: str) -> list[dict]:
    return choose_pairs() if name == "meaning" else choose_repairs()


def by_hand(name: str) -> tuple[list[dict], list[dict]]:
    pairs, said = choose(name), labels.load(name)
    sure = [p for p in pairs if said.get(p["id"]) is not None]
    details = [{"kind": "meaning changed" if said[p["id"]] is False else "unsure", **p}
               for p in pairs if p["id"] in said and not said[p["id"]]]
    print(f"{len(said)} of {len(pairs)} examples are checked, {len(said) - len(sure)} of them unsure")
    groups = {"Short versions that keep the meaning": ""}
    if name == "repaired":
        groups = {"Torn sentences that keep the meaning, before the rule": "-old", "The same sentences, after the rule": "-new"}
    answers = {label: [said[p["id"]] for p in sure if p["id"].endswith(ending)] for label, ending in groups.items()}
    return [measurement(label, sum(right), len(right)) for label, right in answers.items()], details


# ---------- The model's own check ----------

def break_sentences(sentences: list[str], characters: list[dict]) -> list[tuple[str, list[str]]]:
    """(what is wrong, broken version): a lost "not", or two people who changed places."""
    text, broken = "\n".join(sentences), []
    without = re.sub(r"\b(?:not|never) (?!only\b)", "", text, count=1)
    if without != text:
        broken.append(("lost not", without.split("\n")))
    owners = {}
    for c in characters:
        for form in c["forms"]:
            owners.setdefault(form, set()).add(c["id"])
    owner = {form: min(ids) for form, ids in owners.items() if len(ids) == 1 and form[0].isupper()}
    if not owner:
        return broken
    name = rf"\b(?:{'|'.join(map(re.escape, sorted(owner, key=len, reverse=True)))})\b"
    used = {}  # {person: the name in this text}
    for match in re.finditer(name, text):
        used.setdefault(owner[match[0]], match[0])
    # "Luzhin and Sonia" means the same as "Sonia and Luzhin"
    is_pair = re.search(rf"{name}(?:,| and| or| nor)+ {name}", text)
    is_part_of_a_name = re.search(rf"{name} [A-Z]|[A-Z][a-z]+ {name}", text)
    if len(used) == 2 and not is_pair and not is_part_of_a_name:
        first, second = used
        other = {first: used[second], second: used[first]}
        broken.append(("swapped people", re.sub(name, lambda m: other[owner[m[0]]], text).split("\n")))
    return broken


def test_the_check(model: str) -> tuple[list[dict], list[dict]]:
    """Asks this model about broken versions, and about versions with exactly the same words."""
    kinds = {"lost not": [], "swapped people": [], "same words": []}
    for book_id in HOW_MANY:
        book, characters = search.load_book(book_id)
        for _, original, _ in long_pieces(book):
            for kind, version in break_sentences([original], characters):
                kinds[kind].append((original, version))
            if ";" in original:
                kinds["same words"].append((original, [part.strip() + "." for part in original.rstrip(".").split(";")]))
    questions = [(kind, *pair) for kind, pairs in kinds.items()
                 for pair in random.Random(7).sample(pairs, min(len(pairs), BROKEN_OF_EACH_KIND))]
    with llm.only(model), llm.nothing_failed():
        answers = llm.run_all("Meaning check", lambda q: same_meaning(q[1], q[2])[0], questions)
    results, details = [], []
    for kind, label in (("lost not", "Meaning check finds a lost “not”"),
                        ("swapped people", "Meaning check finds swapped names"),
                        ("same words", "Meaning check accepts the same words")):
        fine = [answer == (kind == "same words") for (k, *_), answer in zip(questions, answers, strict=True) if k == kind]
        results.append(measurement(label, sum(fine), len(fine)))
    for (kind, original, version), answer in zip(questions, answers, strict=True):
        if answer != (kind == "same words"):
            details.append({"kind": kind, "original": original, "new": version})
    return results, details
