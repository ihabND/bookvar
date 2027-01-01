"""The Windows starter meets computers that nobody has prepared: a taken port, a damaged book file, impatient clicks."""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import zipfile
from contextlib import contextmanager
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import pytest
from conftest import fingerprints

from simplifier import book_file
from windows import start

on_windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows locks files and names in its own way")


@pytest.fixture
def busy_port():
    """Another web server."""
    server = HTTPServer(("127.0.0.1", 0), SimpleHTTPRequestHandler)
    threading.Thread(target=server.serve_forever).start()
    yield server.server_port
    server.shutdown()
    server.server_close()


def test_it_knows_who_uses_the_port(busy_port, start_server, tmp_path):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    assert start.who_answers(port) is None
    assert start.who_answers(busy_port) == "other"
    assert start.who_answers(start_server(NO_AI="1", DATA_FOLDER=str(tmp_path)).base_url.port) == "bookvar"


def test_a_program_that_never_replies_does_not_stop_the_start():
    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        before = time.monotonic()
        assert start.who_answers(silent.getsockname()[1]) == "other"
        assert time.monotonic() - before < 3


def made_at(path, target, made: str):
    """The same book file with another date."""
    with zipfile.ZipFile(path) as old:
        files = {name: old.read(name) for name in old.namelist()}
    files["info.json"] = json.dumps(json.loads(files["info.json"]) | {"made": made}).encode()
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w") as new:
        for name, content in files.items():
            new.writestr(name, content)


def test_included_books_are_added_once(tiny_book_file, tmp_path):
    books, data = tmp_path / "program", tmp_path / "data"
    book, info = data / "1" / "book.json", data / "1" / "info.json"
    made_at(tiny_book_file, books / "Tiny.bookvar", "2027-01-02T10:00:00")
    start.add_included(books, data)
    assert book.exists()

    os.utime(book, (1, 1))
    start.add_included(books, data)
    assert book.stat().st_mtime == 1  # the same version stays untouched

    made_at(tiny_book_file, books / "Tiny.bookvar", "2027-01-01T10:00:00")
    start.add_included(books, data)
    assert book.stat().st_mtime == 1  # the reader's version is newer

    made_at(tiny_book_file, books / "Tiny.bookvar", "2027-01-03T10:00:00")
    start.add_included(books, data)
    assert book.stat().st_mtime != 1
    assert json.loads(info.read_text(encoding="utf-8"))["made"] == "2027-01-03T10:00:00"


def test_one_bad_included_book_does_not_stop_the_others(tiny_book_file, tmp_path):
    books = tmp_path / "program"
    books.mkdir()
    (books / "A.bookvar").write_text("Hello", encoding="utf-8")
    shutil.copy(tiny_book_file, books / "Tiny.bookvar")
    start.add_included(books, tmp_path / "data")
    assert (tmp_path / "data" / "1").exists()


def test_a_damaged_included_book_is_repaired(tiny_book_file, tmp_path):
    data = tmp_path / "data"
    books = tiny_book_file.parent
    start.add_included(books, data)
    good = fingerprints(data)
    for name in ("book.json", "info.json"):
        (data / "1" / name).write_bytes(bytes(100))  # after a power cut
        start.add_included(books, data)
        assert fingerprints(data) == good


def test_a_proxy_does_not_hide_a_running_bookvar(start_server, tmp_path):
    """Offices and schools send the internet through a proxy. Python would ask it for this computer too."""
    port = start_server(NO_AI="1", DATA_FOLDER=str(tmp_path)).base_url.port
    settings = {name: value for name, value in os.environ.items() if name.lower() != "no_proxy"}
    done = subprocess.run([sys.executable, "-c", f"from windows import start; print(start.who_answers({port}))"],
                          env=settings | {"http_proxy": "http://127.0.0.1:9"}, capture_output=True, text=True, timeout=30)
    assert done.stdout.strip() == "bookvar", done.stderr


def test_waiting_for_another_bookvar_has_an_end(monkeypatch):
    monkeypatch.setattr(start, "claim", lambda: False)
    monkeypatch.setattr(start, "who_answers", lambda port: time.sleep(0.3))
    monkeypatch.setattr(start, "PATIENCE", 1)
    before = time.monotonic()
    with pytest.raises(RuntimeError, match="doesn't answer"):
        start.is_running()
    assert time.monotonic() - before < 2


def test_notes_stay_where_they_are(monkeypatch):
    """The browser keeps them for this address in this folder. With another one, all notes would be gone."""
    commands = []
    monkeypatch.setattr(start, "find_edge", lambda: Path("msedge.exe"))
    monkeypatch.setattr(start.subprocess, "Popen", lambda command: commands.append(command))
    start.open_window(start.PORT, wait=False)
    assert "--app=http://127.0.0.1:27182/" in commands[0]
    assert f"--user-data-dir={start.HOME / 'window'}" in commands[0]
    assert start.HOME.name == "Bookvar"


