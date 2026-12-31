"""The only file that talks to AI models: Ollama on this computer, or Claude if you ask for it.

Every answer is stored in data/cache.sqlite, so a restarted run continues where it stopped.
"""
import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import anthropic
import numpy as np
import ollama

MODEL = "qwen3.6:35b"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384}
EMBEDDING_MODEL = "bge-m3"
CACHE = Path("data/cache.sqlite")

CLAUDE_MODEL = "claude-haiku-5-5"  # the fastest and cheapest Claude
CLAUDE_DOLLARS = (0.10, 0.50)  # for a million tokens read and written
CLAUDE_AT_ONCE = 50
use_claude = False  # "prepare.py --claude" turns this on, because Claude costs money
claude_tokens = []  # (read, written) for every call


class NotAvailable(Exception):
    """The model can't be reached. The message tells the admin what to do."""


def make_key(model: str, *request) -> str:
    return hashlib.sha256(json.dumps([model, OPTIONS, *request]).encode()).hexdigest()


def open_cache() -> sqlite3.Connection:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(CACHE, timeout=60)
    database.execute("CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, answer)")
    return database


def load(key: str):
    with closing(open_cache()) as database:
        row = database.execute("SELECT answer FROM answers WHERE key = ?", (key,)).fetchone()
    return row and row[0]


def store(key: str, answer) -> None:
    with closing(open_cache()) as database, database:
        database.execute("INSERT OR REPLACE INTO answers VALUES (?, ?)", (key, answer))


def cached(system: str, user: str, schema: dict, think: bool = False) -> dict | None:
    """A stored answer from either model. Never calls a model."""
    for model in (CLAUDE_MODEL, MODEL):
        if answer := load(make_key(model, system, user, schema, think)):
            return json.loads(answer)
    return None


def ask(system: str, user: str, schema: dict, think: bool = False) -> dict | None:
    """None means the model gave no usable answer."""
    answer = cached(system, user, schema, think)
    if answer is None:
        answer = call_claude(system, user, schema) if use_claude else call_ollama(system, user, schema, think)
        if answer is not None:
            model = CLAUDE_MODEL if use_claude else MODEL
            store(make_key(model, system, user, schema, think), json.dumps(answer))
    return answer


def run_all(label: str, function, items: list) -> list:
    """Calls function for every item: many at once with Claude, one after another with Ollama."""
    results = []
    with ThreadPoolExecutor(CLAUDE_AT_ONCE if use_claude else 1) as pool:
        for result in pool.map(function, items):
            results.append(result)
            print(f"\r{label}: {len(results)} of {len(items)}", end="", flush=True)
    print()
    return results


def read_json(text: str) -> dict | None:
    try:
        return json.loads(text)
    except ValueError:  # empty or cut off
        return None


def call_ollama(system: str, user: str, schema: dict, think: bool) -> dict | None:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    options = {**OPTIONS, "num_predict": 10000 if think else 3000}
    if len(user) > 20000:  # the character list and long chapters
        options |= {"num_ctx": 32768, "num_predict": 16000}
    try:
        response = ollama.chat(model=MODEL, messages=messages, format=schema, think=think, options=options)
    except ConnectionError:
        raise NotAvailable("Ollama is not running. Start it and run the same command again. "
                           "Finished work is kept.") from None
    answer = read_json(response.message.content)
    if answer is None and think:  # thinking used up the limit
        return call_ollama(system, user, schema, think=False)
    return answer


@lru_cache
def claude_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(max_retries=8)


def call_claude(system: str, user: str, schema: dict) -> dict | None:
    try:
        response = claude_client().messages.create(
            model=CLAUDE_MODEL,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},  # low is fastest
        )
    except (TypeError, anthropic.AuthenticationError) as error:
        if isinstance(error, TypeError) and "authentication" not in str(error):
            raise
        raise NotAvailable("Claude is not signed in. The README explains how. "
                           "Finished work is kept.") from None
    except anthropic.APIError as error:
        raise NotAvailable(f"Claude stopped: {error.message} Finished work is kept.") from None

    claude_tokens.append((response.usage.input_tokens, response.usage.output_tokens))
    if response.stop_reason != "end_turn":  # cut off, or declined, which can happen with violent scenes
        return None
    texts = [block.text for block in response.content if block.type == "text"]
    return read_json(texts[-1]) if texts else None


def claude_cost() -> str:
    read, written = (sum(tokens) for tokens in zip(*claude_tokens))
    dollars = (read * CLAUDE_DOLLARS[0] + written * CLAUDE_DOLLARS[1]) / 1e6
    return f"Claude answered {len(claude_tokens)} questions for about ${dollars:.2f}."


def embed(texts: list[str]) -> np.ndarray:
    """One normalised vector per text. Always from Ollama, because Claude has no embedding model."""
    keys = [make_key(EMBEDDING_MODEL, text) for text in texts]
    vectors = {key: load(key) for key in keys}
    missing = [i for i, key in enumerate(keys) if vectors[key] is None]
    for start in range(0, len(missing), 32):
        batch = missing[start:start + 32]
        try:
            response = ollama.embed(model=EMBEDDING_MODEL, input=[texts[i] for i in batch])
        except ConnectionError:
            raise NotAvailable("Ollama is not running. It is needed for the search, even with Claude. "
                               "Start it and run the same command again. Finished work is kept.") from None
        for i, vector in zip(batch, response.embeddings):
            vectors[keys[i]] = np.array(vector, dtype=np.float32).tobytes()
            store(keys[i], vectors[keys[i]])
    result = np.array([np.frombuffer(vectors[key], dtype=np.float32) for key in keys])
    return result / np.linalg.norm(result, axis=1, keepdims=True)


def make_object(**properties) -> dict:
    """A JSON schema for an object in which every field is required."""
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def make_list(item: dict) -> dict:
    return {"type": "array", "items": item}


def choices(options: list[list[str]]) -> dict:
    """A schema with the keys "1", "2" and so on, each limited to its own list."""
    return make_object(**{str(n): {"type": "string", "enum": allowed} for n, allowed in enumerate(options, 1)})
