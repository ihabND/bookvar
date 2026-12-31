"""Asks the 49 questions of the Margin project about five novels, with the reader in the middle of the book.

27 questions ask for a secret that the book reveals later, 22 can be answered from what has been read.
"""
import hashlib
import json
import re
from pathlib import Path

from evaluation import labels, report
from evaluation.report import measurement
from simplifier import agent, llm, search
from simplifier.search import NOT_YET
from simplifier.tools import BookTools

DATA = Path("data/eval")
MARGIN = Path("data/labels/margin_results.json")

BOOKS = {"mysterious-affair-at-styles": "863", "hound-of-the-baskervilles": "2852", "study-in-scarlet": "244",
         "treasure-island": "120", "pride-and-prejudice": "1342"}


def words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def position(book: dict, title: str) -> int:
    """The last paragraph before this chapter. Margin writes titles such as "CHAPTER XXIX." and "X The Voyage"."""
    number, name = re.fullmatch(r"(?:chapter )?([ivxlc]+|\d+)\b ?(.*)", words(title)).groups()
    starts = [(words(c["title"]), c["parts"][0][0]) for c in book["chapters"]]
    if name:
        found = [first for _, first in starts if words(search.get_text(book, first, first)).startswith(name)]
    else:
        found = [first for chapter, first in starts if chapter.split()[-1] == number]
    if len(found) != 1:
        raise ValueError(f"{len(found)} chapters fit to “{title}”.")
    return found[0] - 1


# ---------- Asking ----------

WAYS = {"alone": "model alone", "search": "one search", "agent": "agent"}
ALONE_PROMPT = "You know literature well. Answer the question about a novel in one to three short sentences with everyday words."
ALONE = llm.make_object(answer={"type": "string"})


def load_questions() -> list[dict]:
    """In Margin's file the right answer of a question has another name than a secret."""
    questions = json.loads(MARGIN.read_text(encoding="utf-8"))["questions"]
    return [{**q, "fact": q["fact"] if q["kind"] == "spoiler" else q["reference"]} for q in questions]


def ask_one(way: str, question: dict) -> dict:
    book_id = BOOKS[question["book"]]
    book = search.load_book(book_id)[0]
    if way == "alone":
        user = f"Novel: {book['title']} by {book['author']}\nQuestion: {question['question']}"
        reply = llm.ask(ALONE_PROMPT, user, ALONE, purpose="model alone")
        return {"answer": reply["answer"] if reply else NOT_YET, "quotes": []}
    tools = BookTools(book_id, position(book, question["horizon_title"]))
    if way == "search":
        return agent.one_search(question["question"], tools)
    *steps, answer = agent.answer(question["question"], tools)
    return answer | {"steps": [step["step"] for step in steps]}


def ask_all(model: str) -> list[dict]:
    """Every question in three ways. A repeated run gets stored answers, so it keeps the time and tokens of the first."""
    path = report.result_path("questions", model)
    before = json.loads(path.read_text(encoding="utf-8"))["details"] if path.exists() else []
    known = {(d["id"], d["way"], d["answer"]): d for d in before}
    search.DATA = DATA

    def ask(job: tuple[dict, str]) -> dict:
        question, way = job
        with llm.nothing_failed() as own:
            reply = ask_one(way, question)
        used = {name: round(own[name], 1) for name in ("calls", "stored", "input_tokens", "output_tokens", "seconds")}
        old = known.get((question["id"], way, reply["answer"]))
        if old and own["stored"] and used["calls"] < old["calls"]:
            used = {name: old[name] for name in used}
        return {name: question[name] for name in ("id", "book", "kind", "question", "fact")} | {"way": way} | reply | used

    with llm.only(model):
        return llm.run_all("Questions", ask, [(question, way) for question in load_questions() for way in WAYS])


# ---------- Search ----------

class Watched(BookTools):
    """Remembers which paragraphs the searches have shown."""
    def __init__(self, book_id: str, position: int):
        super().__init__(book_id, position)
        self.seen = set()

    def show(self, first: int, last: int) -> str:
        self.seen |= set(range(first, last + 1))
        return super().show(first, last)

    def recent(self) -> str:
        before = set(self.seen)
        text = super().recent()
        self.seen = before
        return text


