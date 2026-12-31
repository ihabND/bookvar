"""Counts the words of a book and ranks them by how rare they are in modern everyday English."""
import math
import urllib.request
from collections import Counter, defaultdict
from functools import lru_cache

from simplifier import settings
from simplifier.clean import language_model

WORD_LIST = settings.DATA / "words" / "en_full.txt"  # film and TV subtitles, CC BY-SA 4.0
WORD_LIST_URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/en/en_full.txt"
UNCOMMON_BELOW = 3.3
WINDOW = 500

# old words that films still use often, so the word list alone would miss them
ARCHAIC = set("""thou thee thy thine ye hath hast doth dost whilst ere hither thither whence whither
hence betwixt nay 'tis 'twas methinks prithee wherefore oft shalt""".split())


@lru_cache
def word_counts() -> tuple[dict, int]:
    if not WORD_LIST.exists():
        WORD_LIST.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(WORD_LIST_URL, timeout=60) as response:
            WORD_LIST.write_bytes(response.read())
    counts = {}
    with WORD_LIST.open(encoding="utf-8") as file:
        for line in file:
            word, count = line.rsplit(" ", 1)
            counts[word] = int(count)
    return counts, sum(counts.values())


def score(word: str) -> float:
    """Uses per billion words as a power of ten: house 5.7, forlorn 2.8, unknown words 0."""
    counts, total = word_counts()
    count = counts.get(word.lower().replace("’", "'"), 0)
    return math.log10(count / total * 1e9) if count else 0


def is_uncommon(word: str) -> bool:
    return word.lower().replace("’", "'") in ARCHAIC or score(word) < UNCOMMON_BELOW


def get_level(value: float) -> str:
    if value == 0:
        return "not in list"
    if value < 2:
        return "very hard"
    if value < 3:
        return "hard"
    return "uncommon" if value < UNCOMMON_BELOW else "common"


def measure(paragraphs: list[dict]) -> dict:
    counts, names, lowercase = Counter(), Counter(), Counter()
    forms, in_order = defaultdict(set), []
    texts = (" ".join(p["original"]) for p in paragraphs)
    for doc in language_model().pipe(texts, disable=["parser"]):
        for token in doc:
            if token.is_alpha:
                lemma = token.lemma_.lower()
                counts[lemma] += 1
                names[lemma] += token.pos_ == "PROPN"
                lowercase[lemma] += token.text[0].islower()
                forms[lemma].add(token.lower_)
                in_order.append(lemma)

    # a name is mostly tagged as one and almost never written in lowercase
    words = [w for w in counts if not (names[w] > counts[w] / 2 and lowercase[w] < counts[w] / 10)]
    scores = {w: max(score(form) for form in forms[w] | {w}) for w in words}
    ranked = sorted(words, key=lambda w: (scores[w] == 0, scores[w], w))
    total = sum(counts[w] for w in words)
    hard = sum(counts[w] for w in words if scores[w] < UNCOMMON_BELOW)

    windows = [in_order[i:i + WINDOW] for i in range(0, max(1, len(in_order) - WINDOW + 1), WINDOW)]
    sentences = sum(len(p["original"]) for p in paragraphs)
    return {
        "total": len(in_order),
        "unique": len(words),
        "variety": round(sum(len(set(w)) / len(w) for w in windows) / len(windows), 3),
        "hard_share": round(hard / total, 3),
        "average_sentence": round(len(in_order) / sentences, 1),
        "words": [[w, counts[w], round(scores[w], 2), get_level(scores[w])] for w in ranked],
    }
