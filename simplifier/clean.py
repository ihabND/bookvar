"""Turns a raw Project Gutenberg text into chapters, parts, paragraphs and sentences."""
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

import spacy

MIRROR = "https://gutenberg.pglaf.org/cache/epub/{0}/pg{0}.txt"  # the main site doesn't allow scripts
PART_WORDS = 1500

START = re.compile(r"\*\*\* ?START OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.S | re.I)
END = re.compile(r"\*\*\* ?END OF (?:THE|THIS) PROJECT GUTENBERG", re.I)
ILLUSTRATION = re.compile(r"\[Illustration(?:[^\[\]]|\[[^\[\]]*\])*\]", re.I)
GROUP = re.compile(r"(PART|BOOK|VOLUME|Part|Book|Volume) ([IVXLCDM]+|\d+|the \w+)\b.*")
CHAPTER = re.compile(r"(?:CHAPTER|Chapter) ([IVXLCDM]+|\d+)\b.*|(PRELUDE|PROLOGUE|FINALE|EPILOGUE)\.?")

# other ways to mark chapters, for books without "Chapter I": the first one that is found three times is used
OTHER_HEADINGS = [re.compile(r"STAVE [IVX]+\b.*"), re.compile(r"[IVXLC]+\. [A-Z][A-Z .,’'-]{4,}"),
                  re.compile(r"[IVXLC]+\.?|\d+\.?"), re.compile(r"[A-Z][A-Z .,’'-]{5,}[A-Z]")]

SENTENCE = re.compile(r"\w+ (?:the )?\w+,? [a-z]")  # "Chapter 3 of his book was ..." is no heading


@lru_cache
def language_model():
    return spacy.load("en_core_web_sm", disable=["ner"])


def download(book_id: str, folder: Path) -> str:
    path = folder / "raw.txt"
    if not path.exists():
        with urllib.request.urlopen(MIRROR.format(book_id), timeout=60) as response:
            data = response.read()
        folder.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def get_field(header: str, name: str) -> str:
    match = re.search(rf"^{name}: (.+)", header, re.M)
    return match.group(1).strip() if match else "Unknown"


def keep_heading(illustration: re.Match) -> str:
    """Some first chapters have their heading inside the decoration above them."""
    lines = [line.strip() for line in illustration[0].rstrip("]").split("\n")]
    return "\n".join(line for line in lines if CHAPTER.fullmatch(line))


def clean_body(body: str) -> str:
    body = ILLUSTRATION.sub(keep_heading, body).replace("_", "")
    body = re.sub(r'(^|[\s(\[—-])"', r"\1“", body, flags=re.M)  # straight quotes to curly ones
    return body.replace('"', "”")


def find_other_heading(lines: list[str]) -> re.Pattern | None:
    if any(CHAPTER.fullmatch(line) for line in lines):
        return None
    return next((p for p in OTHER_HEADINGS if len({line for line in lines if p.fullmatch(line)}) >= 3), None)


def split_chapters(body: str, own: bool = False) -> list[tuple[str, str]]:
    """own: a pasted text. It has no title page, so everything before the first heading belongs to the story."""
    prefix, found, opening = "", [], []
    lines = [line.strip() for line in body.split("\n")]
    other = find_other_heading(lines)
    if own and not other and not any(CHAPTER.fullmatch(line) for line in lines):
        other = GROUP  # a story with parts, but without chapters
    for line in body.split("\n"):
        text = line.strip()
        if own and (len(text.split()) > 12 or SENTENCE.match(text)):
            text = ""
        if other is not GROUP and (match := GROUP.fullmatch(text)):
            prefix = f"{match[1].title()} {match[2]}, "
        elif match := CHAPTER.fullmatch(text):
            title = f"{prefix}Chapter {match[1]}" if match[1] else match[2].title()
            title = prefix + text if own else title
            found.append((title, []))
        elif other and other.fullmatch(text):
            words = [w if re.fullmatch(r"[IVXLC]+[.:]?", w) else w.capitalize() for w in text.split()]
            found.append((" ".join(words) if len(words) > 1 else f"Chapter {text.rstrip('.')}", []))
        else:
            (found[-1][1] if found else opening).append(line)
    if not found:
        return [("", body)]

    # the contents page lists every title once before the book really starts
    titles = [title for title, _ in found]
    if titles.count(titles[0]) > 1 and len(" ".join(found[0][1]).split()) < 200:
        start = titles.index(titles[0], 1)
        opening += [line for _, lines in found[:start] for line in lines]
        found = found[start:]

    # a preface, or a first chapter whose heading was not recognised
    if own:
        found.insert(0, ("", opening))
    elif (words := len(" ".join(opening).split())) > 300:
        print(f"Warning: {words} words before {found[0][0]} are kept as a chapter called Opening.")
        found.insert(0, ("Opening", opening))
    return [(title, "\n".join(lines)) for title, lines in found]


def split_paragraphs(text: str) -> list[str]:
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    return [p for p in paragraphs if re.search(r"\w", p)]


def join_cut(sentences: list[str]) -> list[str]:
    """spaCy also cuts after "alas!" and “Why?”, but a sentence that begins with a small letter goes on from there."""
    result = []
    for sentence in sentences:
        if result and re.match(r"[“‘(]?[a-zà-ÿ]", sentence):
            result[-1] += " " + sentence
        else:
            result.append(sentence)
    return result


def split_into_parts(counts: list[int], target: int = PART_WORDS) -> list[list[int]]:
    """counts holds the words per paragraph. Returns [first, last] paragraph numbers."""
    running, total = [], 0
    for count in counts:
        total += count
        running.append(total)

    number = max(1, round(total / target))
    ends = {len(counts) - 1}
    for n in range(1, number):
        goal = total * n / number
        ends.add(min(range(len(counts)), key=lambda i: abs(running[i] - goal)))
    ends = sorted(ends)
    return [[start, end] for start, end in zip([0] + [e + 1 for e in ends], ends)]


def build_book(raw: str, book_id: str) -> dict:
    raw = raw.replace("\r\n", "\n")
    start, end = START.search(raw), END.search(raw)
    if not start or not end:
        raise ValueError("This is not a Project Gutenberg text: the START and END lines are missing.")
    header = raw[:start.start()]
    return make_book(raw[start.end():end.start()], book_id, get_field(header, "Title"), get_field(header, "Author"))


def build_own_text(text: str, book_id: str, title: str, author: str) -> dict:
    """A text that the admin has pasted."""
    text = text.replace("\r\n", "\n").strip()
    if start := START.search(text):  # somebody copied a whole Gutenberg file
        end = END.search(text)
        text = text[start.end():end.start() if end else None].strip()
    long_lines = sum(len(line) for line in text.split("\n") if len(line) > 100) > len(text) / 2
    if long_lines or not re.search(r"\n\s*\n", text):  # copied from a website, where every line is a paragraph
        text = text.replace("\n", "\n\n")
    return make_book(text, book_id, title, author, own=True)


def make_book(body: str, book_id: str, title: str, author: str, own: bool = False) -> dict:
    chapters, paragraphs = [], []
    for name, text in split_chapters(clean_body(body), own):
        found = split_paragraphs(text)
        if not found:
            continue
        offset = len(paragraphs)
        parts = split_into_parts([len(p.split()) for p in found])
        chapters.append({"title": name, "summary": "", "parts": [[a + offset, b + offset] for a, b in parts]})
        paragraphs += found

    if not chapters:
        raise ValueError("This text has no paragraphs.")
    if chapters[0]["title"] == "":
        if not own:
            print("Warning: no chapter headings found, so the whole book is one chapter.")
        chapters[0]["title"] = title

    result = []
    for doc in language_model().pipe(paragraphs):
        sentences = join_cut([s.text.strip() for s in doc.sents if s.text.strip()])
        result.append({"original": sentences, "short": sentences, "words": {}, "speaker": None,
                       "marks": {"original": [], "short": []}})
    return {"id": book_id, "title": title, "author": author, "vocabulary": {}, "chapters": chapters,
            "paragraphs": result}
