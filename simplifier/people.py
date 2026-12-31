"""Finds the characters of a book and where they are mentioned."""
import re
from collections import Counter, defaultdict

from simplifier import llm
from simplifier.search import mentions as is_mentioned
from simplifier.simplify import shorten, speech_continues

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

PRONOUNS = {"he": "m", "him": "m", "his": "m", "she": "f", "her": "f", "hers": "f"}
MENTION = re.compile(rf"\b(?:{'|'.join(PRONOUNS)})\b|"
                     r"\b(?:the|this|that) (?:(?!an? )[a-z-]+ ){0,2}(?:man|woman|girl|boy|lady|gentleman|fellow|doctor|priest|"
                     r"clergyman|servant|landlady|landlord|officer|student|stranger|child|widow|banker)\b", re.I)
SPEECH_VERB = re.compile(r"\b(?:said|asked|cried|replied|answered|returned|exclaimed|whispered|muttered|murmured|added|"
                         r"observed|remarked|continued|began|repeated|inquired|shouted|called|declared|interrupted|"
                         r"went on|wept|sobbed|sighed|groaned|screamed|yelled|roared|laughed|begged|urged|stopped|thought|"
                         r"reflected|resumed|explained|protested|agreed|announced|gasped|pleaded|growled|put in)\b")
QUESTIONS_AT_ONCE = 20
WHO_PROMPT = """You resolve who is meant in a novel. In the passage, [n:word] marks a pronoun, a name or a description of a person: choose the character it refers to. For [n:his] and [n:her] choose the owner: in "his mother" it is the son, not the mother. [n:SPEECH] stands before a paragraph of speech: choose the character who speaks it. Use unknown if the text does not make it clear.
Characters in this chapter: """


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


def needs_speaker(paragraph: str) -> bool:
    outside = re.sub(r"“[^”]*(?:”|$)", " ", paragraph)
    return "“" in paragraph and not SPEECH_VERB.search(outside)


def find_mentions(sentence: str, characters: list[dict]) -> tuple[list, list]:
    """Names that are certain, and [start, end, kind, possible characters] for everything else."""
    sure, unsure = name_marks([sentence], characters)
    open_mentions = [[start, end, "name", [c for c in characters if c["id"] in ids]] for _, start, end, ids in unsure]
    taken = [(m[1], m[2]) for m in sure + unsure]
    for match in MENTION.finditer(sentence):
        if any(match.start() < end and start < match.end() for start, end in taken):
            continue
        gender = PRONOUNS.get(match[0].lower())
        possible = [c for c in characters if not gender or c["gender"] in (gender, "")]
        if possible:
            open_mentions.append([*match.span(), "pronoun" if gender else "description", possible])
    return sure, sorted(open_mentions, key=lambda m: m[0])


def mark_people(book: dict, characters: list[dict], part_limit: int | None, think: bool = True) -> None:
    """Fills "marks" and "speaker" of every paragraph."""
    paragraphs, passages, chosen = book["paragraphs"], [], []
    parts_left = part_limit or len(paragraphs)
    for chapter in book["chapters"]:
        parts = chapter["parts"][:parts_left]
        parts_left -= len(parts)
        if parts:
            numbers = range(parts[0][0], parts[-1][1] + 1)
            passages += make_passages(paragraphs, numbers, characters)
            chosen += numbers

    # nobody is named before the book has named them, because that could be a spoiler
    first_named = {c["id"]: next((n for n, p in enumerate(paragraphs)
                                  if is_mentioned(" ".join(p["original"]), c["forms"])), len(paragraphs))
                   for c in characters}
    llm.run_all("Who is meant", lambda passage: resolve(passage, paragraphs, first_named, think), passages)
    for number in chosen:
        mark_short_text(paragraphs[number], characters)


