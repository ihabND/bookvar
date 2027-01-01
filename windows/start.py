"""Starts Bookvar on Windows in its own window, and stops it when the window closes. Nothing here uses the internet.

start.py                 opens the library
start.py "my.bookvar"    adds a book first. Windows calls this for a double-click on a book file
start.py --check         tries everything once without a window, for the tests of the installer
"""
import ctypes
import json
import logging
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
import zipfile
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode

from simplifier.book_file import BadBookFile, add_book_file, read_added, read_book_file

PORT = 27182  # always the same, because the browser connects a reader's notes with this address
PROGRAM = Path(__file__).resolve().parent
HOME = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Bookvar"  # the reader's own folder
RUNNING = "BookvarRunning"  # the installer looks for this name too
TAKEN = ("Bookvar can't start, because another program uses its place (port 27182). "
         "Restart the computer and try again.")
PATIENCE = 20  # seconds, for another Bookvar that starts or stops
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # offices have a proxy, which can't reach this computer


def show_message(text: str) -> None:
    """Waits until the reader clicks OK."""
    logging.info("Message: %s", text)
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, text, "Bookvar", 0x40 | 0x10000)  # an information sign, in front
    else:
        print(text)


# ---------- Only one Bookvar at a time ----------

def claim() -> bool:
    """False if another Bookvar is running, starting or stopping. Windows forgets the claim when the program ends."""
    if sys.platform != "win32":
        return True
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, RUNNING)
    if ctypes.get_last_error() != 183:  # 183: it exists already
        return True
    kernel.CloseHandle(ctypes.c_void_p(mutex))
    return False


def who_answers(port: int) -> Literal["bookvar", "other", None]:
    """Who uses this port? None if it is free."""
    with socket.socket() as place:
        try:
            place.bind(("127.0.0.1", port))
            return None
        except OSError:
            pass
    try:
        return "bookvar" if ask(port, "settings", timeout=2)["app"] == "Bookvar" else "other"
    except (OSError, ValueError, KeyError, TypeError):
        return "other"


def is_running() -> bool:
    """Waits while another Bookvar starts or stops."""
    end = time.monotonic() + PATIENCE
    while time.monotonic() < end:
        if claim():
            return False
        if who_answers(PORT) == "bookvar":
            return True
        time.sleep(0.2)
    raise RuntimeError("Another Bookvar is running but doesn't answer.")


# ---------- Books ----------

def add_included(books: Path, data: Path) -> None:
    """Adds the books that came with the program. A book that the reader has in a newer version stays."""
    for path in sorted(books.glob("*.bookvar")):
        try:
            with zipfile.ZipFile(path) as book:
                info = json.loads(book.read("info.json"))
            existing = read_added(data / str(info["id"]))  # None also if it is damaged
            if existing and existing.made >= info["made"]:
                continue
            add_book_file(path, data, included=True)
        except (BadBookFile, OSError, ValueError, KeyError, zipfile.BadZipFile):
            logging.exception("The included book %s could not be added", path.name)


def add_own(path: Path, data: Path) -> None:
    try:
        add_book_file(path, data)
    except BadBookFile as problem:
        show_message(str(problem))
    except OSError:
        logging.exception("The book %s could not be added", path)
        show_message("This book could not be saved. Is the disk full? Close Bookvar and open the book file again.")


# ---------- The app and its window ----------

@contextmanager
def serve(port: int):
    import uvicorn

    from app import app  # only now, because it reads the settings that main() has made
    # its usual log needs a console, and pythonw.exe has none
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_config=None, access_log=False, timeout_graceful_shutdown=3))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("The server could not start.")
        time.sleep(0.05)
    try:
        yield
    finally:
        server.should_exit = True
        thread.join()


def find_edge() -> Path | None:
    for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        path = Path(os.environ.get(name, "")) / "Microsoft/Edge/Application/msedge.exe"
        if path.is_absolute() and path.exists():
            return path
    return None


