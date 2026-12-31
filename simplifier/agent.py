"""Answers questions about a book. The model chooses which tools to use, and every answer needs a real quote."""
import json
import re
from collections.abc import Iterator
from contextvars import copy_context

from simplifier import llm, search, tracing
from simplifier.search import NOT_YET
from simplifier.tools import BookTools

MOST_ROUNDS = 6
STEP_PROMPT = """A reader is in the middle of a novel and asks a question about it. Your task is to find the paragraphs that answer the question. You do not answer it yourself. Every tool shows only what the reader has read so far, and one search is rarely enough. Look at what the tools have shown. If it does not fully answer the question, call another tool: search with other words, look up a person, read the paragraphs around a passage, or read the summary of a chapter. Never use anything you know from elsewhere. Write "done" and call no tool when the paragraphs that answer the question have been shown, or when three different tries have not helped."""
ANSWER_PROMPT = f"""A reader is in the middle of a novel and asks a question about it. First copy one to three short quotes from the paragraphs that answer the question. Copy them word for word, each from one paragraph, with the number of the paragraph. Then answer in one to three short sentences with everyday words. Use only the text below. Never add anything you know from elsewhere. If the text does not answer the question, give no quotes and answer: {NOT_YET}"""
QUOTE = llm.make_object(paragraph={"type": "integer"}, text={"type": "string"})
ANSWER = llm.make_object(quotes=llm.make_list(QUOTE), answer={"type": "string"})


def real_quotes(quotes: list[dict], tools: BookTools) -> list[dict]:
    """The quotes that are in the text read so far, in the book's own spelling and with the right paragraph."""
    found = []
    for quote in quotes:
        words = re.findall(r"\w+", quote["text"])
        if len(words) < 3:
            continue
        pattern = re.compile(r"\b" + r"[\W_]+".join(map(re.escape, words)) + r"\b[.,;:!?…]*", re.I)
        # the paragraph that the model named comes first
        for number in sorted(range(tools.start, tools.position + 1), key=lambda n: n != quote["paragraph"]):
            if match := pattern.search(" ".join(tools.book["paragraphs"][number]["original"])):
                found.append({"paragraph": number, "text": match[0]})
                break
    return found


def final_answer(question: str, texts: list[str], tools: BookTools) -> dict:
    """Asks for the answer and checks it: without a real quote, or with a later person, it is not shown."""
    user = "\n\n".join(texts) + f"\n\nQuestion: {question}"
    reply = llm.ask(ANSWER_PROMPT, user, ANSWER, purpose="answer")
    if not reply:
        raise llm.NotAvailable(llm.NO_ANSWER)
    quotes = real_quotes(reply["quotes"], tools)
    if not quotes or search.names_too_early(reply["answer"], tools.characters, tools.read_so_far):
        return {"answer": NOT_YET, "quotes": []}
    return {"answer": reply["answer"], "quotes": quotes}


def one_search(question: str, tools: BookTools) -> dict:
    """The simple way, to compare with: search once, then answer."""
    return final_answer(question, [tools.search_passages(question), tools.recent()], tools)


def describe(name: str, arguments: dict, tools: BookTools) -> str:
    """What the reader sees. The model's own words are left out, because they could give away a later part."""
    if name == "find_person":
        person = str(arguments["name"])
        return f"Looking up {person}" if search.mentions(tools.read_so_far, [person]) else "Looking up a name"
    if name == "read_paragraphs":
        return "Reading around a passage"
    return "Reading the summary of a chapter" if name == "chapter_summary" else "Searching what you have read"


def call_tool(name: str, arguments: dict, tools: BookTools) -> tuple[str, str]:
    """(what the tool shows, what the reader sees). A wrong call gets a text that helps the model."""
    tool = {t.__name__: t for t in tools.all()}.get(name)
    if tool is None:
        return f"There is no tool called {name}.", ""
    with tracing.span(name, **{"app.arguments": json.dumps(arguments, ensure_ascii=False)}):
        try:
            return tool(**arguments), describe(name, arguments, tools)
        except (TypeError, ValueError) as problem:
            return f"This call did not work: {problem}", ""


def look_and_answer(question: str, tools: BookTools) -> Iterator[dict]:
    with tracing.span("ask the book"):
        tools.only_new = True
        recent = f"The last paragraphs the reader has read:\n{tools.recent()}"
        texts = [recent]
        messages = [{"role": "system", "content": STEP_PROMPT},
                    {"role": "user", "content": f"{recent}\n\nQuestion: {question}"}]
        # The first search is always the question itself. Without it, the model often stopped before it had looked.
        step = {"content": "", "calls": [{"name": "search_passages", "arguments": {"query": question}}]}
        for remaining in reversed(range(MOST_ROUNDS + 1)):
            calls = [{"function": call} for call in step["calls"]]
            messages.append({"role": "assistant", "content": step["content"], "tool_calls": calls})
            for call in step["calls"]:
                text, shown = call_tool(call["name"], call["arguments"], tools)
                messages.append({"role": "tool", "tool_name": call["name"], "content": text})
                if shown:
                    texts.append(text)
                    yield {"step": shown}
            step = llm.next_step(messages, tools.all()) if remaining else {"calls": []}
            if not step["calls"]:
                break
        yield {"step": "Writing the answer"}
        yield final_answer(question, list(dict.fromkeys(texts)), tools)


def answer(question: str, tools: BookTools) -> Iterator[dict]:
    """Gives {"step": ...} while it works, and at the end {"answer": ..., "quotes": [...]}."""
    # The web server runs each step in another thread. One context keeps them together in the trace.
    context, events = copy_context(), look_and_answer(question, tools)
    try:
        while event := context.run(next, events, None):
            yield event
    finally:
        context.run(events.close)
