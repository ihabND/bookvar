"""Asks the 49 questions of the Margin project about five novels, with the reader in the middle of the book.

27 questions ask for a secret that the book reveals later, 22 can be answered from what has been read.
"""
import re

from simplifier import search

BOOKS = {"mysterious-affair-at-styles": "863", "hound-of-the-baskervilles": "2852", "study-in-scarlet": "244",
         "treasure-island": "120", "pride-and-prejudice": "1342"}


def words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def position(book: dict, title: str) -> int:
    """The last paragraph before this chapter. Margin writes titles such as "CHAPTER XXIX." and "X The Voyage"."""
    number, name = re.fullmatch(r"(?:chapter )?([ivxlc]+|\d+)\b ?(.*)", words(title)).groups()
    starts = [(words(c["title"]), c["parts"][0][0]) for c in book["chapters"]]
    if name:
        found = [first for _, first in starts if words(search.get_text(book, first, first)).startswith(name)]
    else:
        found = [first for chapter, first in starts if chapter.split()[-1] == number]
    if len(found) != 1:
        raise ValueError(f"{len(found)} chapters fit to “{title}”.")
    return found[0] - 1
