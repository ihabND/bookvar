"""Finds the characters of a book and where they are mentioned."""
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from functools import cache
from itertools import accumulate

from simplifier import llm
from simplifier.search import mentions as is_mentioned

TITLE = (r"(?:Mr|Mrs|Ms|Dr|St|Miss|Sir|Lady|Lord|Captain|Colonel|Major|Madame|Uncle|Aunt|Father|Mother|"
         r"Prince|Princess|Count|Countess)")
CAPITALISED = r"[A-Z][a-zà-ÿ]+(?:-[A-Z][a-z]+)?"
NAME = re.compile(rf"\b(?:{TITLE}\.? )?{CAPITALISED}(?: {CAPITALISED})*")
SENTENCE_START = re.compile(r"(?:^|[“‘\"—(\n]|[.!?:“‘\"—] )$")  # every word has a capital letter here
MIN_USES = 5
SHORT_TEXT, MIN_USES_SHORT = 20000, 2  # a story with fewer words names its people less often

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
LABEL = re.compile(r"\b(?:labell?ed|marked|signed|called|named|entitled|inscribed|words?)[,:]? $")
REST = re.compile(rf"\b(?:{'|'.join(PRONOUNS)}|himself|herself)\b", re.I)
ARTICLE = re.compile(r"(?:the|an?|my|his|her|their|our|your|this|that|one|some|another)\b", re.I)
# Words that old books use for people, and that should not become the name of somebody in a hint
UNKIND = re.compile(r"\b(?:nigger|negro|negress|jew|jewess|kike|sheeny|chink|dago|wop|gypsy|gipsy|savage|cripple|idiot|half-wit|"
                    r"hunchback|whore|harlot|slut|bitch|bastard|wench|hag|louse|vermin)(?:e?s)?\b", re.I)
QUESTIONS_AT_ONCE = 20
PARAGRAPHS_AT_ONCE = 20
WHO_PROMPT = """You resolve who is meant in a novel. In the passage, [n:word] marks a pronoun, a name or a description of a person: choose the character it refers to. For [n:his] and [n:her] choose the owner: in "his mother" it is the son, not the mother. [n:SPEECH] stands before a paragraph of speech: choose the character who speaks it. Use unknown if the text does not make it clear.
Characters in this chapter: """
REST_PROMPT = """You resolve who is meant in a novel. In the passage, [n:word] marks a pronoun. Give two things for each of them.
- "who": the character from the list whom the pronoun refers to. For [n:himself] and [n:herself] it is the person who does it. Use unknown if this person is not in the list or if the text does not make it clear.
- "words": only if "who" is unknown, and the text before the pronoun says who it is. Copy from that text, exactly and without changes, the few words that it uses for this person, together with the "the", "a" or "my" in front of them, such as "the old porter" or "my father". They must name the person, and not something that belongs to the person: "the child", not "the child’s body". Never use your own words, a pronoun or anything that comes later. Leave it empty if the text does not make it clear.
Characters in this chapter: """


def find_forms(text: str) -> list[tuple[str, int]]:
    """Every name-like form in the text, with how often it is used."""
    counts = Counter(m[0] for m in NAME.finditer(text) if not SENTENCE_START.search(text[max(0, m.start() - 2):m.start()]))
    lowercase = Counter(re.findall(r"\b[a-z]+\b", text))
    least = MIN_USES if len(text.split()) >= SHORT_TEXT else MIN_USES_SHORT
    return [(form, n) for form, n in counts.most_common()
            if n >= least and (" " in form or lowercase[form.lower()] < n)]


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
    answer = llm.ask(GROUP_PROMPT, listing, schema, purpose="characters")  # thinking gave the same groups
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


def first_places(paragraphs: list[dict]):
    """A function that tells in which paragraph a word or name comes first, or None. It remembers its answers."""
    texts = [" ".join(p["original"]) for p in paragraphs]
    text, starts = "\n".join(texts), [0, *accumulate(len(t) + 1 for t in texts)]

    @cache
    def first(words: str) -> int | None:
        found = re.search(rf"(?<!\w){re.escape(words)}(?!\w)", text)
        return bisect_right(starts, found.start()) - 1 if found else None

    return first


