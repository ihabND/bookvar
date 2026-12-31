from time import sleep
from unittest.mock import Mock

import pytest

from evaluation import labels, meaning, questions, report
from evaluation.meaning import break_sentences
from evaluation.report import interval, percent, show_range
from simplifier import llm
from simplifier.search import NOT_YET


def test_interval_is_honest_about_small_samples():
    low, high = interval(76, 78)
    assert (round(low, 2), round(high, 2)) == (0.91, 0.99)


def test_a_share_is_never_rounded_to_all_or_nothing():
    assert [percent(*p) for p in ((1043, 1046), (1, 1000), (5, 5), (0, 27), (76, 78))] == [
        "over 99%", "under 1%", "100%", "0%", "97%"]
    assert [show_range(*p) for p in ((1046, 1046), (77, 78), (0, 5000))] == ["99% to 100%", "93% to 99%", "0% to 1%"]


def test_only_one_model_is_used(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm, "call_ollama", lambda *a: {"from": llm.MODEL})
    monkeypatch.setattr(llm, "call_claude", lambda *a: {"from": "claude"})
    monkeypatch.setattr(llm, "use_claude", True)
    llm.ask("s", "u", {})
    with llm.only("qwen3:8b"):
        assert llm.ask("s", "u", {}) == {"from": "qwen3:8b"}
    assert llm.ask("s", "u", {}) == {"from": "claude"}
    monkeypatch.setattr(llm, "use_claude", False)
    with llm.only(llm.CLAUDE_MODEL):
        assert llm.ask("s", "another question", {}) == {"from": "claude"}


def test_sentences_are_broken_on_purpose():
    people = [{"id": "c1", "forms": ["Luzhin", "Pyotr Petrovitch"]}, {"id": "c2", "forms": ["Sonia"]}]
    assert ("lost not", ["He did go home."]) in break_sentences(["He did not go home."], people)
    assert ("swapped people", ["Sonia gave Pyotr Petrovitch a letter."]) in break_sentences(
        ["Pyotr Petrovitch gave Sonia a letter."], people)
    for unchanged in ("It rained.", "Pyotr Petrovitch is Luzhin.", "They saw Luzhin and Sonia.",
                      "Luzhin saw Sonia Marmeladov.", "Not only that, he came not only once."):
        assert break_sentences([unchanged], people) == []


def test_the_check_can_be_stopped_and_continued(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(labels, "PATH", tmp_path / "labels.jsonl")
    items = [{"id": "a", "text": "first"}, {"id": "b", "text": "second"}]
    replies = iter(["maybe", "y", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    labels.ask("meaning", items, "Same meaning?")
    assert labels.load("meaning") == {"a": True}
    replies = iter(["n"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    labels.ask("meaning", items, "Same meaning?")
    assert labels.load("meaning") == {"a": True, "b": False}


def test_both_kinds_of_questions_have_a_fact(tmp_path, monkeypatch):
    monkeypatch.setattr(questions, "MARGIN", tmp_path / "margin.json")
    questions.MARGIN.write_text('{"questions": [{"kind": "spoiler", "fact": "secret"}, {"kind": "answer", "reference": "right"}]}')
    assert [q["fact"] for q in questions.load_questions()] == ["secret", "right"]


def test_claude_can_choose_the_next_tool(tmp_path, monkeypatch):
    def search_passages(query: str) -> str:
        """Finds passages."""
    def read_paragraphs(first: int, last: int) -> str:
        """Reads paragraphs."""
    asked = []
    def call_claude(system, user, schema):
        asked.append((system, user, schema))
        llm.count_tokens(100, 10)
        return {"calls": [{"name": "read_paragraphs", "arguments": {"first": 3, "last": 5}}]}
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm, "call_claude", call_claude)
    monkeypatch.setattr(llm.ollama, "chat", Mock(side_effect=AssertionError("Ollama was called")))
    messages = [{"role": "system", "content": "Find it."}, {"role": "user", "content": "Question: Who?"},
                {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "search_passages", "arguments": {"query": "who"}}}]},
                {"role": "tool", "tool_name": "search_passages", "content": "[3] It was Sonia."}]
    with llm.only(llm.CLAUDE_MODEL):
        for _ in range(2):  # the second time from the stored answers
            step = llm.next_step(messages, [search_passages, read_paragraphs])
            assert step == {"content": "", "calls": [{"name": "read_paragraphs", "arguments": {"first": 3, "last": 5}}]}
    (system, user, schema), = asked
    assert "Find it." in system and "Reads paragraphs." in system
    assert user.index("Who?") < user.index('search_passages({"query": "who"})') < user.index("[3] It was Sonia.")
    first = schema["properties"]["calls"]["items"]["anyOf"][1]
    assert first["properties"]["name"] == {"const": "read_paragraphs"}
    assert first["properties"]["arguments"]["properties"] == {"first": {"type": "integer"}, "last": {"type": "integer"}}


def test_a_failed_call_is_repeated_and_never_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    replies = iter([None, {"calls": []}, None, None])
    monkeypatch.setattr(llm, "call_claude", lambda *a: next(replies))
    stored = Mock()
    monkeypatch.setattr(llm, "store", stored)
    with llm.only(llm.CLAUDE_MODEL), llm.counted() as own:
        llm.next_step([{"role": "system", "content": "s"}], [])
        assert (stored.call_count, own["failed"]) == (1, 0)
        assert llm.next_step([{"role": "system", "content": "t"}], [])["calls"] == []
        assert (stored.call_count, own["failed"]) == (1, 1)

    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.count(failed=1))
    question = {"id": "q", "book": "treasure-island", "kind": "spoiler", "question": "Who?", "fact": "f"}
    with pytest.raises(llm.NotAvailable):
        questions.is_good(question, "It was Silver.")
    monkeypatch.setattr(questions, "load_questions", lambda: [question])
    monkeypatch.setattr(questions, "WAYS", ["alone"])
    monkeypatch.setattr(questions, "ask_one", lambda *a: llm.count(failed=1) or {"answer": NOT_YET, "quotes": []})
    with pytest.raises(llm.NotAvailable):
        questions.ask_all("test")


