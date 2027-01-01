"""Splits long sentences, finds modern words for old ones, and summarises chapters."""
import re
import threading
from collections import Counter
from functools import lru_cache

from simplifier import llm
from simplifier.clean import language_model
from simplifier.vocabulary import is_uncommon, score

MAX_WORDS = 20
BLOCK_WORDS = 400
MAX_CHARACTERS = 90000  # what fits into the model's memory
PIECE_CHARACTERS = 60000
SO_THAT = re.compile(r"\b(?:so|such)\b(?! (?:that|on|forth)\b)[^.,;:!?]{1,60},? that\b", re.I)  # "so tired that"
SO = re.compile(r"\b(?:so|such) (?!on\b|forth\b)\w")
CONDITION = re.compile(r"\b(?:if|unless|whether|suppose|when|until)\b", re.I)
SPEECH = re.compile(r"“[^”]*”?")
# not in the middle of a compound, and not the first half of "couldn’t"
WORD = re.compile(r"(?<![\w’-])(?:’(?=[Tt](?:is|was)\b))?[^\W\d_]+(?![\w-]|’t)")

SPLIT_PROMPT = """You split one long sentence into several short ones for readers with a short attention span.
Rules:
- Every new sentence has at most 18 words and is a complete sentence with its own subject and verb. No fragments.
- Repeat the subject (a name, he, she, it, they) when a new sentence needs one.
- Keep the author's words, facts and order. Do not explain, comment, summarise or leave anything out.
Example: "The old man, who had lost his son in the war, and whose house stood empty, walked slowly to the gate, hoping for a letter." ->
["The old man had lost his son in the war.", "His house stood empty.", "He walked slowly to the gate.", "He was hoping for a letter."]"""
SPEECH_PROMPT = """
The text is what a character says aloud. Keep it as direct speech with I, you and we, exactly as this character would say it. Do not add quotation marks."""
CHECK_PROMPT = """You compare an original sentence from a novel with a version split into short sentences. Decide whether the meaning is the same.
It is NOT the same if: a different person does something, a "not" or "never" was lost or added, a condition or cause changed, a fact is missing, or something was invented.
These are fine: more sentences, a repeated subject, simpler grammar, old words that stayed.
First write in one short line each what the original says and what the new version says about who does what. Then name the problem, or leave it empty. Then decide."""
WORDS_PROMPT = """You replace difficult or old-fashioned words with common modern ones. For each numbered word marked like [3:word], give one replacement of one or two everyday words that fits the sentence in the same grammatical form and keeps the meaning in this context. If the word is already easy, or no common word fits, repeat the original word."""
SUMMARY_PROMPT = """Summarise this chapter for readers with a short attention span, in 80 to 120 words. Use short sentences, only everyday words, and the present tense. Use only this chapter."""

TEXT = {"type": "string"}
SENTENCES = llm.make_object(sentences=llm.make_list(TEXT))
CHECK = llm.make_object(original_says=TEXT, new_says=TEXT, problem=TEXT, same={"type": "boolean"})
NEW_WORDS = llm.make_object(words=llm.make_list(llm.make_object(id={"type": "integer"}, new=TEXT)))

counts = Counter()  # how many long pieces were split, and how many kept their wording
lock = threading.Lock()  # one spaCy model is shared by all threads


def pieces(sentence: str, inside_speech: bool = False) -> list[str]:
    """Cuts between speech and narration. A quoted word inside narration is not speech."""
    cuts = {0, len(sentence)}
    if inside_speech:  # the speech began in an earlier sentence
        cuts.add(sentence.find("”") + 1 or len(sentence))
    for match in SPEECH.finditer(sentence):
        before = sentence[:match.start()].rstrip()
        if not before or before[-1] in ",:;—–-)":
            cuts |= set(match.span())
    cuts = sorted(cuts)
    return [sentence[a:b] for a, b in zip(cuts, cuts[1:])]


def speech_continues(sentence: str, inside_speech: bool) -> bool:
    """Whether the next sentence is still inside the quote marks."""
    if "“" in sentence or "”" in sentence:
        return sentence.rfind("“") > sentence.rfind("”")
    return inside_speech


def shorten(sentence: str, inside_speech: bool = False) -> list[str]:
    result = [""]
    for number, piece in enumerate(pieces(sentence, inside_speech)):
        is_speech = piece.startswith("“") or (inside_speech and number == 0)
        new = [piece] if len(piece.split()) <= MAX_WORDS else split_piece(piece, is_speech)
        result[-1] += new[0]
        result += new[1:]
    return [text.strip() for text in result]


def split_piece(piece: str, is_speech: bool) -> list[str]:
    core = piece.strip(" “”" if is_speech else " ").lstrip("—")
    start = piece.index(core)
    new = list(split_text(core, is_speech))
    if core[0].islower() and re.search(rf"\b{re.escape(new[0].split()[0].lower())}\b", core):
        new[0] = new[0][0].lower() + new[0][1:]  # “Yes,” he said. and not “Yes,” He said.
    if core[-1] in ",;:—–-":
        new[-1] = new[-1].rstrip(" .,;:—–-") + core[-1]
    new[0] = piece[:start] + new[0]
    new[-1] += piece[start + len(core):]
    return new


