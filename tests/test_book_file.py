"""Book files come from the internet or from other people, so a bad one must never get in or break a book."""
import json
import zipfile
from pathlib import Path

import pytest
from conftest import fingerprints

from simplifier import book_file, saved, search


def changed(change):
    """A damaged copy of a book file. change gets its files as {name: bytes} and may alter them."""
    def damage(path: Path) -> Path:
        with zipfile.ZipFile(path) as book:
            files = {name: book.read(name) for name in book.namelist()}
        change(files)
        bad = path.with_name("bad.bookvar")
        with zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as book:
            for name, content in files.items():
                book.writestr(name, content)
        return bad
    return damage


def with_json(name: str, change):
    def alter(files: dict) -> None:
        content = json.loads(files[name])
        change(content)
        files[name] = json.dumps(content).encode()
    return changed(alter)


def cut_in_half(path: Path) -> Path:
    bad = path.with_name("bad.bookvar")
    bad.write_bytes(path.read_bytes()[:path.stat().st_size // 2])
    return bad


def one_wrong_byte(path: Path) -> Path:
    content = bytearray(path.read_bytes())
    content[len(content) // 3] ^= 255
    bad = path.with_name("bad.bookvar")
    bad.write_bytes(content)
    return bad


def not_a_zip(path: Path) -> Path:
    bad = path.with_name("bad.bookvar")
    bad.write_text("Hello", encoding="utf-8")
    return bad


def missing(path: Path) -> Path:
    return path.with_name("not there.bookvar")


def test_a_book_file_brings_everything(tiny_book_file, tmp_path):
    assert tiny_book_file.name == "Tiny.bookvar"
    assert book_file.add_book_file(tiny_book_file, tmp_path) == 1
    assert {p.name for p in (tmp_path / "1").iterdir()} == book_file.NAMES
    assert [p.name for p in tmp_path.iterdir()] == ["1"]


@pytest.mark.parametrize("damage, message", [
    (cut_in_half, "damaged"),
    (one_wrong_byte, "damaged"),
    (not_a_zip, "damaged"),
    (missing, "damaged"),
    (changed(lambda files: files.pop("notes.json")), "damaged"),
    (changed(lambda files: files.pop("info.json")), "damaged"),
    (changed(lambda files: files.update({"../evil.py": b"print()"})), "damaged"),
    (changed(lambda files: files.update({"run.exe": b"MZ"})), "damaged"),
    (changed(lambda files: files.update({"notes.json": b"not json"})), "damaged"),
    (changed(lambda files: files.update({"notes.json": b" " * 50_000_001})), "too large"),
    (with_json("info.json", lambda info: info.update(format=2)), "newest Bookvar"),
    (with_json("info.json", lambda info: info.update(id="../../x")), "damaged"),
    (with_json("info.json", lambda info: info.update(id=-1)), "damaged"),
    (with_json("book.json", lambda book: book.update(id="2")), "damaged"),
    (with_json("book.json", lambda book: book["chapters"][2].update(parts=[[8, 99]])), "damaged"),
    (with_json("questions.json", lambda questions: questions[0].update(paragraph=99)), "damaged"),
])
def test_a_bad_file_changes_nothing(tiny_book_file, tmp_path, damage, message):
    book_file.add_book_file(tiny_book_file, tmp_path)
    before = fingerprints(tmp_path)
    with pytest.raises(book_file.BadBookFile, match=message):
        book_file.add_book_file(damage(tiny_book_file), tmp_path)
    assert fingerprints(tmp_path) == before


def test_a_newer_file_replaces_the_book(tiny_book_file, tmp_path):
    book_file.add_book_file(tiny_book_file, tmp_path)
    (tmp_path / "1" / "left over.txt").touch()
    better = with_json("notes.json", lambda notes: notes["c1"].update({"4": "Anna is a child."}))(tiny_book_file)
    book_file.add_book_file(better, tmp_path)
    assert {p.name for p in (tmp_path / "1").iterdir()} == book_file.NAMES
    assert "a child" in (tmp_path / "1" / "notes.json").read_text(encoding="utf-8")


def test_a_title_can_contain_any_character(tiny_book_file, tmp_path):
    info = {"format": 1, "id": 1, "title": 'Who? "He": a/b\\c ', "author": "", "made": ""}
    book_file.add_book_file(tiny_book_file, tmp_path)
    assert book_file.write_book_file(info, tmp_path / "1", tmp_path).name == "Who He abc.bookvar"


@pytest.fixture
def added_book(tiny_book_file, tmp_path, monkeypatch):
    book_file.add_book_file(tiny_book_file, tmp_path)
    monkeypatch.setattr(search, "DATA", tmp_path)


def test_questions_wait_for_the_reader(added_book):
    assert saved.questions("1", 1) == {"questions": [], "next": 2}
    assert [q["paragraph"] for q in saved.questions("1", 5)["questions"]] == [5, 2]  # the newest first
    assert saved.questions("1", 5)["next"] == 9
    assert [q["paragraph"] for q in saved.questions("1", None)["questions"]] == [9, 5, 2]  # the demo shows all three
    assert saved.questions("1", None)["next"] is None
    assert saved.questions("1", 5)["questions"][0] == {"paragraph": 5, "question": "Who found it?"}  # without the answer


def test_saved_notes_and_answers_are_found(added_book):
    assert saved.note("1", "c1", 4) == "Anna finds things."
    assert saved.note("1", "c1", 0) is None
    assert saved.note("1", "c2", 4) is None
    assert saved.answer("1", "Who found it?") == {"answer": "Anna found it.",
                                                  "quotes": [{"paragraph": 2, "text": "I found word2 there."}]}
    assert saved.answer("1", "What else?") is None
