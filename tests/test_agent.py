import asyncio
import json
import re
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from app import app
from evaluation.questions import Watched
from mcp_server import make_server
from simplifier import llm, search
from simplifier.agent import answer, real_quotes
from simplifier.tools import BookTools


def test_haiku_answers_in_the_app_if_claude_code_is_there(monkeypatch):
    monkeypatch.setattr(llm, "use_claude", False)
    for place, expected in (("claude.exe", True), (None, False)):
        monkeypatch.setattr("app.shutil.which", lambda _, place=place: place)
        with TestClient(app, base_url="http://127.0.0.1"):
            assert llm.use_claude is expected


def test_a_stored_step_of_either_model_is_used(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    step, messages = {"content": "", "calls": []}, [{"role": "system", "content": "s"}]
    monkeypatch.setattr(llm, "claude_step", lambda *_: step)
    with llm.only(llm.CLAUDE_MODEL):
        llm.next_step(messages, [])
    monkeypatch.setattr(llm, "offline", True)  # the demo
    assert llm.next_step(messages, []) == step


def test_the_evaluation_sees_what_the_agent_was_shown(tiny_book):
    tools = Watched("1", 8)
    tools.recent()
    assert tools.seen == set()  # the last paragraphs are always shown, so they are no result of a search
    tools.read_paragraphs(2, 4)
    assert tools.seen == {2, 3, 4}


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


def test_a_second_search_shows_other_passages_to_the_agent(tiny_book, monkeypatch):
    monkeypatch.setattr("simplifier.tools.PASSAGES", 1)
    tools = BookTools("1", 11)
    assert tools.search_passages("x") == tools.search_passages("x")  # another AI program may have forgotten the first one
    tools.only_new = True
    shown = [tools.search_passages("x") for _ in range(4)]
    assert ["word0" in shown[0], "word4" in shown[1], "word8" in shown[2], "word" in shown[3]] == [True, True, True, False]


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


@pytest.fixture
def client():
    return TestClient(app, base_url="http://127.0.0.1")


def test_no_answer_of_the_model_is_not_a_fact_about_the_book(tiny_book, client, play):
    play(steps=[[]], final=None)
    lines = client.post("/api/books/1/ask", json={"question": "Who is Anna?", "paragraph": 3}).text.splitlines()
    assert "gave no answer" in json.loads(lines[-1])["error"]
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
        play(steps=[[]], final={"answer": text, "quotes": [quote]})
        assert list(answer("Who found it?", BookTools("1", 5)))[-1]["answer"] == shown


def test_bad_questions_are_refused_before_a_model_runs(tiny_book, client, play):
    asked = play(steps=[[]], final={})
    for question in ("", "   ", "a" * 301):
        assert client.post("/api/books/1/ask", json={"question": question, "paragraph": 3}).status_code == 422
    assert client.post("/api/books/1/ask", json={"question": "Who?", "paragraph": 99}).status_code == 404
    assert client.post("/api/books/2/ask", json={"question": "Who?", "paragraph": 0}).status_code == 404
    assert not asked


def test_a_missing_ollama_gives_a_clear_message(tiny_book, client, tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm.ollama, "chat", Mock(side_effect=ConnectionError("refused")))
    lines = client.post("/api/books/1/ask", json={"question": "Who is Anna?", "paragraph": 3}).text.splitlines()
    assert "Ollama did not answer" in json.loads(lines[-1])["error"]


def test_every_question_starts_with_a_search(tiny_book, play):
    asked = play(steps=[[]], final={"answer": "Anna.", "quotes": [{"paragraph": 2, "text": "I found word2 there."}]})
    events = list(answer("Who found it?", BookTools("1", 5)))
    assert events[0] == {"step": "Searching what you have read"}
    assert "word5" in asked[0][-1]["content"]  # the model sees what the search found before it decides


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