@lru_cache(maxsize=None)  # the step "who is meant" needs exactly the same sentences again
def split_text(text: str, is_speech: bool) -> tuple[str, ...]:
    system = SPLIT_PROMPT + (SPEECH_PROMPT if is_speech else "")
    question = text
    for _ in range(2):
        answer = llm.ask(system, question, SENTENCES, purpose="split")
        written = [s.strip() for s in answer["sentences"] if s.strip(" “”")] if answer else []
        new = [s.strip(" “”") for s in written]
        same, problem = False, "Words were lost or invented."
        if new and keeps_content(text, new):
            problem = torn_apart(text, new)
            if not problem:
                same, problem = same_meaning(text, new)
        if same:
            counts["split"] += 1
            if is_speech:
                return tuple(re.sub(r'"([^"]*)"', r"‘\1’", s).replace('"', "") for s in new)
            goes_on = text.count("“") > text.count("”")  # the quotation ends only in the next sentence of the book
            if goes_on:
                written[-1] = written[-1].removesuffix("”")
            return tuple(mend_quotes(s, goes_on) for s in written)
        question = f"{text}\n\nA first try was wrong: {problem} Avoid this mistake."
    counts["kept"] += 1
    halves = [half[:1].upper() + half[1:] if number else half for number, half in enumerate(text.split("; "))]
    return (*(half + "." for half in halves[:-1]), halves[-1])


def mend_quotes(sentence: str, goes_on: bool) -> str:
    """The model writes a "quoted word" with straight marks, and sometimes forgets one of the two."""
    sentence = re.sub(r'"([^"]*)"', r"“\1”", sentence)
    sentence = re.sub(r'(^|[\s(—–-])"', r"\1“", sentence).replace('"', "”")
    missing = sentence.count("“") - sentence.count("”")
    if missing < 0:  # the beginning is in another sentence
        return sentence.replace("”", "", -missing)
    return sentence if goes_on else sentence + "”" * missing


def content_words(text: str) -> set[str]:
    with lock:
        return {t.lemma_.lower() for t in language_model()(text) if t.is_alpha and not t.is_stop}


def keeps_content(original: str, new: list[str]) -> bool:
    """A quick first check: most words stayed, and few were added."""
    before, after = content_words(original), content_words(" ".join(new))
    shared = len(before & after)
    return shared >= 0.7 * len(before) and shared >= 0.7 * len(after)


def torn_apart(original: str, new: list[str]) -> str:
    """Says what is wrong if two parts that need each other are in different sentences. The model often misses this."""
    if SO_THAT.search(original) and any(SO.search(s) and " that " not in s for s in new):
        return "“so” lost its “that”. Keep both in one sentence, or write “very” and begin the next sentence with “So”."
    if re.search(r"\b(?:if|unless)\b", original, re.I) and not any(CONDITION.search(s) for s in new):
        return "The condition was lost. Keep the “if” and its result in one sentence."
    return ""


def same_meaning(original: str, new: list[str]) -> tuple[bool, str]:
    answer = llm.ask(CHECK_PROMPT, f"Original: {original}\nNew version: {' '.join(new)}", CHECK, purpose="meaning check")
    return (answer["same"], answer["problem"]) if answer else (False, "The meaning changed.")


def shorten_paragraph(paragraph: dict) -> list[str]:
    short, inside_speech = [], paragraph["original"][0].startswith("—")  # some books write speech with a dash
    for sentence in paragraph["original"]:
        short += shorten(sentence, inside_speech)
        inside_speech = speech_continues(sentence, inside_speech)
    return short


def accept_word(old: str, new: str) -> bool:
    words = new.split()
    return 1 <= len(words) <= 3 and min(score(word) for word in words) >= score(old) + 0.5


def modern_words(paragraphs: list[dict], forms: set[str]) -> None:
    """Fills "words" of every paragraph, such as {"forlorn": "sad"}."""
    texts = [" ".join(p["original"]) for p in paragraphs]
    lowercase = {word for text in texts for word in WORD.findall(text) if word.islower()}
    names = {word.lower() for form in forms for word in form.split()}

    blocks, size = [[]], 0
    for number, text in enumerate(texts):
        if size and size + len(text.split()) > BLOCK_WORDS:
            blocks.append([])
            size = 0
        blocks[-1].append(number)
        size += len(text.split())

    def replace_block(block: list[int]) -> None:
        asked = []  # (paragraph number, word)

        def number_word(match: re.Match, paragraph: int) -> str:
            word = match[0].lower()
            if word in names or word not in lowercase or not is_uncommon(word):
                return match[0]
            if (paragraph, word) not in asked:
                asked.append((paragraph, word))
            return f"[{asked.index((paragraph, word)) + 1}:{match[0]}]"

        marked = "\n".join(WORD.sub(lambda m: number_word(m, n), texts[n]) for n in block)
        answer = llm.ask(WORDS_PROMPT, marked, NEW_WORDS, purpose="modern words") if asked else None
        for item in answer["words"] if answer else []:
            if 1 <= item["id"] <= len(asked):
                paragraph, old = asked[item["id"] - 1]
                new = item["new"].strip().lower()
                if accept_word(old, new):
                    paragraphs[paragraph]["words"][old] = new

    llm.run_all("Modern words", replace_block, blocks)


def summarise(chapter_text: str) -> str:
    """A chapter that doesn't fit into the model's memory is summarised in pieces, and then the summaries are."""
    def ask(text: str) -> str:
        answer = llm.ask(SUMMARY_PROMPT, text, llm.make_object(summary=TEXT), purpose="summary")
        return answer["summary"] if answer else ""

    if len(chapter_text) <= MAX_CHARACTERS:
        return ask(chapter_text)
    parts = [""]
    for paragraph in chapter_text.split("\n"):
        if parts[-1] and len(parts[-1]) + len(paragraph) > PIECE_CHARACTERS:
            parts.append("")
        parts[-1] += paragraph[:PIECE_CHARACTERS] + "\n"
    return ask("\n".join(ask(part) for part in parts))