def names_over_time(first, person: dict) -> list[list]:
    """[first paragraph, name to show] in order, so that no hint says more than the book has said so far.
    A longer name counts as revealed when the book has used each of its words."""
    revealed = [(first(form), 0, form) for form in person["forms"]]
    for rank, name in enumerate([person["name"], person["full_name"]], 1):
        words = [first(word) for word in re.findall(r"[\w’-]+", name) if word[0].isupper()]
        revealed.append((max(words) if words and None not in words else None, rank, name))
    revealed = [r for r in revealed if r[0] is not None]

    result = []
    for number in sorted({r[0] for r in revealed}):
        best = max((r for r in revealed if r[0] <= number), key=lambda r: (r[1], len(r[2])))[2]
        if not result or result[-1][1] != best:
            result.append([number, best])
    return result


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


def is_speech(before: str, quote: str) -> bool:
    """Not the text on a sign, such as a jar labelled “ORANGE MARMALADE”, and not a “quoted” word."""
    if not before or not quote.endswith("”"):  # it begins the paragraph, or goes on in the next one
        return True
    if len(quote.split()) <= 4 and LABEL.search(before):
        return False
    return bool(re.search(r"[.!?,;:…—–-]’?\s*”$", quote))


def needs_speaker(paragraph: str) -> bool:
    if paragraph.startswith("—"):  # some books write speech with a dash
        return not SPEECH_VERB.search(paragraph)
    quotes = list(re.finditer(r"“[^”]*(?:”|$)", paragraph))
    outside = re.sub(r"“[^”]*(?:”|$)", " ", paragraph)
    return any(is_speech(paragraph[:q.start()], q[0]) for q in quotes) and not SPEECH_VERB.search(outside)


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
    """Fills "marks" and "speaker" of every paragraph. The model reads the original text, and then the shortened
    paragraphs, because these have more pronouns. Then it is asked about the words that still have no mark."""
    paragraphs, passages, chosen = book["paragraphs"], [], []
    parts_left = part_limit or len(paragraphs)
    for chapter in book["chapters"]:
        parts = chapter["parts"][:parts_left]
        parts_left -= len(parts)
        if parts:
            chosen.append(range(parts[0][0], parts[-1][1] + 1))
    for numbers in chosen:
        for number in numbers:
            paragraphs[number] |= {"marks": {"original": [], "short": []}, "speaker": None}
        passages += make_passages(paragraphs, numbers, characters, "original")
        passages += make_passages(paragraphs, numbers, characters, "short")

    # nobody is named before the book has named them, because that could be a spoiler
    first_named = {c["id"]: next((n for n, p in enumerate(paragraphs)
                                  if is_mentioned(" ".join(p["original"]), c["forms"])), len(paragraphs))
                   for c in characters}
    llm.run_all("Who is meant", lambda passage: resolve(passage, paragraphs, first_named, think), passages)
    rest = [passage for numbers in chosen for version in ("original", "short")
            for passage in make_rest(paragraphs, numbers, characters, version)]
    llm.run_all("People without a name", lambda passage: resolve_rest(passage, paragraphs, first_named, think), rest)
    for paragraph in (paragraphs[number] for numbers in chosen for number in numbers):
        if paragraph["short"] == paragraph["original"]:
            paragraph["marks"]["short"] = paragraph["marks"]["original"]
        drop_doubtful(paragraph)


def drop_doubtful(paragraph: dict) -> None:
    """If the short text means somebody who is not in the original paragraph, one of the two is wrong. No hint is better."""
    marks = paragraph["marks"]
    there = {mark[3] for mark in marks["original"]} | {paragraph["speaker"]}
    marks["short"] = [mark for mark in marks["short"] if mark[4] in ("name", "unnamed") or mark[3] in there]