def window_command(edge: Path, port: int, profile: Path) -> list[str]:
    """A window without tabs. Its own profile keeps the notes apart from the reader's normal browser."""
    return [str(edge), f"--app=http://127.0.0.1:{port}/", f"--user-data-dir={profile}", "--no-first-run",
            "--no-default-browser-check", "--disable-background-mode", "--disable-sync"]


def wait_until_closed(profile: Path) -> None:
    """A window can be left from an earlier start. Edge locks this file while it uses the profile."""
    while True:
        try:
            (profile / "lockfile").unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.3)


def open_window(port: int, wait: bool) -> None:
    if edge := find_edge():
        window = subprocess.Popen(window_command(edge, port, HOME / "window"))
        if wait:
            window.wait()
            wait_until_closed(HOME / "window")
        return
    webbrowser.open(f"http://127.0.0.1:{port}/")
    if wait:
        show_message("Bookvar is open in your browser. Click OK to stop it.")


# ---------- Trying everything once ----------

def ask(port: int, address: str, body: dict | None = None, timeout: int = 60, **values):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/{address}?{urlencode(values)}",
                                     json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    with DIRECT.open(request, timeout=timeout) as response:
        content = response.read()
        return json.loads(content) if response.headers.get_content_type() == "application/json" else content


def check_book(port: int, path: Path) -> str:
    """One note, all questions and one answer."""
    files = read_book_file(path)
    number, book = json.loads(files["info.json"])["id"], json.loads(files["book.json"])
    person, notes = next(iter(json.loads(files["notes.json"]).items()))
    first, note = next(iter(notes.items()))
    last = next(b for chapter in book["chapters"] for a, b in chapter["parts"] if a == int(first))
    assert ask(port, f"books/{number}/who", name=person, paragraph=last)["answer"] == note
    questions = ask(port, f"books/{number}/questions", read=len(book["paragraphs"]))["questions"]
    assert len(questions) == len(json.loads(files["questions.json"]))
    if questions:
        assert ask(port, f"books/{number}/ask", questions[0])["answer"]
    return f"{path.stem}: a note and {len(questions)} questions"


def check() -> int:
    def say(text: str) -> None:
        logging.info(text)
        print(text.encode("ascii", "replace").decode(), flush=True)

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    with serve(port):
        books = sorted((PROGRAM / "books").glob("*.bookvar"))
        assert books and len(ask(port, "books")) >= len(books)
        for path in books:
            say(check_book(port, path))
        assert ask(port, "define", word="uneasily")["meanings"]
        say("The dictionary works")
        # a new sentence each time, because finished recordings are kept and would hide a broken voice
        sound = ask(port, "speak", text=f"It is {time.strftime('%H %M %S')}, and {os.getpid()} birds sing.", voice="af_heart")
        assert len(sound) > 10_000
        say("The voice works")
    return 0


# ---------- Start ----------

def main(arguments: list[str]) -> int:
    own = [Path(argument).resolve() for argument in arguments if not argument.startswith("--")]
    data = HOME / "books"
    os.chdir(PROGRAM)
    os.environ.update(NO_AI="1", DATA_FOLDER=str(data), DICTIONARY_FOLDER=str(PROGRAM / "dictionary"))
    if "--check" in arguments:
        add_included(PROGRAM / "books", data)
        return check()

    running = is_running()
    if not running and who_answers(PORT):
        show_message(TAKEN)
        return 1
    if not running:
        add_included(PROGRAM / "books", data)
    for path in own:
        add_own(path, data)
    if running:
        open_window(PORT, wait=False)
        return 0
    with serve(PORT):
        open_window(PORT, wait=True)
    return 0


def run(arguments: list[str]) -> int:
    HOME.mkdir(parents=True, exist_ok=True)
    log = RotatingFileHandler(HOME / "bookvar.log", maxBytes=500_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[log])
    try:
        return main(arguments)
    except Exception:
        logging.exception("Bookvar stopped")
        if "--check" not in arguments:
            show_message(f"Bookvar can't start. Restart the computer and try again. Details are in {HOME / 'bookvar.log'}")
        return 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
