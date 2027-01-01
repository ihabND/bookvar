import gzip
import re
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import app
from simplifier import admin, llm, search, tracing
from simplifier.clean import build_book, build_own_text, clean_body, join_cut, split_chapters, split_into_parts
from simplifier.dictionary import define
from simplifier.export import OWN_TEXTS
from simplifier.people import (
    find_forms,
    first_places,
    group_forms,
    mark_people,
    name_marks,
    names_over_time,
    needs_speaker,
    people_in,
)
from simplifier.simplify import accept_word, keeps_content, pieces, shorten, split_text, summarise, torn_apart
from simplifier.vocabulary import is_uncommon, measure

RAW = ("Title: My Book\nAuthor: A Writer\n*** START OF THE PROJECT GUTENBERG EBOOK MY BOOK ***\n"
       "PART I\nCHAPTER I\nCHAPTER II\nCHAPTER III\n\nPART I\n\nCHAPTER I\n\n" + "The _old_ man\nwalked home. " * 80 +
       "\n\nCHAPTER II\n\n" + "She slept. " * 120 +
       "\n\nCHAPTER III\n\nShe left.\n*** END OF THE PROJECT GUTENBERG EBOOK MY BOOK ***\nlicence")


def test_build_book():
    book = build_book(RAW, "1")
    assert (book["title"], book["author"]) == ("My Book", "A Writer")
    assert [c["title"] for c in book["chapters"]] == ["Part I, Chapter I", "Part I, Chapter II", "Part I, Chapter III"]
    text = " ".join(s for p in book["paragraphs"] for s in p["original"])
    assert "The old man walked home." in text and "licence" not in text


def test_a_sentence_goes_on_after_an_exclamation():
    assert join_cut(["Second, because my tale will make, alas!", "too evident, they were incomplete.", "I left."]) == [
        "Second, because my tale will make, alas! too evident, they were incomplete.", "I left."]
    assert join_cut(["“Why?”", "he asked.", "“No!", "no!”", "“Go!”", "“Yes.”"]) == ["“Why?” he asked.", "“No! no!”", "“Go!”", "“Yes.”"]
    assert join_cut(["then she left."]) == ["then she left."] and join_cut([]) == []


def test_parts_split_long_and_keep_short():
    assert split_into_parts([100] * 30) == [[0, 14], [15, 29]]
    assert split_into_parts([200, 300]) == [[0, 1]]


def test_chapters_with_plain_numbers_and_books_without_chapters():
    numbers = RAW.replace("CHAPTER", "").replace("PART I", "")
    assert [c["title"] for c in build_book(numbers, "1")["chapters"]] == ["Chapter I", "Chapter II", "Chapter III"]
    assert len(build_book(re.sub("(CHAPTER|PART) [IVX]+", "", RAW), "1")["chapters"]) == 1


def test_words_are_ranked_from_hardest():
    result = measure([{"original": ["The forlorn sisters saw a sister in frippery."]}])
    words = [w[0] for w in result["words"]]
    assert words[:2] == ["frippery", "forlorn"]
    assert words.count("sister") == 1 and "sisters" not in words
    assert is_uncommon("whilst") and not is_uncommon("house")
    assert measure([{"original": ["He franked the letter."]}])["words"][0][0] != "frank"


PEOPLE = [{"id": "c1", "name": "Mr. Casaubon", "full_name": "Edward Casaubon", "forms": ["Mr. Casaubon", "Casaubon"]},
          {"id": "c2", "name": "Dorothea", "full_name": "Dorothea Brooke", "forms": ["Dorothea", "Mrs. Casaubon", "Miss Brooke"]},
          {"id": "c3", "name": "Celia", "full_name": "Celia Brooke", "forms": ["Celia", "Miss Brooke"]}]


def test_half_a_name_at_the_start_of_a_sentence_is_not_a_form():
    text = "Porfiry Petrovitch laughed. " * 6 + "He saw Porfiry Petrovitch there. " * 5
    assert find_forms(text) == [("Porfiry Petrovitch", 5)]


def test_two_uses_are_enough_in_a_short_text():
    story = "They met Enfield there. He knew Enfield well. "
    assert find_forms(story) == [("Enfield", 2)]
    assert find_forms(story + "and so on " * 7000) == []


