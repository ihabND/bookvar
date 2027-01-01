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
    folder = settings.DATA / "wordnet"
    folder.mkdir(parents=True, exist_ok=True)
    wn.config.data_directory = folder
    wn.config.allow_multithreading = True
    if not any(lexicon.specifier() == LEXICON for lexicon in wn.lexicons()):
        wn.download(LEXICON)
    return wn.Wordnet(LEXICON, lemmatizer=Morphy())  # Morphy finds "sister" for "sisters"


@lru_cache(maxsize=1000)
def define(word: str) -> dict:
    with lock:
        entries = open_dictionary().words(word.lower().removesuffix("’s"))
        entries = [e for e in entries if e.lemma().islower()] or entries  # "sister" before "Sister", the nun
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
