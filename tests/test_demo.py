"""Starts the server as the public demo runs: its own data folder, and no AI model."""
import json

import pytest
from conftest import ANSWER, QUESTIONS, fingerprints

import make_demo
from simplifier import book_file, search
from simplifier.settings import VERSION


@pytest.fixture
def demo(tiny_book_file, tmp_path, start_server):
    book_file.add_book_file(tiny_book_file, tmp_path)
    return start_server(host="demo.test", DEMO="1", DATA_FOLDER=str(tmp_path), ALLOWED_HOSTS="demo.test")


def test_the_demo_shows_everything_and_changes_nothing(demo, tmp_path):
    before = fingerprints(tmp_path)
    assert demo.get("/api/settings").json() == {"app": "Bookvar", "version": VERSION, "ai": False, "demo": True}
    assert demo.get("/api/books").json()[0]["title"] == "Tiny"

    for method in ("GET", "POST", "PUT", "DELETE"):
        for address in ("/api/admin/books", "/api/admin/books/1", "/admin.html"):
            assert demo.request(method, address).status_code == 404
    assert demo.get("/api/books", headers={"Host": "elsewhere.test"}).status_code == 400

    assert demo.get("/api/books/1/who", params={"name": "c1", "paragraph": 6}).json()["answer"] == "Anna finds things."
    shown = demo.get("/api/books/1/questions", params={"read": 0}).json()  # visitors see all of them at once
    assert [q["question"] for q in shown["questions"]] == [q["question"] for q in reversed(QUESTIONS)]
    for question in shown["questions"]:
        assert demo.post("/api/books/1/ask", json=question).json() == ANSWER
    assert fingerprints(tmp_path) == before


def test_only_free_texts_get_into_the_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(search, "DATA", tmp_path)
    for number, book in (("1000001", {"public": False}), ("1000002", {"public": True}), ("43", {}), ("99", {})):
        (tmp_path / number).mkdir()
        (tmp_path / number / "book.json").write_text(json.dumps(book), encoding="utf-8")
        (tmp_path / number / "vectors.npy").touch()
    assert make_demo.find_books() == ["43", "1000002"]