def make_passages(paragraphs: list[dict], numbers: range, everyone: list[dict]) -> list[dict]:
    """Marks the certain names of a chapter, and cuts it into passages with about 20 questions each."""
    sure, unsure = name_marks([s for n in numbers for s in paragraphs[n]["original"]], everyone)
    present = {m[3] for m in sure} | {id_ for m in unsure for id_ in m[3]}
    characters = [c for c in everyone if c["id"] in present]
    cast = "; ".join(" = ".join(dict.fromkeys([c["name"], *c["forms"]])) for c in characters)

    passages, lines, questions, before = [], [], [], ""
    for number in numbers:
        paragraph = paragraphs[number]
        paragraph["marks"], paragraph["speaker"] = {"original": [], "short": []}, None
        if not questions:
            lines = []
        for index, sentence in enumerate(paragraph["original"]):
            if not lines:  # a new passage starts here
                earlier = [paragraphs[n]["original"] for n in range(max(numbers[0], number - 3), number)]
                before = "\n".join(" ".join(s) for s in [*earlier, paragraph["original"][:index]])
            if not lines or index == 0:
                lines.append("")
            if index == 0 and characters and needs_speaker(" ".join(paragraph["original"])):
                questions.append((number, None, characters))
                lines[-1] = f"[{len(questions)}:SPEECH] "

            names, mentions = find_mentions(sentence, characters)
            paragraph["marks"]["original"] += [[index, *mark[1:]] for mark in names]
            position = 0
            for start, end, kind, possible in mentions:
                questions.append((number, (index, start, end, kind), possible))
                lines[-1] += f"{sentence[position:start]}[{len(questions)}:{sentence[start:end]}]"
                position = end
            lines[-1] += sentence[position:] + " "

            if len(questions) >= QUESTIONS_AT_ONCE:
                passages.append({"cast": cast, "before": before, "text": "\n".join(lines), "questions": questions})
                lines, questions = [], []
    if questions:
        passages.append({"cast": cast, "before": before, "text": "\n".join(lines), "questions": questions})
    return passages


def resolve(passage: dict, paragraphs: list[dict], first_named: dict, think: bool) -> None:
    ids = [{c["name"]: c["id"] for c in possible} for _, _, possible in passage["questions"]]
    user = f"The text before:\n{passage['before']}\n\nThe passage:\n{passage['text'].strip()}"
    schema = llm.choices([[*names, "unknown"] for names in ids])
    answer = llm.ask(WHO_PROMPT + passage["cast"], user, schema, think=think) or {}
    for n, (number, place, _) in enumerate(passage["questions"], 1):
        character = ids[n - 1].get(answer.get(str(n)))
        if character and first_named[character] > number:
            continue
        if character and place:
            index, start, end, kind = place
            paragraphs[number]["marks"]["original"].append([index, start, end, character, kind])
        elif character:
            paragraphs[number]["speaker"] = character
    for number in {q[0] for q in passage["questions"]}:
        paragraphs[number]["marks"]["original"].sort()


def mark_short_text(paragraph: dict, characters: list[dict]) -> None:
    """The short sentences inherit the answers, if they are the same everywhere in the original sentence.
    An extra "he" that the split added stays unmarked, because it could be someone else."""
    marks, first, inside_speech = [], 0, False
    known = {(index, start): character for index, start, _, character, _ in paragraph["marks"]["original"]}

    def meaning(sentence: str, start: int, end: int) -> str:
        text = sentence[start:end].lower()
        return PRONOUNS.get(text, text)

    for index, sentence in enumerate(paragraph["original"]):
        answers, extra = defaultdict(set), Counter()
        for start, end, _, _ in find_mentions(sentence, characters)[1]:
            answers[meaning(sentence, start, end)].add(known.get((index, start)))
            extra[meaning(sentence, start, end)] -= 1
        short = shorten(sentence, inside_speech)
        for new in short:
            extra.update(meaning(new, start, end) for start, end, _, _ in find_mentions(new, characters)[1])
        for new_index, new in enumerate(short, first):
            sure, mentions = find_mentions(new, characters)
            marks += [[new_index, *mark[1:]] for mark in sure]
            for start, end, kind, _ in mentions:
                found = answers[meaning(new, start, end)]
                if len(found) == 1 and None not in found and extra[meaning(new, start, end)] <= 0:
                    marks.append([new_index, start, end, *found, kind])
        if short == [sentence]:  # nothing changed, so every mark still fits
            marks = [m for m in marks if m[0] != first]
            marks += [[first, *m[1:]] for m in paragraph["marks"]["original"] if m[0] == index]
        first += len(short)
        inside_speech = speech_continues(sentence, inside_speech)
    paragraph["marks"]["short"] = sorted(marks)
