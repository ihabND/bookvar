import json
import re

import numpy as np
import pytest

from simplifier import llm, search
from simplifier.agent import answer, real_quotes
from simplifier.tools import BookTools


@pytest.fixture
def tiny_book(tmp_path, monkeypatch):
    """Three chapters of four paragraphs. Paragraph 7 contains "word7", the summary of chapter 2 "summary2"."""
    paragraphs = [{"original": ["Anna said:", f"“I found word{n} there.”"]} for n in range(12)]
    chapters = [{"title": f"Chapter {n}", "parts": [[4 * n - 4, 4 * n - 1]], "summary": f"This is summary{n}."}
                for n in (1, 2, 3)]
    people = [{"id": "c1", "name": "Anna", "full_name": "Anna", "forms": ["Anna"]},
              {"id": "c2", "name": "Bob", "full_name": "Bob", "forms": ["Bob"]}]
    paragraphs[11]["original"].append("Then Bob came in.")
    book = {"id": "1", "title": "Tiny", "chapters": chapters, "paragraphs": paragraphs}
    (tmp_path / "1").mkdir()
    (tmp_path / "1" / "book.json").write_text(json.dumps(book), encoding="utf-8")
    (tmp_path / "1" / "characters.json").write_text(json.dumps(people), encoding="utf-8")
    np.save(tmp_path / "1" / "vectors.npy", np.ones((3, 2)))
    monkeypatch.setattr(search, "DATA", tmp_path)
    monkeypatch.setattr(llm, "embed", lambda texts: np.ones((len(texts), 2)))
    search.load_book.cache_clear()
    search.load_index.cache_clear()
    yield
    search.load_book.cache_clear()
    search.load_index.cache_clear()


@pytest.mark.parametrize("position", [0, 5, 11])
def test_no_tool_shows_later_text(tiny_book, position):
    tools = BookTools("1", position)
    shown = [tools.search_passages("word11"), tools.find_person("Anna"), tools.read_paragraphs(0, 11), tools.recent(),
             *(tools.chapter_summary(n) for n in (1, 2, 3))]
    for text in shown:
        assert all(int(n) <= position for n in re.findall(r"word(\d+)", text))
    assert all(f"word{position}" in text for text in shown[:4])
    finished = (position + 1) // 4
    assert [bool(re.search(r"summary\d", s)) for s in shown[-3:]] == [n <= finished for n in (1, 2, 3)]


def test_nonsense_gets_a_short_error_and_no_crash(tiny_book):
    tools = BookTools("1", 5)
    assert "word0" in tools.read_paragraphs(-5, 2)
    for text in (tools.read_paragraphs(9, 3), tools.chapter_summary(999), tools.find_person("Nobody")):
        assert text and "word" not in text


def test_a_later_person_is_as_unknown_as_an_invented_one(tiny_book):
    tools = BookTools("1", 5)
    assert tools.find_person("Bob") == tools.find_person("Eve").replace("Eve", "Bob")


@pytest.fixture
def play(monkeypatch):
    """Replaces the model with prepared replies. Returns the messages that the model got."""
    def start(steps: list, final: dict) -> list:
        asked, left = [], iter(steps)

        def next_step(messages, tools):
            asked.append(list(messages))
            return {"content": "", "calls": [{"name": name, "arguments": a} for name, a in next(left)]}

        monkeypatch.setattr(llm, "next_step", next_step)
        monkeypatch.setattr(llm, "ask", lambda *a, **k: final)
        return asked
    return start


def test_only_real_quotes_count(tiny_book):
    tools = BookTools("1", 5)
    good = {"paragraph": 4, "text": '"I  found word2 there.'}
    assert real_quotes([good], tools) == [{"paragraph": 2, "text": "I found word2 there."}]
    not_real = [{"paragraph": 2, "text": "I lost word2 there."}, {"paragraph": 9, "text": "I found word9 there."},
                {"paragraph": 2, "text": "I found"}]
    assert real_quotes(not_real, tools) == []


def test_an_answer_without_a_real_quote_is_not_shown(tiny_book, play):
    play(steps=[[]], final={"answer": "Anna is the thief.", "quotes": [{"paragraph": 1, "text": "Anna stole it."}]})
    assert list(answer("Who is the thief?", BookTools("1", 5)))[-1] == {"answer": search.NOT_YET, "quotes": []}


def test_the_loop_ends_and_survives_wrong_calls(tiny_book, play):
    asked = play(steps=[[("fly_away", {})], [("read_paragraphs", {"first": "x"})]]
                 + [[("search_passages", {"query": "a"})]] * 20,
                 final={"answer": "Anna found it.", "quotes": [{"paragraph": 2, "text": "I found word2 there."}]})
    events = list(answer("What did Anna find?", BookTools("1", 5)))
    assert len(asked) == 6 and events[-1]["answer"] == "Anna found it."


def test_nothing_the_reader_sees_names_a_later_person(tiny_book, play):
    quote = {"paragraph": 2, "text": "I found word2 there."}
    play(steps=[[("search_passages", {"query": "Bob is the thief"}), ("find_person", {"name": "Bob"}),
                 ("find_person", {"name": "Anna"})], []], final={"answer": "It was Bob.", "quotes": [quote]})
    events = list(answer("Who is the thief?", BookTools("1", 5)))
    assert "Bob" not in str(events) and "Anna" in str(events)
    assert events[-1]["answer"] == search.NOT_YET