def find_cast(paragraphs: list[dict], numbers: range, everyone: list[dict]) -> tuple[list[dict], str]:
    """The characters whose names are in this chapter."""
    sure, unsure = name_marks([s for n in numbers for s in paragraphs[n]["original"]], everyone)
    present = {m[3] for m in sure} | {id_ for m in unsure for id_ in m[3]}
    characters = [c for c in everyone if c["id"] in present]
    return characters, "; ".join(" = ".join(dict.fromkeys([c["name"], *c["forms"]])) for c in characters)


def make_passages(paragraphs: list[dict], numbers: range, everyone: list[dict], version: str) -> list[dict]:
    """Marks the certain names of a chapter, and cuts it into passages with about 20 questions each.
    In the short version there are only questions about the paragraphs that have changed."""
    characters, cast = find_cast(paragraphs, numbers, everyone)
    passages, lines, questions, before = [], [], [], ""

    def new_passage() -> dict:
        return {"cast": cast, "before": before, "text": "\n".join(lines), "questions": questions, "version": version}

    for number in numbers:
        paragraph = paragraphs[number]
        if not questions:
            lines = []
        if version == "short" and paragraph["short"] == paragraph["original"]:
            lines += [" ".join(paragraph["short"])] if questions else []
            continue
        for index, sentence in enumerate(paragraph[version]):
            if not lines:  # a new passage starts here
                earlier = [paragraphs[n][version] for n in range(max(numbers[0], number - 3), number)]
                before = "\n".join(" ".join(s) for s in [*earlier, paragraph[version][:index]])
            if not lines or index == 0:
                lines.append("")
            if version == "original" and index == 0 and characters and needs_speaker(" ".join(paragraph["original"])):
                questions.append((number, None, characters))
                lines[-1] = f"[{len(questions)}:SPEECH] "

            names, mentions = find_mentions(sentence, characters)
            paragraph["marks"][version] += [[index, *mark[1:]] for mark in names]
            position = 0
            for start, end, kind, possible in mentions:
                questions.append((number, (index, start, end, kind), possible))
                lines[-1] += f"{sentence[position:start]}[{len(questions)}:{sentence[start:end]}]"
                position = end
            lines[-1] += sentence[position:] + " "

            if len(questions) >= QUESTIONS_AT_ONCE:
                passages.append(new_passage())
                lines, questions = [], []
    if questions:
        passages.append(new_passage())
    return passages


def resolve(passage: dict, paragraphs: list[dict], first_named: dict, think: bool) -> None:
    ids = [{c["name"]: c["id"] for c in possible} for _, _, possible in passage["questions"]]
    user = f"The text before:\n{passage['before']}\n\nThe passage:\n{passage['text'].strip()}"
    schema = llm.choices([[*names, "unknown"] for names in ids])
    answer = llm.ask(WHO_PROMPT + passage["cast"], user, schema, think=think, purpose="who is meant") or {}
    for n, (number, place, _) in enumerate(passage["questions"], 1):
        character = ids[n - 1].get(answer.get(str(n)))
        if character and first_named[character] > number:
            continue
        if character and place:
            index, start, end, kind = place
            paragraphs[number]["marks"][passage["version"]].append([index, start, end, character, kind])
        elif character:
            paragraphs[number]["speaker"] = character
    for number in {q[0] for q in passage["questions"]}:
        paragraphs[number]["marks"][passage["version"]].sort()


