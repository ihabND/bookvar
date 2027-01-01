"""Compares who speaks and who "he" and "she" are with labels made by people.

Speakers: the Project Dialogism Novel Corpus (PDNC). Pronouns: LitBank, the first 2,000 words of a book.
"""
import ast
import csv
import re
from bisect import bisect_right
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import accumulate
from pathlib import Path

from evaluation.report import measurement
from simplifier.people import first_places, names_over_time

LABELS = Path("data/labels")
PDNC = {"11": "AlicesAdventuresInWonderland", "1342": "PrideAndPrejudice"}
LITBANK = {"11": "11_alices_adventures_in_wonderland", "4217": "4217_a_portrait_of_the_artist_as_a_young_man",
           "1342": "1342_pride_and_prejudice"}
# names in the labels that differ from ours, checked by hand; None is a person who is not in our list
SAME_PERSON = {
    "11": {"Hare": "March Hare", "The Frog-Footman": "Footman", "The Fish-Footman": None},
    "4217": {"Stephen Dedalus": "Stephen"},
}
PRONOUN = r"\b(?:he|him|his|she|hers|her)\b"


def find_person(label: str, characters: list[dict], book_id: str) -> str | None:
    """The id of our character with this name."""
    table = SAME_PERSON.get(book_id, {})
    if label in table:
        label = table[label]
        if label is None:
            return None

    def plain(name: str) -> str:
        return re.sub(r"[^a-z]+", " ", re.sub(r"^the ", "", name.lower())).strip()

    names = [{plain(n) for n in (c["name"], c["full_name"], *c["forms"])} for c in characters]
    found = [c["id"] for c, own in zip(characters, names, strict=True) if plain(label) in own]
    return found[0] if len(found) == 1 else None


# ---------- Speakers ----------

def squeeze(text: str) -> str:
    """Only letters, digits and the start of quotes, so that line breaks and punctuation don't matter."""
    return re.sub(r"[^a-z0-9<]+", "", text.lower().replace("“", "<"))