def test_frequent_names_that_were_left_out_are_asked_again(monkeypatch):
    asked = []
    def answer(system, user, schema, think=False, **_):
        asked.append(user)
        name = "Sonia" if len(asked) == 1 else "Nikolay"
        return {"people": [{"name": name, "full_name": name, "gender": "", "forms": [name]}]}
    monkeypatch.setattr(llm, "ask", answer)
    found = group_forms([("Sonia", 90), ("Nikolay", 55), ("Philip", 6)], "Sonia saw Nikolay and Philip.")
    assert [(p["id"], p["name"]) for p in found] == [("c1", "Sonia"), ("c2", "Nikolay")]
    assert "## Nikolay" in asked[1] and "## Sonia" not in asked[1] and "## Philip" not in asked[1]


def test_names_longest_form_wins_and_shared_forms_are_unsure():
    sure, unsure = name_marks(["Mrs. Casaubon met Casaubon.", "Miss Brooke smiled."], PEOPLE)
    assert sure == [[0, 0, 13, "c2", "name"], [0, 18, 26, "c1", "name"]]
    assert unsure == [[1, 0, 11, ["c2", "c3"]]]


def test_cached_answer_needs_no_ollama(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm, "call_ollama", lambda *a: calls.append(1) or {"ok": True})
    assert llm.ask("s", "u", {}) == llm.ask("s", "u", {}) == {"ok": True}
    assert len(calls) == 1


def test_claude_only_when_asked_and_ollama_work_is_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm, "call_ollama", lambda *a: {"from": "ollama"})
    monkeypatch.setattr(llm, "call_claude", lambda *a: {"from": "claude"})
    assert llm.ask("s", "first", {}) == {"from": "ollama"}
    monkeypatch.setattr(llm, "use_claude", True)
    assert llm.ask("s", "first", {}) == {"from": "ollama"}
    assert llm.ask("s", "second", {}) == {"from": "claude"}


def test_speech_and_narration_are_separate_pieces():
    s = "“Come, mamma,” Dounia whispered in dismay; “we are distressing him.”"
    assert len(pieces(s)) == 3 and "".join(pieces(s)) == s
    assert shorten(s) == [s]        # no piece is too long, so no model is asked
    assert len(pieces("The land was unquestionably “good:” he saw it.")) == 1


def test_split_speech_keeps_its_marks_and_its_place(monkeypatch):
    new = ["I went to the market in the rain.", "I bought the bread and I came home very tired."]
    monkeypatch.setattr(llm, "ask", lambda system, user, schema, **_: {"sentences": new, "problem": "", "same": True})
    long = "I went to the market in the rain, and I bought the bread, and I came home so very, very tired"
    assert shorten(f"“{long},” said John.") == ["“I went to the market in the rain.",
                                                "I bought the bread and I came home very tired,” said John."]


def test_quotation_marks_inside_narration_survive(monkeypatch):
    def rewrite(sentence, *new):
        monkeypatch.setattr(llm, "ask", lambda system, user, schema, **_: {"sentences": new, "problem": "", "same": True})
        split_text.cache_clear()
        return shorten(sentence)
    letter = ("The letter was written in an odd, upright hand and signed “Edward Hyde”: it said, briefly enough, that the "
              "writer had means of escape on which he placed a sure dependence.").replace(": it", " and it")
    start, end = "The letter was written in an odd, upright hand.", "It said briefly that the writer had sure means of escape."
    for signed in ("It was signed “Edward Hyde”", 'It was signed "Edward Hyde"', "It was signed “Edward Hyde"):
        assert rewrite(letter, start, signed, end) == [start, "It was signed “Edward Hyde”", end]
    last = "She went back to the table and looked once more, and there, to her surprise, she found a large cake marked “EAT ME”"
    assert rewrite(last, "She went back to the table and looked once more.", 'To her surprise, she found a large cake marked "EAT ME"')[
        -1] == "To her surprise, she found a large cake marked “EAT ME”"
    goes_on = ("She heard it running about quickly in the long hall for a while, and then muttering to itself “The Duchess! "
               "She will surely get me executed!")  # the next sentence ends the speech
    for muttered in ("It muttered “The Duchess! She will get me executed!", "It muttered “The Duchess! She will get me executed!”"):
        assert rewrite(goes_on, "She heard it running about in the long hall.", muttered)[
            -1] == "It muttered “The Duchess! She will get me executed!"
    told = "“I fell down at His feet and said to Him, weeping, that my brother had died in the night and I was alone now”"
    assert rewrite(told, "I fell down at His feet, weeping.", 'I said to Him, "My brother has died in the night and I am alone now."')[
        -1] == "I said to Him, ‘My brother has died in the night and I am alone now.’”"