def make_rest(paragraphs: list[dict], numbers: range, everyone: list[dict], version: str) -> list[dict]:
    """Passages about the pronouns without a mark, and about "himself" and "herself", with the paragraphs before them."""
    characters, cast = find_cast(paragraphs, numbers, everyone)
    passages, questions, shown = [], [], []

    def add_passage() -> None:
        lines, last = [], None
        for number in shown:
            if last is not None and number > last + 1:
                lines.append("[...]")
            last, asked = number, [(n, q[1:]) for n, q in enumerate(questions, 1) if q[0] == number]
            sentences = []
            for index, sentence in enumerate(paragraphs[number][version]):
                for n, (_, start, end) in reversed([a for a in asked if a[1][0] == index]):
                    sentence = f"{sentence[:start]}[{n}:{sentence[start:end]}]{sentence[end:]}"
                sentences.append(sentence)
            lines.append(" ".join(sentences))
        passages.append({"cast": cast, "characters": characters, "text": "\n".join(lines), "questions": questions,
                         "shown": shown, "version": version})

    for number in numbers:
        paragraph = paragraphs[number]
        if version == "short" and paragraph["short"] == paragraph["original"]:
            continue
        marks = paragraph["marks"][version]
        new = [(number, index, *match.span()) for index, sentence in enumerate(paragraph[version])
               for match in REST.finditer(sentence)
               if not any(m[0] == index and m[1] < match.end() and match.start() < m[2] for m in marks)]
        if not new:
            continue
        if questions and (len(questions) + len(new) > QUESTIONS_AT_ONCE or len(shown) > PARAGRAPHS_AT_ONCE):
            add_passage()
            questions, shown = [], []
        questions = questions + new
        shown = sorted({*shown, *range(max(numbers[0], number - 2), number + 1)})
    if questions:
        add_passage()
    return passages


def copy_words(words: str, before: str, characters: list[dict]) -> str:
    """The words as they stand in the text before, or "" if they don't. So the model can't invent or reveal anything."""
    words = words.replace("'", "’").strip(" .,;:!?“”‘’\"—")
    if " at " not in words:  # the man at Maw’s
        words = words.removesuffix("’s")
    if not 1 <= len(words.split()) <= 7 or REST.fullmatch(words) or UNKIND.search(words) or is_mentioned(words, [f for c in characters for f in c["forms"]]):
        return ""
    found = re.search(rf"(?<!\w){re.escape(words)}(?!\w)", before, re.I)
    if not found:
        return ""
    return found[0][0].lower() + found[0][1:] if ARTICLE.match(found[0]) else found[0]


def resolve_rest(passage: dict, paragraphs: list[dict], first_named: dict, think: bool) -> None:
    version, characters = passage["version"], passage["characters"]
    ids = {c["name"]: c["id"] for c in characters}
    one = llm.make_object(who={"type": "string", "enum": [*ids, "unknown"]}, words={"type": "string"})
    schema = llm.make_object(**{str(n): one for n in range(1, len(passage["questions"]) + 1)})
    answer = llm.ask(REST_PROMPT + passage["cast"], passage["text"], schema, think=think, purpose="people without a name") or {}
    for n, (number, index, start, end) in enumerate(passage["questions"], 1):
        given, sentences = answer.get(str(n)) or {}, paragraphs[number][version]
        character, mark = ids.get(given.get("who")), None
        if character:  # about "he" and "she" the first pass was not sure, and it has seen more of the text
            if sentences[index][start:end].lower() in ("himself", "herself") and first_named[character] <= number:
                mark = [index, start, end, character, "pronoun"]
        else:
            earlier = [" ".join(paragraphs[n][version]) for n in passage["shown"] if n < number]
            before = " ".join([*earlier, *sentences[:index], sentences[index][:start]])
            if words := copy_words(given.get("words", ""), before, characters):
                mark = [index, start, end, words, "unnamed"]
        if mark:
            paragraphs[number]["marks"][version].append(mark)
    for number in {q[0] for q in passage["questions"]}:
        paragraphs[number]["marks"][version].sort(key=lambda m: m[:3])


def people_in(book: dict, first: int, last: int) -> set[str]:
    """Everybody whom the reader can click on in this part, also behind "he" and "she"."""
    paragraphs = book["paragraphs"][first:last + 1]
    marks = [mark for p in paragraphs for version in p["marks"].values() for mark in version if mark[4] != "unnamed"]
    return ({mark[3] for mark in marks} | {p["speaker"] for p in paragraphs}) - {None}
