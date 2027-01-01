"""Looks words up in Open English WordNet, which works without the internet after the first use."""
from functools import lru_cache
from threading import Lock

import wn
from wn.morphy import Morphy

from simplifier import settings

LEXICON = "oewn:2025+"
SPEECH_PARTS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}
MEANINGS = 3
lock = Lock()  # all readers share one connection to the dictionary, which can't look up two words at once


@lru_cache(maxsize=1)
def open_dictionary() -> wn.Wordnet:
    settings.DICTIONARY.mkdir(parents=True, exist_ok=True)
    wn.config.data_directory = settings.DICTIONARY
    wn.config.allow_multithreading = True
    if not any(lexicon.specifier() == LEXICON for lexicon in wn.lexicons()):
        wn.download(LEXICON)
    return wn.Wordnet(LEXICON, lemmatizer=Morphy())  # Morphy finds "sister" for "sisters"


LITTLE_WORDS = {"it", "us", "who", "me", "or", "am", "as", "at", "is", "my", "no", "so", "we", "if", "i"}  # not IT, and not two letters "u"


@lru_cache(maxsize=1000)
def define(word: str) -> dict:
    with lock:
        entries = open_dictionary().words(word.lower().removesuffix("’s"))
        small = [e for e in entries if e.lemma().islower()]  # "sister" before "Sister", the nun
        if word.lower() in LITTLE_WORDS:
            entries = [e for e in small if len(e.lemma()) >= len(word)]
        else:
            entries = small or entries
        if not entries:
            return {"word": word, "sound": "", "meanings": []}

        found = []
        for entry in entries:
            kind = SPEECH_PARTS.get(entry.pos, entry.pos)
            label = kind if entry.lemma() == entries[0].lemma() else f"{kind}, {entry.lemma()}"
            found += [(rank, [label, synset.definition()]) for rank, synset in enumerate(entry.synsets())]
        found.sort(key=lambda f: f[0])  # the first meaning of every entry, then the second ones
        sounds = [p.value for form in entries[0].forms(data=True) for p in form.pronunciations()]
        return {"word": entries[0].lemma(), "sound": sounds[0] if sounds else "",
                "meanings": [meaning for _, meaning in found[:MEANINGS]]}