def test_bad_rewrites_are_refused():
    original = "The old man, who had lost his son in the war, walked slowly to the gate."
    assert keeps_content(original, ["The old man had lost his son in the war.", "He walked slowly to the gate."])
    assert not keeps_content(original, ["The man walked."])
    assert not keeps_content(original, ["The old man had lost his son in the war.", "He walked slowly to the gate.",
                                        "Love, vanity and money ruined marriage in those days."])
    assert accept_word("forlorn", "sad") and not accept_word("sad", "forlorn")


def test_connected_words_are_not_torn_apart(monkeypatch):
    full = "Her head was so full of the Quadrille, that she hardly knew what she was saying."
    assert torn_apart(full, ["Her head was so full of the Quadrille.", "She hardly knew what she was saying."])
    assert not torn_apart(full, ["Her head was very full of the Quadrille.", "So she hardly knew what she was saying."])
    were = "If I were working for my own advantage, I would not have spoken out so directly."
    assert torn_apart(were, ["I am not working for my own advantage.", "I would not have spoken out so directly."])
    assert not torn_apart("He said that he was ill and so on, and that he left.", ["He said he was ill and so on.", "He left."])
    assert not torn_apart("If the wine change into vinegar, is it holy?", ["Suppose the wine changes into vinegar.", "Is it holy?"])

    asked = []
    def answer(system, user, schema, purpose="", **_):
        asked.append(purpose)
        return {"sentences": ["I was so angry.", "I left."] if len(asked) == 1 else ["I was very angry.", "So I left."]} | {"same": True, "problem": ""}
    monkeypatch.setattr(llm, "ask", answer)
    assert split_text("I was so angry that I left.", False) == ("I was very angry.", "So I left.")
    assert asked == ["split", "split", "meaning check"]
    monkeypatch.setattr(llm, "ask", lambda *_, **__: None)  # a refused sentence is only cut at its semicolons
    assert split_text("Guest knew the doctor; he knew Poole; he was clever.", False) == (
        "Guest knew the doctor.", "He knew Poole.", "He was clever.")


def test_only_speech_without_a_speaker_needs_one():
    assert needs_speaker("“No!”")
    assert needs_speaker("“This goes on in the next paragraph.")
    assert not needs_speaker("“No!” cried John.")
    assert not needs_speaker("“I am ill,” he muttered, “very ill.”")
    assert not needs_speaker("He went home.")
    assert needs_speaker("—A gentleman.") and not needs_speaker("—Eight months, father, said Stephen.")  # James Joyce


def test_signs_and_labels_are_not_speech():
    assert not needs_speaker("She took a jar; it was labelled “ORANGE MARMALADE”, but it was empty.")
    assert not needs_speaker("However, this bottle was not marked “poison,” so Alice tasted it.")
    assert not needs_speaker("They came to listen to the “funny fellow” and sat down.")
    assert needs_speaker("“Please yourself”--and the old woman turned away.")
    assert needs_speaker("He turned. “I was told, ‘Run fast.’”")


def test_a_long_chapter_is_summarised_in_pieces(monkeypatch):
    asked = []
    monkeypatch.setattr(llm, "ask", lambda s, u, schema, think=False, **k: asked.append(u) or {"summary": "Short."})
    text = "\n".join(["A sentence of the story. " * 40] * 150)      # about 150,000 characters
    assert summarise(text) == "Short."
    assert all(len(u) <= 90000 for u in asked) and asked[-1] == "\n".join(["Short."] * (len(asked) - 1))
    asked.clear()
    summarise("A short chapter.")
    assert asked == ["A short chapter."]                            # stored summaries stay valid