def test_the_server_is_only_for_this_computer_and_stops(tmp_path):
    """127.0.0.2 is this computer too, but only a server that is open to the whole network answers there."""
    code = """
import socket, sys
from windows import start
with socket.socket() as free:
    free.bind(("127.0.0.1", 0))
    port = free.getsockname()[1]
with start.serve(port):
    assert start.who_answers(port) == "bookvar"
    with socket.socket() as other:
        other.settimeout(2)
        sys.exit("open to the network" if other.connect_ex(("127.0.0.2", port)) == 0 else 0)
"""
    done = subprocess.run([sys.executable, "-c", code], env=os.environ | {"NO_AI": "1", "DATA_FOLDER": str(tmp_path)},
                          capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr


@pytest.fixture
def program(tiny_book_file, tmp_path, monkeypatch):
    """Everything around the starter is replaced by a list of what it did."""
    done = []

    @contextmanager
    def serve(port):
        done.append("server starts")
        yield
        done.append("server stops")

    (tmp_path / "program" / "books").mkdir(parents=True)
    shutil.copy(tiny_book_file, tmp_path / "program" / "books")
    monkeypatch.chdir(tmp_path)  # the starter changes the folder and the settings, and this brings them back
    for name in ("NO_AI", "DATA_FOLDER", "DICTIONARY_FOLDER"):
        monkeypatch.setenv(name, "")
    monkeypatch.setattr(start, "PROGRAM", tmp_path / "program")
    monkeypatch.setattr(start, "HOME", tmp_path / "home")
    monkeypatch.setattr(start, "serve", serve)
    monkeypatch.setattr(start, "claim", lambda: True)
    monkeypatch.setattr(start, "who_answers", lambda port: None)
    monkeypatch.setattr(start, "show_message", lambda text: done.append(text))
    monkeypatch.setattr(start, "open_window", lambda port, wait: done.append(f"window, {wait=}"))
    return done


def test_a_start_ends_with_its_window(program, tmp_path):
    assert start.main([]) == 0
    assert program == ["server starts", "window, wait=True", "server stops"]
    assert (tmp_path / "home" / "books" / "1" / "book.json").exists()
    assert os.environ["NO_AI"] == "1"


def test_a_double_click_adds_the_book(program, tiny_book_file, tmp_path):
    (tmp_path / "program" / "books" / "Tiny.bookvar").unlink()
    shutil.copy(tiny_book_file, tmp_path / "my book.bookvar")
    assert start.main(["my book.bookvar"]) == 0
    assert (tmp_path / "home" / "books" / "1" / "book.json").exists()
    assert "window, wait=True" in program


def test_a_bad_book_file_is_explained_and_the_app_still_opens(program, tmp_path):
    (tmp_path / "bad.bookvar").write_text("Hello", encoding="utf-8")
    assert start.main(["bad.bookvar"]) == 0
    assert program == [book_file.DAMAGED, "server starts", "window, wait=True", "server stops"]


def test_a_book_that_cannot_be_saved_is_explained_too(program, tiny_book_file, monkeypatch):
    def full(path, data):
        raise OSError("No space left on device")

    monkeypatch.setattr(start, "add_included", lambda books, data: None)
    monkeypatch.setattr(start, "add_book_file", full)
    assert start.main([str(tiny_book_file)]) == 0
    assert "could not be saved" in program[0] and "window, wait=True" in program


def test_another_program_on_the_port(program, monkeypatch):
    monkeypatch.setattr(start, "who_answers", lambda port: "other")
    assert start.main([]) == 1
    assert len(program) == 1 and "another program" in program[0]


def test_a_second_start_only_opens_a_window(program, monkeypatch):
    monkeypatch.setattr(start, "claim", lambda: False)
    monkeypatch.setattr(start, "who_answers", lambda port: "bookvar")
    assert start.main([]) == 0
    assert program == ["window, wait=False"]


def test_an_impatient_second_start_waits_for_the_first(program, monkeypatch):
    replies = iter([None, None, "bookvar"])  # the first one is still loading
    monkeypatch.setattr(start, "claim", lambda: False)
    monkeypatch.setattr(start, "who_answers", lambda port: next(replies))
    assert start.main([]) == 0
    assert program == ["window, wait=False"]


def test_a_start_right_after_closing_becomes_the_new_app(program, monkeypatch):
    claims = iter([False, True])  # the old one is still stopping
    monkeypatch.setattr(start, "claim", lambda: next(claims))
    assert start.main([]) == 0
    assert program == ["server starts", "window, wait=True", "server stops"]


@on_windows
def test_a_window_from_an_earlier_start_keeps_the_app_running(tmp_path):
    """Then the new Edge process only passes the address on and ends at once."""
    lock = (tmp_path / "lockfile").open("w")
    threading.Timer(0.6, lock.close).start()
    before = time.monotonic()
    start.wait_until_closed(tmp_path)
    assert 0.5 < time.monotonic() - before < 3


def test_a_lock_that_a_power_cut_has_left_is_ignored(tmp_path):
    (tmp_path / "lockfile").touch()
    start.wait_until_closed(tmp_path)


@on_windows
def test_only_one_start_can_claim_to_run(monkeypatch):
    monkeypatch.setattr(start, "RUNNING", f"BookvarTest{os.getpid()}")
    assert start.claim()
    assert not start.claim()


def test_the_window_has_its_own_profile_and_no_first_questions(tmp_path):
    command = start.window_command(tmp_path / "msedge.exe", 27182, tmp_path / "window")
    assert command[:3] == [str(tmp_path / "msedge.exe"), "--app=http://127.0.0.1:27182/", f"--user-data-dir={tmp_path / 'window'}"]
    assert "--no-first-run" in command
