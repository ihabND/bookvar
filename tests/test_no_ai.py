"""The reader without any AI model, as people install it on Windows."""
import os
import shutil
import subprocess
import sys

import pytest
from conftest import ANSWER

from simplifier import book_file, search
from simplifier.search import NOT_YET
from simplifier.settings import VERSION


@pytest.fixture
def reader(tiny_book_file, tmp_path, start_server):
    book_file.add_book_file(tiny_book_file, tmp_path)
    (tmp_path / "2.new").mkdir()  # left over from a book that could not be added
    return start_server(NO_AI="1", DATA_FOLDER=str(tmp_path))


def test_the_reader_works_without_ai(reader):
    assert reader.get("/api/settings").json() == {"app": "Bookvar", "version": VERSION, "ai": False, "demo": False}
    assert [book["title"] for book in reader.get("/api/books").json()] == ["Tiny"]
    assert reader.get("/api/books/1/parts/1").json()["first"] == 4
    assert reader.get("/api/admin/books").status_code == 404
    assert reader.get("/admin.html").status_code == 404


def test_notes_need_no_ai(reader):
    def who(name: str, paragraph: int):
        return reader.get("/api/books/1/who", params={"name": name, "paragraph": paragraph})

    for name in ("c1", "Anna"):
        assert who(name, 6).json() == {"first_seen": 0, "answer": "Anna finds things."}
    assert who("Bob", 6).json() == {"first_seen": None, "answer": NOT_YET}  # he comes later
    assert who("Anna", 1).status_code == 503  # the file has no note about her in this part
    assert who("found", 6).status_code == 503
    assert "AI model" in who("found", 6).json()["detail"]


def test_saved_questions_need_no_ai(reader):
    assert reader.get("/api/books/1/questions", params={"read": 1}).json() == {"questions": [], "next": 2}
    assert reader.get("/api/books/1/questions", params={"read": 5}).json()["next"] == 9
    assert reader.get("/api/books/7/questions", params={"read": 5}).status_code == 404
    assert reader.post("/api/books/1/ask", json={"question": "Who found it?", "paragraph": 5}).json() == ANSWER
    unknown = reader.post("/api/books/1/ask", json={"question": "What else?", "paragraph": 5})
    assert unknown.status_code == 404 and "beforehand" in unknown.json()["detail"]
    early = reader.post("/api/books/1/ask", json={"question": "Why there?", "paragraph": 5})  # belongs to paragraph 9
    assert early.status_code == 404


def test_one_damaged_book_does_not_hide_the_others(tiny_book_file, tmp_path, start_server):
    book_file.add_book_file(tiny_book_file, tmp_path)
    for number, name in (("2", "book.json"), ("3", "characters.json")):
        shutil.copytree(tmp_path / "1", tmp_path / number)
        (tmp_path / number / name).write_bytes(bytes(100))  # after a power cut
    shutil.copytree(tmp_path / "1", tmp_path / "0004")
    reader = start_server(NO_AI="1", DATA_FOLDER=str(tmp_path))
    assert [book["title"] for book in reader.get("/api/books").json()] == ["Tiny"]
    assert reader.get("/api/books/1").status_code == 200


def test_the_reader_does_not_load_spacy():
    code = "import app, sys; sys.exit('spacy' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], env=os.environ | {"NO_AI": "1"}).returncode == 0


def test_the_full_version_lists_prepared_books(tiny_book):
    (tiny_book / "5").mkdir()  # not prepared yet
    assert search.ready_books() == [1]