def test_text_before_the_first_known_heading_is_kept():
    body = "It is a truth. " * 100 + "\n\nCHAPTER II.\n\nMr. Bennet was early."
    assert [title for title, _ in split_chapters(body)] == ["Opening", "Chapter II"]


def test_nobody_is_named_before_the_book_names_them(monkeypatch):
    book = {"paragraphs": [{"original": ["He stood on the stairs."], "short": ["He stood on the stairs."]},
                           {"original": ["“I am Magwitch,” he said, smiling."],
                            "short": ["“I am Magwitch,” he said.", "He smiled."]}], "chapters": [{"parts": [[0, 1]]}]}
    magwitch = {"id": "c1", "name": "Magwitch", "gender": "m", "forms": ["Magwitch"]}
    monkeypatch.setattr(llm, "ask", lambda s, u, schema, think=False, purpose="", **_:
                        dict.fromkeys(schema["properties"], "Magwitch") if purpose == "who is meant" else {})
    mark_people(book, [magwitch], None)
    assert book["paragraphs"][0]["marks"]["original"] == []
    assert [m[4] for m in book["paragraphs"][1]["marks"]["original"]] == ["name", "pronoun"]
    assert [m[4] for m in book["paragraphs"][1]["marks"]["short"]] == ["name", "pronoun", "pronoun"]


def test_people_without_a_name_and_himself_get_a_hint(monkeypatch):
    def mark(text, *second_answers):
        """The first pass knows nobody. Then each word without a mark gets one of these answers."""
        def ask(system, user, schema, think=False, purpose="", **_):
            if purpose == "who is meant":
                return dict.fromkeys(schema["properties"], "unknown")
            asked.append(user)
            return {str(n): {"who": who, "words": words} for n, (who, words) in enumerate(second_answers, 1)}
        asked = []
        monkeypatch.setattr(llm, "ask", ask)
        book = {"paragraphs": [{"original": [s], "short": [s]} for s in text], "chapters": [{"parts": [[0, len(text) - 1]]}]}
        mark_people(book, [{"id": "c1", "name": "Nick", "gender": "m", "forms": ["Nick"]}], None)
        assert all(p["marks"]["short"] == p["marks"]["original"] for p in book["paragraphs"])
        return book, [m[3:] for p in book["paragraphs"] for m in p["marks"]["original"] if m[4] != "name"], asked

    father = ["Nick slept.", "My father gave me some advice. He was wise."]
    book, marks, asked = mark(father, ("unknown", "My father"))
    assert marks == [["my father", "unnamed"]] and people_in(book, 0, 1) == {"c1"}
    assert "My father gave me some advice. [1:He] was wise." in asked[0]
    for wrong in ("the narrator’s uncle", "he", "wise", "Nick", "", "my father gave me some advice and was"):
        assert mark(father, ("unknown", wrong))[1] == []      # invented, only said later, or already refused
    assert mark(father, ("Nick", "my father"))[1] == []       # the first pass was not sure of that
    maw = ["Nick slept.", "The child’s aunt knew the man at Maw’s. He was angry."]
    assert mark(maw, ("unknown", "the man at Maw's"))[1] == [["the man at Maw’s", "unnamed"]]
    assert mark(maw, ("unknown", "the child's"))[1] == [["the child", "unnamed"]]
    old = ["Nick slept.", "A lovely Jewess opened the door. She smiled."]  # the book says it, but Bookvar doesn't repeat it
    assert mark(old, ("unknown", "A lovely Jewess"))[1] == []
    assert mark(["Nick slept.", "An ivory-faced and very silvery-haired old woman came. She smiled."],
                ("unknown", "An ivory-faced and very silvery-haired old woman"))[1] == [
                    ["an ivory-faced and very silvery-haired old woman", "unnamed"]]
    assert mark(["Nick washed himself."], ("Nick", ""))[1] == [["c1", "pronoun"]]
    assert mark(["A porter washed himself.", "Nick left."], ("unknown", "a porter"))[1] == [["a porter", "unnamed"]]
    assert mark(["Somebody washed himself.", "Nick left."], ("Nick", ""))[1] == []  # his name comes later
    assert mark(["Nick slept."])[2] == []                     # nothing is missing, so nothing is asked