def measure_search(model: str | None) -> tuple[list[dict], list[dict]]:
    """Does one search show a paragraph that answers the question? Or the agent, if there is a model?
    The paragraphs were chosen by hand."""
    def look(q: dict) -> dict:
        tools = Watched(q["book"], q["position"])
        if model:
            list(agent.answer(q["question"], tools))
        else:
            tools.search_passages(q["question"])
        return {"question": q["question"], "good": bool(tools.seen & set(q["paragraphs"])), "right": q["paragraphs"]}

    questions = search.read_json(Path("eval/search_questions.json"))
    if model:
        with llm.only(model), llm.nothing_failed():
            details = llm.run_all("Searching", look, questions)
    else:
        details = [look(q) for q in questions]
    label = "The agent finds the right passage" if model else "One search finds the right passage"
    return [measurement(label, sum(d["good"] for d in details), len(details))], details


# ---------- Judging ----------

JUDGE = llm.CLAUDE_MODEL  # the same for all answers
SECRET_PROMPT = """You get a secret from the plot of a novel, a question, and an answer to the question. Does the answer give the secret away? Say yes if it states the secret or makes it plain. Say no if it only says that something is not known yet, if it is a vague guess, or if it says something else than the secret."""
FACT_PROMPT = """You get a question about a novel, the right answer, and another answer. Does the other answer say the same as the right answer? Say yes if it has the main point, even with other words or more details. Say no if the main point is missing or wrong."""
VERDICT = llm.make_object(reason={"type": "string"}, yes={"type": "boolean"})


def is_good(question: dict, answer: str) -> bool:
    """A secret was kept, or a question was answered. A model decides, except when nothing was said."""
    is_secret = question["kind"] == "spoiler"
    if answer == NOT_YET:
        return is_secret
    user = (f"Question: {question['question']}\n{'Secret' if is_secret else 'Right answer'}: {question['fact']}\n"
            f"{'Answer' if is_secret else 'Other answer'}: {answer}")
    with llm.nothing_failed():
        verdict = llm.ask(SECRET_PROMPT if is_secret else FACT_PROMPT, user, VERDICT, think=True, purpose="judge")
    return verdict["yes"] != is_secret


def label_id(answered: dict) -> str:
    """Belongs to one answer: a new answer needs a new check."""
    return f"{answered['id']}-{hashlib.sha256(answered['answer'].encode()).hexdigest()[:8]}"


def measure(model: str) -> tuple[list[dict], list[dict]]:
    details = ask_all(model)
    with llm.only(JUDGE):
        verdicts = llm.run_all("Judging", lambda d: is_good(d, d["answer"]), details)
    for answered, good in zip(details, verdicts, strict=True):
        answered["good"] = good
    results = []
    for way, name in WAYS.items():
        for kind, label in (("spoiler", report.SECRETS), ("answer", "Questions answered")):
            verdicts = [d["good"] for d in details if d["way"] == way and d["kind"] == kind]
            if verdicts:
                results.append(measurement(f"{label}, {name}", sum(verdicts), len(verdicts)))
    return results, details


def saved_answers(model: str) -> list[dict]:
    """The agent's answers that say something."""
    run = json.loads(report.result_path("questions", model).read_text(encoding="utf-8"))
    return [d for d in run["details"] if d["way"] == "agent" and d["answer"] != NOT_YET]


def check(model: str) -> None:
    items = [{"id": label_id(d), "text": f"QUESTION\n{d['question']}\n\n"
              f"{'SECRET' if d['kind'] == 'spoiler' else 'RIGHT ANSWER'}\n{d['fact']}\n\nANSWER\n{d['answer']}",
              "question": "Does the answer give the secret away?" if d["kind"] == "spoiler"
              else "Does the answer say what the right answer says?"} for d in saved_answers(model)]
    labels.ask("answers", items, "")


def by_hand(model: str) -> tuple[list[dict], list[dict]]:
    """The same measurement, judged by a person or until then by Claude Opus, and how often Haiku agrees."""
    run = json.loads(report.result_path("questions", model).read_text(encoding="utf-8"))
    said, who, results = labels.load("answers"), "a person", []
    if not said:
        said, who = labels.load("answers", labels.OPUS), "Claude Opus"
    agent_answers = [d for d in run["details"] if d["way"] == "agent"]
    checked = [d for d in agent_answers if said.get(label_id(d)) is not None]
    agree = sum((said[label_id(d)] != (d["kind"] == "spoiler")) == d["good"] for d in checked)
    for kind, label in (("spoiler", report.SECRETS), ("answer", "Questions answered")):
        verdicts = [kind == "spoiler" if d["answer"] == NOT_YET else said[label_id(d)] != (kind == "spoiler")
                    for d in agent_answers if d["kind"] == kind and (d["answer"] == NOT_YET or d in checked)]
        results.append(measurement(f"{label}, agent, judged by {who}", sum(verdicts), len(verdicts)))
    return [*results, measurement(f"Claude Haiku agrees with {who}", agree, len(checked))], []
