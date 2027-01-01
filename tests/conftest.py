import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import numpy as np
import pytest

from simplifier import book_file, llm, search

ANSWER = {"answer": "Anna found it.", "quotes": [{"paragraph": 2, "text": "I found word2 there."}]}
QUESTIONS = [{"paragraph": 2, "question": "Where was it?"} | ANSWER, {"paragraph": 5, "question": "Who found it?"} | ANSWER,
             {"paragraph": 9, "question": "Why there?"} | ANSWER]


def fingerprints(folder: Path) -> dict:
    return {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.rglob("*") if path.is_file()}


def write_tiny_book(data: Path) -> None:
    """Three chapters of four paragraphs. Paragraph 7 contains "word7", the summary of chapter 2 "summary2"."""
    paragraphs = [{"original": ["Anna said:", f"“I found word{n} there.”"]} for n in range(12)]
    paragraphs[11]["original"].append("Then Bob came in.")
    for p in paragraphs:
        p |= {"short": p["original"], "words": {}, "speaker": None, "marks": {
            v: [[0, 0, 4, "c1", "name"]] for v in ("original", "short")}}
    chapters = [{"title": f"Chapter {n}", "parts": [[4 * n - 4, 4 * n - 1]], "summary": f"This is summary{n}."}
                for n in (1, 2, 3)]
    book = {"id": "1", "title": "Tiny", "author": "Nobody", "chapters": chapters, "paragraphs": paragraphs,
            "vocabulary": {"words": []}}
    people = [{"id": "c1", "name": "Anna", "full_name": "Anna", "forms": ["Anna"], "gender": "f"},
              {"id": "c2", "name": "Bob", "full_name": "Bob", "forms": ["Bob"], "gender": "m"}]
    (data / "1").mkdir(parents=True)
    (data / "1" / "book.json").write_text(json.dumps(book), encoding="utf-8")
    (data / "1" / "characters.json").write_text(json.dumps(people), encoding="utf-8")
    np.save(data / "1" / "vectors.npy", np.ones((3, 2)))


@pytest.fixture
def tiny_book(tmp_path, monkeypatch):
    write_tiny_book(tmp_path)
    monkeypatch.setattr(search, "DATA", tmp_path)
    monkeypatch.setattr(llm, "embed", lambda texts: np.ones((len(texts), 2)))
    search.load_book.cache_clear()
    search.load_index.cache_clear()
    yield tmp_path
    search.load_book.cache_clear()
    search.load_index.cache_clear()


@pytest.fixture
def tiny_book_file(tmp_path_factory) -> Path:
    """The tiny book with one note, about Anna in the second chapter, and three questions."""
    folder = tmp_path_factory.mktemp("made")
    write_tiny_book(folder)
    (folder / "1" / "notes.json").write_text(json.dumps({"c1": {"4": "Anna finds things."}}), encoding="utf-8")
    (folder / "1" / "questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    info = {"format": 1, "id": 1, "title": "Tiny", "author": "Nobody", "made": "2027-01-01T10:00:00"}
    return book_file.write_book_file(info, folder / "1", folder)


@pytest.fixture
def start_server():
    """Starts the real server with these settings on a free port. Ollama is out of reach."""
    servers, clients = [], []

    def start(host: str = "127.0.0.1", **settings: str) -> httpx.Client:
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        command = [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--log-level", "warning"]
        servers.append(subprocess.Popen(command, env=os.environ | {"OLLAMA_HOST": "127.0.0.1:9"} | settings))
        client = httpx.Client(base_url=f"http://127.0.0.1:{port}", headers={"Host": host}, timeout=10)
        clients.append(client)
        for _ in range(100):
            try:
                client.get("/api/settings")
                break
            except httpx.TransportError:
                time.sleep(0.1)
        return client

    yield start
    for client in clients:
        client.close()
    for server in servers:
        server.terminate()
        server.wait()
