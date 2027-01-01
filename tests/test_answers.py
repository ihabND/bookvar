import asyncio
import json
import re
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from app import app
from mcp_server import make_server
from simplifier import llm, search
from simplifier.answers import answer, real_quotes
from simplifier.tools import BookTools


def test_haiku_answers_in_the_app_if_claude_code_is_there(monkeypatch):
    monkeypatch.setattr(llm, "use_claude", False)
    for place, expected in (("claude.exe", True), (None, False)):
        monkeypatch.setattr("app.shutil.which", lambda _, place=place: place)
        with TestClient(app, base_url="http://127.0.0.1"):
            assert llm.use_claude is expected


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


def test_a_preface_can_not_give_the_story_away(tiny_book):
    book = search.load_book("1")[0]
    book["chapters"][0]["title"] = "Opening"  # the first four paragraphs
    for position in (2, 7):
        tools = BookTools("1", position)
        shown = [tools.search_passages("x"), tools.find_person("Anna"), tools.read_paragraphs(0, 9), tools.recent()]
        assert all(int(n) >= 4 for text in shown for n in re.findall(r"word(\d+)", text))
    assert "summary2" in tools.chapter_summary(1)  # the first real chapter
    assert real_quotes([{"paragraph": 1, "text": "I found word1 there."}], tools) == []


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
    """Replaces the model with a prepared reply. Returns the mock, which knows what the model was asked."""
    def start(reply: dict | None) -> Mock:
        monkeypatch.setattr(llm, "ask", model := Mock(return_value=reply))
        return model
    return start


@pytest.mark.parametrize("position", [0, 5])
def test_the_model_gets_one_search_and_nothing_later(tiny_book, play, position):
    asked = play({"answer": "Anna found it.", "quotes": [{"paragraph": 0, "text": "I found word0 there."}]})
    assert answer("What did Anna find?", BookTools("1", position))["answer"] == "Anna found it."
    (_, text, _), _ = asked.call_args
    assert asked.call_count == 1 and text.count("word0 ") == 2  # found by the search, and in the last paragraphs
    assert max(int(n) for n in re.findall(r"word(\d+)", text)) == position


def test_only_real_quotes_count(tiny_book):
    tools = BookTools("1", 5)
    good = {"paragraph": 4, "text": '"I  found word2 there.'}
    assert real_quotes([good], tools) == [{"paragraph": 2, "text": "I found word2 there."}]
    not_real = [{"paragraph": 2, "text": "I lost word2 there."}, {"paragraph": 9, "text": "I found word9 there."},
                {"paragraph": 2, "text": "I found"}]
    assert real_quotes(not_real, tools) == []


def test_an_answer_without_a_real_quote_is_not_shown(tiny_book, play):
    play({"answer": "Anna is the thief.", "quotes": [{"paragraph": 1, "text": "Anna stole it."}]})
    assert answer("Who is the thief?", BookTools("1", 5)) == {"answer": search.NOT_YET, "quotes": []}


def test_an_answer_that_names_a_later_person_is_not_shown(tiny_book, play):
    play({"answer": "It was Bob.", "quotes": [{"paragraph": 2, "text": "I found word2 there."}]})
    assert answer("Who is the thief?", BookTools("1", 5)) == {"answer": search.NOT_YET, "quotes": []}


@pytest.fixture
def client():
    return TestClient(app, base_url="http://127.0.0.1")


def test_no_answer_of_the_model_is_not_a_fact_about_the_book(tiny_book, client, play):
    play(None)
    reply = client.post("/api/books/1/ask", json={"question": "Who is Anna?", "paragraph": 3})
    assert reply.status_code == 503 and "gave no answer" in reply.json()["detail"]
    note = client.get("/api/books/1/who", params={"name": "c1", "paragraph": 7})
    assert note.status_code == 503 and "gave no answer" in note.json()["detail"]


def test_a_later_name_of_a_known_person_stays_secret(tiny_book, play):
    path = tiny_book / "1" / "characters.json"
    people = json.loads(path.read_text(encoding="utf-8"))
    people[0]["forms"] += ["Miss Anna", "Countess Orlova"]  # Anna's real name, which has not been said
    path.write_text(json.dumps(people), encoding="utf-8")
    search.load_book.cache_clear()
    tools = BookTools("1", 5)
    assert "Nobody called" in tools.find_person("Countess Orlova")
    assert tools.find_person("Miss Anna").startswith("Names so far: Anna\n")
    quote = {"paragraph": 2, "text": "I found word2 there."}
    for text, shown in (("Countess Orlova found it.", search.NOT_YET), ("Miss Anna found it.", "Miss Anna found it.")):
        play({"answer": text, "quotes": [quote]})
        assert answer("Who found it?", BookTools("1", 5))["answer"] == shown


def test_bad_questions_are_refused_before_a_model_runs(tiny_book, client, play):
    asked = play({})
    for question in ("", "   ", "a" * 301):
        assert client.post("/api/books/1/ask", json={"question": question, "paragraph": 3}).status_code == 422
    assert client.post("/api/books/1/ask", json={"question": "Who?", "paragraph": 99}).status_code == 404
    assert client.post("/api/books/2/ask", json={"question": "Who?", "paragraph": 0}).status_code == 404
    assert not asked.called


def test_a_missing_ollama_gives_a_clear_message(tiny_book, client, tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm.ollama, "chat", Mock(side_effect=ConnectionError("refused")))
    reply = client.post("/api/books/1/ask", json={"question": "Who is Anna?", "paragraph": 3})
    assert reply.status_code == 503 and "Ollama did not answer" in reply.json()["detail"]


def test_other_ai_programs_get_the_tools_but_not_the_position(tiny_book):
    async def use_server():
        async with Client(make_server("1", 5)) as other_program:
            tools = (await other_program.list_tools()).tools
            reply = await other_program.call_tool("read_paragraphs", {"first": 0, "last": 11})
            return tools, reply.content[0].text

    tools, text = asyncio.run(use_server())
    assert [tool.name for tool in tools] == ["search_passages", "find_person", "read_paragraphs", "chapter_summary"]
    assert "position" not in str([tool.input_schema for tool in tools])
    assert "word5" in text and "word6" not in text
