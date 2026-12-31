"""Finds the characters of a book and where they are mentioned."""
import re
from collections import Counter, defaultdict

from simplifier import llm

TITLE = (r"(?:Mr|Mrs|Ms|Dr|St|Miss|Sir|Lady|Lord|Captain|Colonel|Major|Madame|Uncle|Aunt|Father|Mother|"
         r"Prince|Princess|Count|Countess)")
CAPITALISED = r"[A-Z][a-zà-ÿ]+(?:-[A-Z][a-z]+)?"
NAME = re.compile(rf"\b(?:{TITLE}\.? )?{CAPITALISED}(?: {CAPITALISED})*")
SENTENCE_START = re.compile(r"(?:^|[“‘\"—(\n]|[.!?:“‘\"—] )$")  # every word has a capital letter here
MIN_USES = 5

GROUP_PROMPT = """You get the capitalised names from one novel, each with how often it occurs and its first uses in the text. Group the names that belong to the same person or animal.
- One person can have a surname, a first name, a nickname, a title with the surname, or a first name with a father's name, as in Russian novels.
- Use the passages as proof, not your memory. Put two names together only if the passages show that they are the same person, or if one name clearly contains the other. If you are not sure, keep them apart.
- Leave out places, nationalities, months, titles without a name, and everything else that is not a character.
- Do not merge different people who share a surname. A form that is used for two people belongs to both.
- "name" is the form that the book uses most for this person.
- "full_name" is the full name the person has when first introduced, in exactly the spelling of the book.
- "gender" is "m", "f" or "" if unknown."""
PERSON = llm.make_object(name={"type": "string"}, full_name={"type": "string"},
                         gender={"type": "string", "enum": ["m", "f", ""]},
                         forms=llm.make_list({"type": "string"}))


def find_forms(text: str) -> list[tuple[str, int]]:
    """Every name-like form in the text, with how often it is used."""
    counts = Counter(m[0] for m in NAME.finditer(text) if not SENTENCE_START.search(text[max(0, m.start() - 2):m.start()]))
    lowercase = Counter(re.findall(r"\b[a-z]+\b", text))
    return [(form, n) for form, n in counts.most_common()
            if n >= MIN_USES and (" " in form or lowercase[form.lower()] < n)]


def first_uses(form: str, text: str) -> str:
    """The first two passages with this name. They usually say who it is."""
    passages, end = [], 0
    for match in re.finditer(rf"(?<!\w){re.escape(form)}(?!\w)", text):
        if match.start() >= end:
            end = match.end() + 120
            passages.append(text[max(0, match.start() - 160):end].replace("\n", " / "))
        if len(passages) == 2:
            break
    return " [...] ".join(passages)


def ask_for_people(forms: list[tuple[str, int]], text: str) -> list[dict]:
    room = 45000 // max(1, len(forms))  # so that all names together fit into the model's memory
    listing = "\n\n".join(f"## {form} ({count} uses)\n{first_uses(form, text)[:room]}" for form, count in forms)
    schema = llm.make_object(people=llm.make_list(PERSON))
    answer = llm.ask(GROUP_PROMPT, listing, schema, think=False)  # thinking gave the same groups
    return answer["people"] if answer else []


def group_forms(forms: list[tuple[str, int]], text: str) -> list[dict]:
    people = []

    def ask_about(forms: list[tuple[str, int]]) -> None:
        known = dict(forms)
        for person in ask_for_people(forms, text):
            person["forms"] = [form for form in dict.fromkeys(person["forms"]) if form in known]
            if person["forms"]:
                people.append({"id": f"c{len(people) + 1}", **person})

    ask_about(forms)
    used = {form for person in people for form in person["forms"]}
    left_out = [(form, count) for form, count in forms if count >= 20 and form not in used]
    if people and left_out:
        ask_about(left_out)
    return people


def print_doubts(people: list[dict], forms: list[tuple[str, int]], text: str) -> None:
    words = {word.removesuffix("’s") for word in re.findall(r"[\w’-]+", text)}
    for person in people:
        if invented := [w for w in re.findall(r"[\w’-]+", person["full_name"]) if w not in words]:
            print(f"Check {person['full_name']}: the book never says {', '.join(invented)}.")
    used = {form for person in people for form in person["forms"]}
    if nobody := [f"{form} {count}" for form, count in forms if count >= 20 and form not in used]:
        print("Names that belong to nobody:", ", ".join(nobody))


def name_marks(sentences: list[str], characters: list[dict]) -> tuple[list, list]:
    """Certain marks, and [sentence, start, end, [ids]] for forms that fit several characters."""
    owners = defaultdict(list)
    for person in characters:
        for form in person["forms"]:
            owners[form].append(person["id"])
    if not owners:
        return [], []
    longest_first = sorted(owners, key=len, reverse=True)
    pattern = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, longest_first))})(?!\w)")

    sure, unsure = [], []
    for number, sentence in enumerate(sentences):
        for match in pattern.finditer(sentence):
            ids = owners[match[0]]
            if len(ids) == 1:
                sure.append([number, *match.span(), ids[0], "name"])
            else:
                unsure.append([number, *match.span(), ids])
    return sure, unsure
