"""Starts the server as the public demo runs: its own data folder, and no AI model."""
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

import httpx
import numpy as np
import pytest

import make_demo
from simplifier import answers, llm, search
from simplifier.llm import embed
from simplifier.tools import BookTools

ANSWER = {"quotes": [{"paragraph": 2, "text": "I found word2 there."}], "answer": "Anna found it."}
EXAMPLE = {"book": 1, "paragraph": 5, "question": "Who found it?"}
FULL_VERSION = "This works in the full version"


def fingerprints(folder) -> dict:
    return {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.rglob("*") if path.is_file()}


@pytest.fixture
def demo(tiny_book, monkeypatch):
    """Records one note and one answer, then starts the demo with them."""
    monkeypatch.setattr(llm, "CACHE", tiny_book / "cache.sqlite")
    monkeypatch.setattr(llm, "embed", embed)  # the real one, so that its results are stored
    monkeypatch.setattr(llm.ollama, "embed", lambda input, **_: SimpleNamespace(
        embeddings=np.ones((len(input), 2)), prompt_eval_count=1))
    replies = iter([json.dumps(ANSWER), json.dumps({"answer": "Anna finds things."})])
    monkeypatch.setattr(llm.ollama, "chat", lambda **_: SimpleNamespace(
        message=SimpleNamespace(content=next(replies), tool_calls=None), prompt_eval_count=1, eval_count=1))
    answers.answer(EXAMPLE["question"], BookTools("1", EXAMPLE["paragraph"]))
    search.who_is("1", "c1", 7)
    (tiny_book / "examples.json").write_text(json.dumps([EXAMPLE]), encoding="utf-8")

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    settings = {"DEMO": "1", "DATA_FOLDER": str(tiny_book), "ALLOWED_HOSTS": "demo.test", "OLLAMA_HOST": "127.0.0.1:9"}
    command = [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--log-level", "warning"]
    server = subprocess.Popen(command, env=os.environ | settings)
    client = httpx.Client(base_url=f"http://127.0.0.1:{port}", headers={"Host": "demo.test"}, timeout=10)
    try:
        for _ in range(100):
            try:
                client.get("/api/settings")
                break
            except httpx.TransportError:
                time.sleep(0.1)
        yield client
    finally:
        client.close()
        server.terminate()
        server.wait()


def test_the_demo_shows_everything_and_changes_nothing(demo, tiny_book):
    before = fingerprints(tiny_book)
    assert demo.get("/api/settings").json() == {"demo": True, "examples": [EXAMPLE]}
    assert demo.get("/api/books").json()[0]["title"] == "Tiny"

    for method in ("GET", "POST", "PUT", "DELETE"):
        for address in ("/api/admin/books", "/api/admin/books/1", "/admin.html"):
            assert demo.request(method, address).status_code == 404
    assert demo.get("/api/books", headers={"Host": "elsewhere.test"}).status_code == 400

    assert demo.get("/api/books/1/who", params={"name": "c1", "paragraph": 6}).json()["answer"] == "Anna finds things."
    selected = demo.get("/api/books/1/who", params={"name": "found", "paragraph": 6})
    assert selected.status_code == 503 and FULL_VERSION in selected.json()["detail"]

    def ask(question: str) -> httpx.Response:
        return demo.post("/api/books/1/ask", json={"question": question, "paragraph": EXAMPLE["paragraph"]})

    assert ask(EXAMPLE["question"]).json() == ANSWER
    unknown = ask("What else?")
    assert unknown.status_code == 503 and FULL_VERSION in unknown.json()["detail"]
    assert fingerprints(tiny_book) == before


def test_only_free_texts_get_into_the_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(search, "DATA", tmp_path)
    for number, book in (("1000001", {"public": False}), ("1000002", {"public": True}), ("43", {}), ("99", {})):
        (tmp_path / number).mkdir()
        (tmp_path / number / "book.json").write_text(json.dumps(book), encoding="utf-8")
        (tmp_path / number / "vectors.npy").touch()
    assert make_demo.find_books() == ["43", "1000002"]
