"""An exported book must say exactly what the full version says, and only books that may be shared leave the computer."""
import json

import pytest
from fastapi.testclient import TestClient

from app import app
from simplifier import book_file, export, llm, people, saved, search, settings
from simplifier.search import NOT_YET


@pytest.fixture
def prepared(tiny_book, tmp_path_factory, monkeypatch):
    """The tiny book, with an AI whose notes depend on the text that it gets."""
    def ask(system, user, schema, think=False, purpose=""):
        if purpose == "who is this":
            return {"answer": f"She found {user.count('I found')} words."}
        known = "Who found it?" in user
        return {"quotes": [{"paragraph": 2, "text": "I found word2 there."}] if known else [], "answer": "Anna found it."}

    monkeypatch.setattr(llm, "CACHE", tmp_path_factory.mktemp("cache") / "cache.sqlite")
    monkeypatch.setattr(llm, "ask", ask)
    monkeypatch.setattr(export, "QUESTIONS", tmp_path_factory.mktemp("questions"))
    return tiny_book


def write_questions(*questions: dict) -> None:
    (export.QUESTIONS / "1.json").write_text(json.dumps(questions), encoding="utf-8")


def change_book(folder, **changes) -> None:
    path = folder / "1" / "book.json"
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | changes), encoding="utf-8")
    search.load_book.cache_clear()


def test_an_exported_book_says_the_same(prepared, tmp_path_factory, monkeypatch):
    write_questions({"paragraph": 5, "question": "Who found it?"}, {"paragraph": 9, "question": "Who dies?", "unknown": True})
    clicks = [("c1", 1), ("c1", 3), ("c1", 6), ("c1", 11), ("c2", 6)]
    expected = [search.who_is("1", *click) for click in clicks]
    assert len({note["answer"] for note in expected}) == 4  # the parts differ, and Bob is not known yet

    made = export.make("1", tmp_path_factory.mktemp("made"))
    new = tmp_path_factory.mktemp("new")
    book_file.add_book_file(made, new)
    monkeypatch.setattr(search, "DATA", new)
    monkeypatch.setattr(settings, "NO_AI", True)
    monkeypatch.setattr(llm, "ask", None)
    search.load_book.cache_clear()
    assert [search.who_is("1", *click) for click in clicks] == expected
    assert saved.answer("1", "Who found it?", 5)["quotes"] == [{"paragraph": 2, "text": "I found word2 there."}]
    assert saved.answer("1", "Who dies?", 9) == {"answer": NOT_YET, "quotes": []}


def test_a_book_needs_no_questions(prepared, tmp_path_factory):
    files = book_file.read_book_file(export.make("1", tmp_path_factory.mktemp("made")))
    assert json.loads(files["questions.json"]) == []


@pytest.mark.parametrize("question, reason", [
    ({"paragraph": 9, "question": "Who dies?"}, "no answer.*Who dies"),
    ({"paragraph": 5, "question": "Who found it?", "unknown": True}, "should not know.*Who found it"),
])
def test_a_question_with_a_surprise_is_named(prepared, tmp_path_factory, question, reason):
    write_questions(question)
    with pytest.raises(export.NotReady, match=reason):
        export.make("1", tmp_path_factory.mktemp("made"))


def test_only_finished_books_that_may_be_shared_are_exported(prepared, tmp_path_factory):
    target = tmp_path_factory.mktemp("made")
    change_book(prepared, author="A Writer (Project Gutenberg)")
    with pytest.raises(export.NotReady, match="Project Gutenberg"):
        export.make("1", target)
    change_book(prepared, author="A Writer")
    (prepared / "1" / "vectors.npy").unlink()
    with pytest.raises(export.NotReady, match="not prepared"):
        export.make("1", target)
    (prepared / "1").rename(prepared / "1000001")
    (prepared / "1000001" / "vectors.npy").touch()
    with pytest.raises(export.NotReady, match="free of copyright"):
        export.make("1000001", target)
    assert not list(target.iterdir())


def test_everybody_who_can_be_clicked_is_found(tiny_book):
    book, _ = search.load_book("1")
    book["paragraphs"][5]["speaker"] = "c2"
    assert people.people_in(book, 4, 7) == {"c1", "c2"}


def test_the_admin_panel_gives_the_file_or_the_reason(prepared):
    client = TestClient(app, base_url="http://127.0.0.1")
    done = client.post("/api/admin/books/1/export")
    assert done.status_code == 200 and "Tiny.bookvar" in done.headers["content-disposition"]
    assert done.content.startswith(b"PK")
    write_questions({"paragraph": 9, "question": "Who dies?"})
    refused = client.post("/api/admin/books/1/export")
    assert refused.status_code == 409 and "Who dies?" in refused.json()["detail"]
    assert client.post("/api/admin/books/7/export").status_code == 409