def test_the_short_text_names_nobody_who_is_not_in_the_original(monkeypatch):
    people = [{"id": "c1", "name": "Sonia", "gender": "f", "forms": ["Sonia"]},
              {"id": "c2", "name": "Polenka", "gender": "f", "forms": ["Polenka"]}]
    def marks(in_original, in_short):
        def ask(system, user, schema, purpose="", **_):
            who = in_short if "was glad." in user else in_original
            return dict.fromkeys(schema["properties"], who) if purpose == "who is meant" else {}
        monkeypatch.setattr(llm, "ask", ask)
        book = {"paragraphs": [{"original": [s], "short": [s]} for s in ("Sonia and Polenka slept.", "She was glad and went home.")],
                "chapters": [{"parts": [[0, 1]]}]}
        book["paragraphs"][1]["short"] = ["She was glad.", "She went home."]
        mark_people(book, people, None)
        return [m[3] for m in book["paragraphs"][1]["marks"]["short"]]
    assert marks("Sonia", "Sonia") == ["c1", "c1"]
    assert marks("Sonia", "Polenka") == [] and marks("unknown", "Polenka") == []


def test_a_name_is_shown_only_after_the_book_reveals_it():
    paragraphs = [{"original": [t]} for t in ["A Rabbit ran by.", "It was cold.", "The White Rabbit!",
                                              "Mr. Roger White came."]]
    rabbit = {"name": "White Rabbit", "full_name": "Roger White Rabbit", "forms": ["White Rabbit", "Rabbit"]}
    first = first_places(paragraphs)
    assert names_over_time(first, rabbit) == [[0, "Rabbit"], [2, "White Rabbit"], [3, "Roger White Rabbit"]]
    invented = rabbit | {"full_name": "Sir Humphrey Rabbit"}        # the book never says this
    assert names_over_time(first, invented) == [[0, "Rabbit"], [2, "White Rabbit"]]


def test_who_is_never_sees_later_text():
    texts = ["John is a baker.", "Mary sings.", "John buys bread.", "John is the murderer."]
    chunks = [{"first": i, "last": i, "text": t} for i, t in enumerate(texts)]
    vectors = np.ones((4, 2), dtype=np.float32)
    found = search.passages(chunks, vectors, np.ones(2), ["John"], limit=2)
    assert [c["first"] for c in found] == [0, 1, 2]
    assert search.passages(chunks, vectors, np.ones(2), ["John"], limit=0) == chunks[:1]


def test_a_name_on_its_first_appearance_uses_only_the_text_up_to_there(monkeypatch):
    texts = ["It rained.", "John came in.", "John is a murderer.", "Mary cried.", "John ran away."]
    book = {"paragraphs": [{"original": [t]} for t in texts], "chapters": [{"parts": [[0, 2], [3, 4]]}]}
    people = [{"id": "c1", "name": "John", "forms": ["John", "Johnny"]}, {"id": "c2", "name": "Mary", "forms": ["Mary"]}]
    asked = []
    monkeypatch.setattr(search, "load_book", lambda book_id: (book, people))
    monkeypatch.setattr(search, "load_index", lambda book_id: (search.build_chunks(book), np.ones((2, 2))))
    monkeypatch.setattr(llm, "embed", lambda texts: np.ones((1, 2)))
    monkeypatch.setattr(llm, "cached", lambda *a, **k: None)
    monkeypatch.setattr(llm, "ask", lambda system, user, schema, think=False, **_: asked.append(user) or {"answer": "John loves Mary."})
    first = search.who_is("1", "c1", 2)
    assert first["first_seen"] == 1 and "John came in." in asked[0] and "murderer" not in asked[0] and "Johnny" not in asked[0]
    assert first["answer"] == search.NOT_YET      # the answer names Mary, who has not appeared yet
    search.who_is("1", "c1", 4)
    assert "murderer" in asked[1] and "ran away" not in asked[1]
    search.who_is("1", "the John", 4)
    assert asked[2] == asked[1]                   # the same person
    search.who_is("1", "a red hat", 3)            # selected text: everything up to the reader's paragraph
    assert "Mary cried." in asked[3] and "ran away" not in asked[3]