def labelled_speech(book_id: str, paragraphs: list[dict]) -> tuple[dict, int]:
    """{paragraph: [(speaker, kind)]} and how many labelled quotes were not found."""
    texts = [squeeze(" ".join(p["original"])) for p in paragraphs]
    text, starts = "".join(texts), [0, *accumulate(map(len, texts))]
    found, lost, position = defaultdict(list), 0, 0
    csv.field_size_limit(10**8)
    with open(LABELS / f"pdnc_{book_id}.csv", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            for quote in ast.literal_eval(row["subQuotationList"]):
                words = squeeze(quote).replace("<", "")
                start = text.find("<" + words[:40], position)
                if not words or not 0 <= start < position + 4000:
                    lost += 1
                    continue
                position = start + 1
                for number in range(bisect_right(starts, start) - 1, bisect_right(starts, start + len(words) - 1)):
                    found[number].append((row["speaker"], row["quoteType"]))
    return found, lost


def speakers(book: dict, characters: list[dict], last: int | None = None) -> tuple[list[dict], list[dict]]:
    paragraphs = book["paragraphs"][:None if last is None else last + 1]
    speech, lost = labelled_speech(book["id"], book["paragraphs"])
    names = {c["id"]: c["name"] for c in characters}
    right = wrong = added = silent = 0
    details = []
    for number, paragraph in enumerate(paragraphs):
        labels, ours = speech.get(number, []), paragraph["speaker"]
        silent += {kind for _, kind in labels} == {"Implicit"}  # the book doesn't say who speaks
        added += bool(ours and labels and {kind for _, kind in labels} == {"Implicit"})
        if not ours:
            continue
        is_right = ours in {find_person(speaker, characters, book["id"]) for speaker, _ in labels}
        right += bool(labels) and is_right
        wrong += bool(labels) and not is_right
        if not is_right:
            details.append({"kind": "speaker" if labels else "not labelled as speech", "paragraph": number,
                            "ours": names[ours], "label": sorted({speaker for speaker, _ in labels}),
                            "text": " ".join(paragraph["original"])[:300]})
    all_added = sum(bool(p["speaker"]) for p in paragraphs)
    print(f"{book['title']}: {lost} labelled quotes were not found in our text")
    return [measurement(f"Added speakers that are right, {book['title']}", right, right + wrong),
            # the rest are mostly poems and songs that a character recites, which PDNC leaves out
            measurement(f"Added speakers where PDNC has speech, {book['title']}", right + wrong, all_added),
            measurement(f"Speech without a named speaker that gets one, {book['title']}", added, silent)], details


# ---------- He and she ----------

def named(paragraph: dict) -> list[list]:
    """The marks that give a name. Hints such as "the maid" can't be compared with the labels."""
    return [mark for mark in paragraph["marks"]["original"] if mark[4] != "unnamed"]


def labelled_pronouns(book_id: str) -> list[tuple[str, str | None]]:
    """(word, person) for every he and she of the sample, in order."""
    where, person = {}, {}
    for line in (LABELS / f"litbank_{book_id}.ann").read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if fields[0] == "MENTION" and fields[2:4] == fields[4:6]:  # one word
            where[int(fields[2]), int(fields[3])] = fields[1]
        elif fields[0] == "COREF":  # "Mrs__Dedalus-4" is "Mrs Dedalus"
            person[fields[1]] = re.sub(r"_+", " ", fields[2].rsplit("-", 1)[0])
    lines = (LABELS / f"litbank_{book_id}.txt").read_text(encoding="utf-8").splitlines()
    return [(word.lower(), person.get(where.get((row, column))))
            for row, line in enumerate(lines) for column, word in enumerate(line.split(" "))
            if re.fullmatch(PRONOUN, word, re.I)]


def our_pronouns(book: dict, limit: int) -> list[tuple[str, str | None, int, str]]:
    result = []
    for number, paragraph in enumerate(book["paragraphs"]):
        for index, sentence in enumerate(paragraph["original"]):
            marks = {(m[1], m[2]): m[3] for m in named(paragraph) if m[0] == index}
            for match in re.finditer(PRONOUN, sentence, re.I):
                shown = sentence[max(0, match.start() - 80):match.start()] + f"[{match[0]}]" + sentence[match.end():][:60]
                result.append((match[0].lower(), marks.get(match.span()), number, shown))
        if len(result) > limit:
            break
    return result


def pronouns(book: dict, characters: list[dict]) -> tuple[list[dict], list[dict]]:
    labels = labelled_pronouns(book["id"])
    ours = our_pronouns(book, len(labels) + 60)
    names = {c["id"]: c["name"] for c in characters}
    right = wrong = known = shown = 0
    details = []
    blocks = SequenceMatcher(None, [w for w, _ in labels], [w[0] for w in ours], autojunk=False).get_matching_blocks()
    for block in blocks:
        for offset in range(block.size):
            person = labels[block.a + offset][1]
            _, guess, number, text = ours[block.b + offset]
            if person is None:  # LitBank gives no person here
                continue
            target = find_person(person, characters, book["id"])
            known += target is not None
            shown += target is not None and guess is not None
            if guess is None:
                continue
            right += guess == target
            wrong += guess != target
            if guess != target:
                details.append({"kind": "pronoun", "paragraph": number, "ours": names[guess], "label": person,
                                "text": text})
    lined_up = sum(block.size for block in blocks)
    print(f"{book['title']}: {lined_up} of {len(labels)} labelled pronouns were found in our text")
    return [measurement(f"He and she with the right name, {book['title']}", right, right + wrong),
            measurement(f"He and she that get a name, {book['title']}", shown, known)], details


# ---------- Names that come too early ----------

def early_names(book: dict, characters: list[dict]) -> tuple[list[dict], list[dict]]:
    """Checks every hint of a book: has the text used each word of the shown name by then?"""
    first = first_places(book["paragraphs"])
    names = {c["id"]: names_over_time(first, c) for c in characters}
    seen, fine, total, details = set(), 0, 0, []
    for number, paragraph in enumerate(book["paragraphs"]):
        seen |= set(re.findall(r"\w+", " ".join(paragraph["original"])))
        for person in {m[3] for m in named(paragraph)} | {paragraph["speaker"]} - {None}:
            shown = next((name for start, name in reversed(names[person]) if start <= number), "")
            early = [w for w in re.findall(r"\w+", shown) if w[0].isupper() and w not in seen]
            total += 1
            fine += not early
            if early:
                details.append({"kind": "early name", "paragraph": number, "ours": shown, "label": early, "text": ""})
    return [measurement(f"Hints that show only what the book has said, {book['title']}", fine, total)], details
