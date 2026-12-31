import json
from pathlib import Path

import numpy as np
import pytest

from simplifier import llm, search


def write_tiny_book(data: Path) -> None:
    """Three chapters of four paragraphs. Paragraph 7 contains "word7", the summary of chapter 2 "summary2"."""
    paragraphs = [{"original": ["Anna said:", f"“I found word{n} there.”"]} for n in range(12)]
    paragraphs[11]["original"].append("Then Bob came in.")
    for p in paragraphs:
        p |= {"short": p["original"], "words": {}, "speaker": None, "marks": {
            v: [[0, 0, 4, "c1", "name"]] for v in ("original", "short")}}
    chapters = [{"title": f"Chapter {n}", "parts": [[4 * n - 4, 4 * n - 1]], "summary": f"This is summary{n}."}
                for n in (1, 2, 3)]
    book = {"id": "1", "title": "Tiny", "author": "Nobody", "chapters": chapters, "paragraphs": paragraphs,
            "vocabulary": {"words": []}}
    people = [{"id": "c1", "name": "Anna", "full_name": "Anna", "forms": ["Anna"], "gender": "f"},
              {"id": "c2", "name": "Bob", "full_name": "Bob", "forms": ["Bob"], "gender": "m"}]
    (data / "1").mkdir(parents=True)
    (data / "1" / "book.json").write_text(json.dumps(book), encoding="utf-8")
    (data / "1" / "characters.json").write_text(json.dumps(people), encoding="utf-8")
    np.save(data / "1" / "vectors.npy", np.ones((3, 2)))


@pytest.fixture
def tiny_book(tmp_path, monkeypatch):
    write_tiny_book(tmp_path)
    monkeypatch.setattr(search, "DATA", tmp_path)
    monkeypatch.setattr(llm, "embed", lambda texts: np.ones((len(texts), 2)))
    search.load_book.cache_clear()
    search.load_index.cache_clear()
    yield tmp_path
    search.load_book.cache_clear()
    search.load_index.cache_clear()