def test_dictionary_finds_base_forms():
    assert define("sisters")["word"] == "sister"
    assert define("acquiesced")["meanings"][0][0] == "verb"
    assert define("whilst")["meanings"] == []
    for word in ("it", "us", "who", "me", "or"):  # not IT, the US, the WHO, Maine and Oregon
        assert define(word)["meanings"] == [], word
    assert define("usa")["meanings"] and define("in")["word"] == "in"


def test_dictionary_answers_several_readers_at_once():
    words = ["river", "storm", "salute", "crown", "sister", "library", "stone", "patience"] * 5
    define.cache_clear()
    with ThreadPoolExecutor(8) as readers:
        found = list(readers.map(define, words))
    assert all(answer["meanings"] for answer in found)


def test_admin_panel_reads_progress_and_refuses_other_websites(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "DATA", tmp_path)
    monkeypatch.setattr(admin, "waiting", [])
    logs = {"1": "Short sentences: 5 of 5\n\rModern words: 2 of 9",
            "2": "Character notes: 3 of 9Used of your Claude plan: five_hour 99%\nProblem: Claude stopped: limit reached",
            "3": "Character notes: 9 of 9\nReady to read.\n"}
    for number, log in logs.items():
        (tmp_path / number).mkdir()
        (tmp_path / number / "prepare.log").write_text(log, encoding="utf-8")
    admin.waiting.append((4, []))
    client = TestClient(app, base_url="http://127.0.0.1")
    books = {b["id"]: b for b in client.get("/api/admin/books").json()}
    assert [books[n]["state"] for n in (1, 2, 3)] == ["stopped", "stopped", "ready"]
    assert (books[1]["step"], books[1]["done"], books[1]["total"], books[1]["message"]) == (2, 2, 9, "")
    assert books[2]["message"] == "Claude stopped: limit reached"

    assert client.delete("/api/admin/books/3", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert (tmp_path / "3").exists()
    assert client.delete("/api/admin/books/3").status_code == 200
    assert not (tmp_path / "3").exists()


def test_a_pasted_text_becomes_a_book(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "DATA", tmp_path)
    client = TestClient(app, base_url="http://127.0.0.1:8000")

    def add(text, **more):
        return client.post("/api/admin/texts", json={"title": "The Gift", "author": "O. Henry", "text": text} | more)

    line = "One dollar and eighty-seven cents. " * 10
    first, second = add(f"{line}\n{line}"), add(f"Chapter 1\n\n{line}\n\nChapter 2\n\n{line}", public=True)
    numbers = [first.json()["id"], second.json()["id"]]
    assert min(numbers) > OWN_TEXTS and numbers[0] != numbers[1]
    story, chapters = (search.read_json(tmp_path / str(n) / "book.json") for n in numbers)
    assert (story["title"], story["author"], story["public"], chapters["public"]) == ("The Gift", "O. Henry", False, True)
    assert [c["title"] for c in story["chapters"]] == ["The Gift"]
    assert len(story["paragraphs"]) == 2  # without empty lines, every line is a paragraph
    assert [c["title"] for c in chapters["chapters"]] == ["Chapter 1", "Chapter 2"]
    assert add("Too short.").status_code == 400
    assert add(f"{line}\n{line}").json()["id"] not in numbers  # the same text again is a new book

    # Two people who never met can give their texts to the same reader. So the number depends on the text.
    monkeypatch.setattr(search, "DATA", tmp_path / "another computer")
    search.DATA.mkdir()
    assert add(f"{line}\n{line}", title="The Necklace").json()["id"] not in numbers
    assert add(f"{line}\n{line}").json()["id"] == numbers[0]


def test_a_pasted_text_keeps_every_word():
    part = "He walked home in the rain and said nothing. " * 5
    wrapped = part.replace("rain ", "rain\n")
    texts = {
        "sections": (f"{part}\n\n2\n\n{part}\n\n3\n\n{part}\n\n4\n\n{part}", ["T", "Chapter 2", "Chapter 3", "Chapter 4"]),
        "introduction": (f"{part}\n\nChapter 1: The Rain\n\n{part}", ["T", "Chapter 1: The Rain"]),
        "parts": (f"Part I\n\n{part}\n\nPart II\n\n{part}", ["Part I", "Part II"]),
        "sentences": (f"{part}\nPart I of my life was over.\nChapter 3 of his book was about me.\n{part}", ["T"]),
        "wrapped": (f"{wrapped}\n\n{wrapped}", ["T"]),
        "title and lines": (f"The Rain\n\n{part}\n{part}\n{part}", ["T"]),
    }
    paragraphs = {}
    for name, (text, titles) in texts.items():
        book = build_own_text(text, "1", "T", "")
        kept = [word for p in book["paragraphs"] for s in p["original"] for word in s.split()]
        assert kept.count("walked") == text.count("walked") and ("life" in kept) == ("life" in text), name
        assert [c["title"] for c in book["chapters"]] == titles, name
        paragraphs[name] = len(book["paragraphs"])
    assert (paragraphs["sentences"], paragraphs["wrapped"], paragraphs["title and lines"]) == (4, 2, 4)


def test_pasted_nonsense_gets_a_clear_message(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "DATA", tmp_path)
    client = TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    story = "He walked home in the rain. " * 20
    headings = "\n\n".join(f"Chapter {n}" for n in range(1, 60))
    for title, text in (("T", headings), ("T", "... " * 60), ("T", "12 " * 60), ("T", story + "a" * 1_000_001), ("  ", story)):
        response = client.post("/api/admin/texts", json={"title": title, "text": text})
        assert (response.status_code, type(response.json()["detail"])) == (400, str), text[:20]
    assert not list(tmp_path.iterdir())


def test_the_admin_panel_works_before_there_is_any_data(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "DATA", tmp_path / "data")
    monkeypatch.setattr(llm, "use_claude", False)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.get("/api/admin/books").json() == []


def test_catalog_search_ignores_accents_and_other_languages(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "DATA", tmp_path)
    admin.catalog.cache_clear()
    rows = ('Text#,Type,Issued,Title,Language,Authors,Subjects,LoCC,Bookshelves\n'
            '9182,Text,2005-10-01,Villette,en,"Brontë, Charlotte, 1816-1855",,,\n'
            '9183,Text,2005-10-01,Villette,fr,"Brontë, Charlotte, 1816-1855",,,\n')
    (tmp_path / "catalog.csv.gz").write_bytes(gzip.compress(rows.encode()))
    assert admin.find("bronte villette") == [{"id": 9182, "title": "Villette", "author": "Charlotte Brontë"}]
    admin.catalog.cache_clear()


def test_a_trace_shows_purpose_and_tokens_and_keeps_stored_answers(tmp_path, monkeypatch):
    spans, provider = InMemorySpanExporter(), TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(spans))
    monkeypatch.setattr(tracing, "tracer", provider.get_tracer("test"))
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm.ollama, "chat", lambda **_: SimpleNamespace(
        message=SimpleNamespace(content='{"ok": true}'), prompt_eval_count=12, eval_count=3))
    llm.ask("s", "u", {}, purpose="split")
    llm.run_all("Group", lambda user: llm.ask("s", user, {}, purpose="other"), ["u"])  # the same stored answer
    first, second, group = spans.get_finished_spans()
    assert (first.attributes["app.purpose"], first.attributes["gen_ai.usage.input_tokens"]) == ("split", 12)
    assert (first.attributes["app.stored"], second.attributes["app.stored"]) == (False, True)
    assert second.parent.span_id == group.context.span_id


def test_a_chapter_heading_inside_an_illustration_is_found():
    body = "[Illustration: ·PRIDE·\n\nChapter I.]\n\nIt is a truth.\n\n[Illustration: The\nend]\n\nCHAPTER II.\n\nMore."
    assert [(title, text.split()) for title, text in split_chapters(clean_body(body))] == [
        ("Chapter I", ["It", "is", "a", "truth."]), ("Chapter II", ["More."])]
