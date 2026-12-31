"""The only file that talks to AI models: Ollama on this computer, or Claude Code if you ask for it.

Every answer is stored in data/cache.sqlite, so a restarted run continues where it stopped.
"""
import hashlib
import json
import os
import sqlite3
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from contextvars import ContextVar, copy_context
from inspect import cleandoc, signature
from threading import Lock

import httpx
import numpy as np
import ollama

from simplifier import settings, tracing

MODEL = "qwen3.6:35b"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384}
EMBEDDING_MODEL = "bge-m3"
CACHE = settings.DATA / "cache.sqlite"

CLAUDE_MODEL = "claude-haiku-5-5"  # the fastest Claude
CLAUDE_COMMAND = ["claude", "-p", "--model", CLAUDE_MODEL, "--effort", "low", "--safe-mode", "--strict-mcp-config",
                  "--tools", "", "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
CLAUDE_AT_ONCE = 16
CLAUDE_INPUT = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
use_claude = False  # "prepare.py --claude" turns this on, and the reader if Claude Code is installed
stored_from = (CLAUDE_MODEL, MODEL)  # whose stored answers may be used
offline = settings.DEMO  # only stored answers, no model is called
usage = Counter()  # calls, stored answers, tokens and seconds since the start
usage_lock = Lock()
own_usage = ContextVar("own_usage", default=None)  # the same for one task, while others run at the same time
plan_usage = {}  # how full the limits of the Claude plan are, such as {"five_hour": 0.31}


class NotAvailable(Exception):
    """The model can't be reached. The message tells the admin what to do."""


NO_ANSWER = "The AI gave no answer. Please ask again."
OLLAMA_PROBLEMS = (ConnectionError, httpx.TransportError, ollama.ResponseError)


def ollama_problem(problem: Exception) -> NotAvailable:
    return NotAvailable(f"Ollama did not answer: {problem} Check that it is running and that the model is installed, "
                        "then try again. Finished work is kept.")


@contextmanager
def only(model: str):
    """Uses this model and ignores the stored answers of other models, so that they can be compared."""
    global MODEL, stored_from, use_claude
    before = MODEL, stored_from, use_claude
    MODEL, stored_from, use_claude = model, (model,), model == CLAUDE_MODEL
    try:
        yield
    finally:
        MODEL, stored_from, use_claude = before


def refuse_if_offline() -> None:
    if offline:
        raise NotAvailable("This works in the full version, which runs on your own computer.")


def count(**numbers: float) -> None:
    with usage_lock:
        usage.update(numbers)
        if (own := own_usage.get()) is not None:
            own.update(numbers)


@contextmanager
def counted():
    """Gives a counter with the calls, tokens and seconds of what happens inside."""
    before = own_usage.set(own := Counter())
    try:
        yield own
    finally:
        own_usage.reset(before)


@contextmanager
def nothing_failed():
    """For measuring: a failed call must not look like a refusal or a wrong answer."""
    with counted() as own:
        yield own
    if own["failed"]:
        raise NotAvailable(f"{own['failed']} calls gave no usable answer. Run the same command again. Finished work is kept.")


def count_tokens(read: int | None, written: int | None) -> None:
    read, written = read or 0, written or 0
    count(calls=1, input_tokens=read, output_tokens=written)
    tracing.add(**{"gen_ai.usage.input_tokens": read, "gen_ai.usage.output_tokens": written})


def make_key(model: str, *request) -> str:
    return hashlib.sha256(json.dumps([model, OPTIONS, *request]).encode()).hexdigest()


def open_cache() -> sqlite3.Connection:
    if offline:
        return sqlite3.connect(f"{CACHE.absolute().as_uri()}?mode=ro", uri=True)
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
    for model in stored_from:
        if answer := load(make_key(model, system, user, schema, think)):
            count(stored=1)
            return json.loads(answer)
    return None


def ask(system: str, user: str, schema: dict, think: bool = False, purpose: str = "") -> dict | None:
    """None means the model gave no usable answer. The purpose is only for the trace."""
    with tracing.span(purpose or "question", **{"app.purpose": purpose}) as span:
        answer = cached(system, user, schema, think)
        span.set_attribute("app.stored", answer is not None)
        if answer is not None:
            return answer
        refuse_if_offline()
        model, start = CLAUDE_MODEL if use_claude else MODEL, time.perf_counter()
        span.set_attribute("gen_ai.request.model", model)
        answer = ask_claude(system, user, schema) if use_claude else call_ollama(system, user, schema, think)
        count(seconds=time.perf_counter() - start, failed=answer is None)
        if answer is not None:
            store(make_key(model, system, user, schema, think), json.dumps(answer))
        return answer


def next_step(messages: list[dict], tools: list) -> dict:
    """Lets the model call tools: {"content": str, "calls": [{"name", "arguments"}]}. No calls means it is done."""
    model = CLAUDE_MODEL if use_claude else MODEL
    with tracing.span("next step", **{"app.purpose": "next step", "gen_ai.request.model": model}) as span:
        request = messages, [[tool.__name__, tool.__doc__] for tool in tools]
        stored = next(filter(None, (load(make_key(name, *request)) for name in stored_from)), None)
        span.set_attribute("app.stored", stored is not None)
        if stored:
            count(stored=1)
            return json.loads(stored)
        refuse_if_offline()
        start = time.perf_counter()
        step = claude_step(messages, tools) if use_claude else ollama_step(messages, tools)
        count(seconds=time.perf_counter() - start, failed=step is None)
        if step is None:
            return {"content": "", "calls": []}
        store(make_key(model, *request), json.dumps(step))
        return step


def ollama_step(messages: list[dict], tools: list) -> dict:
    options = {**OPTIONS, "num_predict": 1000}
    if sum(len(message["content"]) for message in messages) > 40000:
        options["num_ctx"] = 32768
    try:
        response = ollama.chat(model=MODEL, messages=messages, tools=tools, think=False, options=options)
    except OLLAMA_PROBLEMS as problem:
        raise ollama_problem(problem) from None
    count_tokens(response.prompt_eval_count, response.eval_count)
    calls = [{"name": call.function.name, "arguments": dict(call.function.arguments)}
             for call in response.message.tool_calls or []]
    return {"content": response.message.content or "", "calls": calls}


def claude_step(messages: list[dict], tools: list) -> dict | None:
    """Claude Code answers one question at a time, so it gets everything so far as text and names the next calls."""
    kinds, options = {str: "string", int: "integer"}, []
    for tool in tools:
        arguments = {name: {"type": kinds[p.annotation]} for name, p in signature(tool).parameters.items()}
        options.append(make_object(name={"const": tool.__name__}, arguments=make_object(**arguments)))
    system = "\n\n".join([messages[0]["content"], "Your tools:", *(f"{t.__name__}: {cleandoc(t.__doc__)}" for t in tools),
                          "Give the calls that you want to make next. An empty list means that you are done."])
    lines = []
    for message in messages[1:]:
        if message["role"] == "tool":
            lines.append(f"{message['tool_name']} showed:\n{message['content']}")
        elif message["role"] == "user":
            lines.append(message["content"])
        for call in message.get("tool_calls", []):
            lines.append(f"You called {call['function']['name']}({json.dumps(call['function']['arguments'], ensure_ascii=False)})")
    answer = ask_claude(system, "\n\n".join(lines), make_object(calls=make_list({"anyOf": options})))
    return answer and {"content": "", "calls": answer["calls"]}


def run_all(label: str, function, items: list) -> list:
    """Calls function for every item: many at once with Claude, one after another with Ollama."""
    results = []
    print(f"{label}: 0 of {len(items)}", end="", flush=True)
    with tracing.span(label), ThreadPoolExecutor(CLAUDE_AT_ONCE if use_claude else 1) as pool:
        contexts = [copy_context() for _ in items]  # so that the calls belong to this span
        for result in pool.map(lambda context, item: context.run(function, item), contexts, items):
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
    except OLLAMA_PROBLEMS as problem:
        raise ollama_problem(problem) from None
    count_tokens(response.prompt_eval_count, response.eval_count)
    answer = read_json(response.message.content)
    if answer is None and think:  # thinking used up the limit
        return call_ollama(system, user, schema, think=False)
    return answer


def ask_claude(system: str, user: str, schema: dict) -> dict | None:
    """Some answers come back empty. The second try usually works."""
    return call_claude(system, user, schema) or call_claude(system, user, schema)


def call_claude(system: str, user: str, schema: dict) -> dict | None:
    """Asks Claude Code, which answers through the admin's own Claude plan and never through a paid API key."""
    command = [*CLAUDE_COMMAND, "--system-prompt", system, "--json-schema", json.dumps(schema)]
    without_keys = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    try:
        run = subprocess.run(command, input=user, capture_output=True, encoding="utf-8", env=without_keys)
    except FileNotFoundError:
        raise NotAvailable("Claude Code is not installed. docs/setup.md explains how. Finished work is kept.") from None

    messages = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
    result = next((m for m in messages if m["type"] == "result"), {"is_error": True, "result": run.stderr.strip()})
    for message in messages:
        limits = message.get("rate_limit_info", {})
        if limits.get("isUsingOverage") or message.get("apiKeySource", "none") != "none":
            raise NotAvailable("Stopped, because Claude would now cost extra money. Finished work is kept.")
        plan_usage.update({name: window["utilization"] for name, window in limits.get("unifiedWindows", {}).items()})

    used = result.get("usage") or {}
    count_tokens(sum(n for name, n in used.items() if name in CLAUDE_INPUT), used.get("output_tokens"))
    text = result.get("result") or ""
    if result["is_error"] and (result.get("api_error_status") or not messages or "login" in text):
        raise NotAvailable(f"Claude stopped: {text} Finished work is kept.")  # limit reached, not signed in, offline
    return result.get("structured_output")  # missing if Claude declined, which can happen with violent scenes


def embed(texts: list[str]) -> np.ndarray:
    """One normalised vector per text. Always from Ollama, because Claude has no embedding model."""
    keys = [make_key(EMBEDDING_MODEL, text) for text in texts]
    vectors = {key: load(key) for key in keys}
    missing = [i for i, key in enumerate(keys) if vectors[key] is None]
    if missing:
        refuse_if_offline()
    for start in range(0, len(missing), 32):
        batch = missing[start:start + 32]
        with tracing.span("embedding", **{"app.purpose": "embedding", "gen_ai.request.model": EMBEDDING_MODEL}):
            try:
                response = ollama.embed(model=EMBEDDING_MODEL, input=[texts[i] for i in batch])
            except OLLAMA_PROBLEMS as problem:
                raise ollama_problem(problem) from None
            count_tokens(response.prompt_eval_count, 0)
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