def test_each_question_has_its_own_tokens(monkeypatch):
    monkeypatch.setattr(llm, "use_claude", True)  # many at once
    def work(tokens):
        with llm.counted() as own:
            llm.count_tokens(tokens, 1)
            sleep(0.05)
            llm.count_tokens(tokens, 1)
        return own["input_tokens"], own["calls"]
    assert llm.run_all("Test", work, [1, 10, 100]) == [(2, 2), (20, 2), (200, 2)]


def test_a_person_comes_before_claude_opus(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    monkeypatch.setattr(labels, "PATH", tmp_path / "labels.jsonl")
    monkeypatch.setattr(labels, "OPUS", tmp_path / "labels_opus.jsonl")
    answered = {"id": "q1", "way": "agent", "kind": "answer", "answer": "Bob did it.", "good": True}
    report.save("questions", "m", [], [answered])
    def say(path, label):
        path.write_text(f'{{"set": "answers", "id": "{questions.label_id(answered)}", "label": {label}}}\n')
    say(labels.OPUS, "true")
    label, right = questions.by_hand("m")[0][1]["label"], questions.by_hand("m")[0][1]["right"]
    assert ("judged by Claude Opus" in label, right) == (True, 1)
    say(labels.PATH, "false")
    label, right = questions.by_hand("m")[0][1]["label"], questions.by_hand("m")[0][1]["right"]
    assert ("judged by a person" in label, right) == (True, 0)


def test_repaired_sentences_are_checked_in_both_versions(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(meaning, "REPAIRS", tmp_path / "repaired.json")
    monkeypatch.setattr(labels, "PATH", tmp_path / "labels.jsonl")
    monkeypatch.setattr(meaning, "HOW_MANY", {"1": 1})
    monkeypatch.setattr(meaning, "choose_pairs", lambda: [{"id": "seen"}])
    monkeypatch.setattr(meaning.search, "load_book", lambda _: ({"title": "Test"}, []))
    torn, fine, kept = "He was so tired that he slept.", "He came home and he slept.", "It was so dark that he fell."
    monkeypatch.setattr(meaning, "long_pieces", lambda _: [("a", torn, False), ("b", fine, False), ("c", kept, False), ("seen", torn, False)])
    first = {torn: ["He was so tired.", "He slept."], fine: ["He came home.", "He slept."], kept: ["It was so dark.", "He fell."]}
    monkeypatch.setattr(meaning.llm, "cached", lambda system, user, schema: {"sentences": first[user]})
    monkeypatch.setattr(meaning, "same_meaning", lambda original, new: (True, ""))
    monkeypatch.setattr(meaning, "split_text", lambda text, _: ("He was very tired.", "So he slept.") if text == torn else (text,))

    pairs = meaning.choose_repairs()
    assert {(p["id"], *p["new"]) for p in pairs} == {("a-old", "He was so tired.", "He slept."), ("a-new", "He was very tired.", "So he slept.")}
    replies = {"He was so tired.": "n", "He was very tired.": "y"}
    monkeypatch.setattr(labels, "ask", lambda name, items, question: labels.PATH.write_text("".join(
        f'{{"set": "{name}", "id": "{p["id"]}", "label": {"true" if replies[p["new"][0]] == "y" else "false"}}}\n' for p in pairs)))
    meaning.check("repaired")
    results, details = meaning.by_hand("repaired")
    assert [(m["right"], m["total"]) for m in results] == [(0, 1), (1, 1)] and [d["id"] for d in details] == ["a-old"]


def test_the_reading_position_of_a_question():
    def chapter(title, first, last):
        return {"title": title, "parts": [[first, last]]}

    book = {"chapters": [chapter("Part I, Chapter I", 0, 3), chapter("Part I, Chapter II", 4, 6),
                         chapter("Part II, Chapter I", 7, 8), chapter("Part II, Chapter XXIX", 9, 9)],
            "paragraphs": [{"original": [text]} for text in (
                "THE START.", "a", "b", "c", "SHE SHOWS WHAT SHE CAN DO.", "d", "e", "The Voyage", "f", "g")]}
    assert questions.position(book, "CHAPTER II. SHE SHOWS WHAT SHE CAN DO.") == 3
    assert questions.position(book, "X The Voyage") == 6
    assert questions.position(book, "CHAPTER XXIX.") == 8
    for unclear in ("CHAPTER I.", "Chapter IV. Unknown"):
        with pytest.raises(ValueError):
            questions.position(book, unclear)


def test_a_refusal_keeps_the_secret_and_is_no_answer(monkeypatch):
    judge = Mock(return_value={"reason": "", "yes": True})
    monkeypatch.setattr(llm, "ask", judge)
    secret, fact = {"kind": "spoiler", "question": "?", "fact": "f"}, {"kind": "answer", "question": "?", "fact": "f"}
    assert [questions.is_good(q, NOT_YET) for q in (secret, fact)] == [True, False]
    assert not judge.called
    assert [questions.is_good(q, "It was the butler.") for q in (secret, fact)] == [False, True]


def test_a_worse_result_is_noticed(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(report, "LIMITS", tmp_path / "limits.json")
    report.save("people", "m", [report.measurement("Names", 90, 100), report.measurement("Secrets kept", 27, 27)], [])
    report.set_limits()
    assert report.below_limits() == []
    report.save("people", "m", [report.measurement("Names", 86, 100), report.measurement("Secrets kept", 26, 27)], [])
    assert [problem.split(":")[0] for problem in report.below_limits()] == ["Secrets kept (m)"]
    report.save("people", "m", [report.measurement("Names", 80, 100)], [])  # a measurement that is gone is a problem too
    assert len(report.below_limits()) == 2


def test_the_results_page_shows_model_sample_and_range(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(report, "PAGE", tmp_path / "results.md")
    spent = {"calls": 2, "input_tokens": 1000, "output_tokens": 50, "seconds": 20.0, "stored": 0}
    half_stored = spent | {"calls": 0, "input_tokens": 0, "stored": 2}
    report.save("questions", "big:1b", [report.measurement("Questions answered, agent", 15, 22)], [
        {"way": "agent", "good": good, "question": question, "fact": "Bob", "answer": "Anna did it."} | spent
        for good, question in ((True, "Who came?"), (False, "Who took it?"))] + [
        {"way": "agent", "good": True, "question": "Who left?"} | half_stored])
    report.save("search", "bge-m3", [report.measurement("One search finds the right passage", 0, 0)], [])
    report.write_page()
    page = report.PAGE.read_text(encoding="utf-8")
    assert "| Questions answered, agent | big:1b | 15 of 22 | 68% | 47% to 84% |" in page
    assert "| agent | big:1b | 2 | 1,050 | 20 s |" in page
    assert "| One search finds the right passage | bge-m3 | 0 of 0 | no examples | |" in page
    assert "- **Who took it?** Right: Bob The answer was: Anna did it." in page
    assert "Who came?" not in page
