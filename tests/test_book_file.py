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


def rare_compression(path: Path) -> Path:
    """Of all kinds only the usual one is unpacked in small steps. With the others, 20 KB can fill the whole memory."""
    bad = path.with_name("bad.bookvar")
    with zipfile.ZipFile(path) as good, zipfile.ZipFile(bad, "w", zipfile.ZIP_BZIP2) as book:
        for name in good.namelist():
            book.writestr(name, good.read(name))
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
    (rare_compression, "damaged"),
    (changed(lambda files: files.pop("notes.json")), "damaged"),
    (changed(lambda files: files.pop("info.json")), "damaged"),
    (changed(lambda files: files.update({"../evil.py": b"print()"})), "damaged"),
    (changed(lambda files: files.update({"run.exe": b"MZ"})), "damaged"),
    (changed(lambda files: files.update({"notes.json": b"not json"})), "damaged"),
    (changed(lambda files: files.update({"notes.json": b" " * 50_000_001})), "too large"),
    (with_json("info.json", lambda info: info.update(format=3)), "newest Bookvar"),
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


def test_the_folder_has_the_number_that_was_checked(tiny_book_file, tmp_path):
    """One folder with a strange name would stop the whole library."""
    odd = with_json("info.json", lambda info: info.update(id="0001"))(tiny_book_file)
    assert book_file.add_book_file(odd, tmp_path) == 1
    assert [p.name for p in tmp_path.iterdir()] == ["1"]


def test_an_older_file_does_not_replace_the_book(tiny_book_file, tmp_path):
    book_file.add_book_file(tiny_book_file, tmp_path)
    before = fingerprints(tmp_path)
    older = with_json("info.json", lambda info: info.update(made="2026-01-01T10:00:00"))(tiny_book_file)
    assert book_file.add_book_file(older, tmp_path) == 1
    assert fingerprints(tmp_path) == before


def test_another_book_with_the_same_number_is_refused(tiny_book_file, tmp_path):
    """Otherwise a book would disappear, and its notes would belong to the other one."""
    book_file.add_book_file(tiny_book_file, tmp_path)
    before = fingerprints(tmp_path)
    other = with_json("info.json", lambda info: info.update(title="Huge", made="2028-01-01T10:00:00"))(tiny_book_file)
    with pytest.raises(book_file.BadBookFile, match="“Tiny”"):
        book_file.add_book_file(other, tmp_path)
    assert fingerprints(tmp_path) == before
    book_file.add_book_file(other, tmp_path, included=True)  # an update may correct a title
    assert book_file.read_added(tmp_path / "1").title == "Huge"


def test_a_damaged_book_is_replaced_by_any_good_file(tiny_book_file, tmp_path):
    book_file.add_book_file(tiny_book_file, tmp_path)
    assert book_file.read_added(tmp_path / "1").title == "Tiny"
    (tmp_path / "1" / "characters.json").write_bytes(bytes(100))  # after a power cut
    assert book_file.read_added(tmp_path / "1") is None
    older = with_json("info.json", lambda info: info.update(made="2026-01-01T10:00:00"))(tiny_book_file)
    book_file.add_book_file(older, tmp_path)
    assert book_file.read_added(tmp_path / "1").made == "2026-01-01T10:00:00"


def test_the_old_book_comes_back_if_the_new_one_cannot_take_its_place(tiny_book_file, tmp_path, monkeypatch):
    """A virus scanner can hold the new files for a moment."""
    book_file.add_book_file(tiny_book_file, tmp_path)
    before, rename = fingerprints(tmp_path / "1"), Path.rename

    def locked(path, target):
        if path.suffix == ".new":
            raise PermissionError("in use")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", locked)
    monkeypatch.setattr(book_file, "PATIENCE", 0.1)
    with pytest.raises(OSError):
        book_file.add_book_file(tiny_book_file, tmp_path)
    assert fingerprints(tmp_path / "1") == before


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


def test_saved_answers_are_found(added_book):
    assert saved.answer("1", "Who found it?", 5) == {"answer": "Anna found it.",
                                                  "quotes": [{"paragraph": 2, "text": "I found word2 there."}]}
    assert saved.answer("1", "Who found it?", 4) is None  # too early
    assert saved.answer("1", "What else?", 11) is None
