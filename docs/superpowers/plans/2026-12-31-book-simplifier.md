# Book Simplifier Implementation Plan

## Progress (31 December 2026)

| Task | What it adds | Where it stands |
|---|---|---|
| 1 | Clean the book, split it into chapters and parts | Done |
| 2 | Word counts and difficulty | Done |
| 3 | Ollama, optional Claude Haiku 5.5, character list | Works, not saved in git yet |
| 4 | Short sentences and modern words | Written, first trial with Ollama is running |
| 5 | Who is meant by "he", "she" and unnamed speakers | Written, not tried with Ollama yet |
| 6 | Chapter summaries and spoiler-free "Who is this?" | Written, not tried with Ollama yet |
| 7 | Reader page and settings | Works in a test browser with sample data |
| 8 | Dictionary popup | Works in a test browser, its "Who is this?" part waits for Task 6 |
| 9 | Listening | Works in a test browser |
| 10 | Prepare all of Alice, finish the README | Not started, needs about 5 hours of Ollama |

After Task 10, a fresh reviewer checks the whole code once.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local web app where the admin prepares Project Gutenberg classics with Ollama, and readers open them in an e-reader page with switchable simplifications.

**Architecture:** `prepare.py` turns one Gutenberg book into a folder of JSON files plus a NumPy index, with every Ollama answer cached in SQLite. `app.py` (FastAPI) serves those files and a plain HTML/CSS/JS reader. Each paragraph stores two texts (original and short sentences). Modern words, names and speakers are layers the browser switches on and off.

**Tech Stack:** Python 3.13, FastAPI, Ollama, spaCy (`en_core_web_sm`), FrequencyWords, wn (Open English WordNet), NumPy, kokoro-onnx, plain JavaScript.

**Spec:** `docs/superpowers/specs/2026-12-31-book-simplifier-design.md`

## Global Constraints

- Model for all text work: `MODEL = "qwen3.6:35b"` in `simplifier/llm.py`. Embeddings: `bge-m3`. Only models that are already installed.
- Thinking (`think=True`) is on only for grouping characters (Task 3) and resolving who is meant (Task 5) and writing notes in advance (Task 6). `--fast` turns it off for "who is meant" and the notes. It is off everywhere else, because it returned nothing when splitting sentences.
- Ollama options everywhere: `temperature 0`, `seed 42`, `num_ctx 16384`, structured output (`format=` a JSON schema). One `num_ctx`, because changing it reloads the model.
- Speech and narration are measured separately: a sentence is first cut at its quote marks, and only a piece over **20 words** is split. The model is asked for at most **18**. Parts are about **1,500 words**. Shorter chapters are never combined.
- A word's score is `log10(uses per billion words)` in FrequencyWords `content/2018/en/en_full.txt`, or 0 if it isn't there. A word is uncommon if its score is under **3.3** or it is in `ARCHAIC`.
- Do not install or use `wordfreq`: its author excludes projects developed with generative AI.
- Download only from `https://gutenberg.pglaf.org/cache/epub/{id}/pg{id}.txt`, never from www.gutenberg.org.
- Nothing after the reader's paragraph may reach the "who is this" prompt.
- Never overwrite an existing `characters.json`: the admin edits it.
- Meaning is never shown by colour alone.
- Keep it small: one test file, `tests/test_core.py`, holding only the tests in this plan. Ollama steps are checked by looking at a trial run, not by tests.
- Work on a branch `book-simplifier`, one commit per task. `data/` and `models/` are ignored by git.

## Review Focus

1. A book without recognisable chapter headings: treated as one chapter and still split into parts, with a printed warning (Task 1).
2. Two people sharing a surname ("Mr. Casaubon", "Mrs. Casaubon", "Casaubon"): the longest form wins, and a form that fits two people goes to the model (Task 3).
3. Preparation interrupted, or Ollama not running: finished work is reused, and the message says what to do (Task 3).
4. Speech that runs over several paragraphs has no closing quote mark: it still counts as speech, and nothing breaks (Task 5).
5. Clicking a name on its very first appearance: the answer uses only the text up to that paragraph (Task 6).

## Files

| File | Responsibility |
|---|---|
| `prepare.py` | Admin command: runs the steps in order and saves after each |
| `simplifier/clean.py` | Download, clean, chapters, parts, paragraphs, sentences |
| `simplifier/vocabulary.py` | Word counts, variety, difficulty ranking |
| `simplifier/llm.py` | The only file that talks to Ollama, with the cache |
| `simplifier/people.py` | Name forms, characters, pronouns, descriptions, speakers |
| `simplifier/simplify.py` | Short sentences, modern words, chapter summaries |
| `simplifier/search.py` | Chunks, vectors, "who is this" |
| `simplifier/dictionary.py` | WordNet lookup |
| `simplifier/speech.py` | Kokoro audio |
| `app.py`, `static/` | API, library page, reader page |

## Data format

`data/<id>/book.json`

```json
{"id": "2554", "title": "Crime and Punishment", "author": "Fyodor Dostoyevsky",
 "vocabulary": {"total": 0, "unique": 0, "variety": 0.0, "hard_share": 0.0, "average_sentence": 0.0,
                "words": [["frippery", 3, 1.53, "very hard"]]},
 "chapters": [{"title": "Part I, Chapter I", "summary": "", "parts": [[0, 34], [35, 71]]}],
 "paragraphs": [{"original": ["sentence"], "short": ["sentence"], "words": {"forlorn": "sad"},
                 "speaker": "c1", "marks": {"original": [[0, 4, 6, "c1", "pronoun"]], "short": []}}]}
```

A part is `[first, last]` paragraph index, both included. A mark is `[sentence index, start, end, character id, kind]`, and `kind` is `name`, `pronoun` or `description`. `speaker` is `null` unless a speaker had to be added.

`data/<id>/characters.json`

```json
[{"id": "c1", "name": "Raskolnikov", "full_name": "Rodion Romanovitch Raskolnikov", "gender": "m",
  "forms": ["Raskolnikov", "Rodya", "Rodion Romanovitch"]}]
```

`gender` is `m`, `f` or `""`.

---

### Task 1: Clean a book and split it into parts

**Files:** Create `simplifier/__init__.py`, `simplifier/clean.py`, `prepare.py`, `requirements.txt`, `.gitignore`, `tests/test_core.py`

**Interfaces — produces:**
- `download(book_id: str, folder: Path) -> str`: returns the raw text; reads `folder/raw.txt` if it exists, otherwise downloads and saves it
- `split_chapters(body: str) -> list[tuple[str, str]]`: `(title, text)`, with an empty title if there are no headings
- `split_into_parts(counts: list[int], target: int = 1500) -> list[list[int]]`
- `build_book(raw: str, book_id: str) -> dict`: the format above, with `short` equal to `original` and empty layers

- [ ] **Step 1: Set up.** `requirements.txt`: `fastapi`, `uvicorn`, `ollama`, `spacy`, `wn`, `numpy`, `kokoro-onnx`, `soundfile`, `pytest`, and the `en_core_web_sm` 3.8.0 wheel URL from the spaCy models releases. Create `.venv` with `uv venv` and install with `uv pip install -r requirements.txt`. `.gitignore`: `.venv/`, `data/`, `models/`, `__pycache__/`, `.pytest_cache/`, `.~lock*`.

- [ ] **Step 2: Write the failing tests**

```python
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

def test_parts_split_long_and_keep_short():
    assert split_into_parts([100] * 30) == [[0, 14], [15, 29]]
    assert split_into_parts([200, 300]) == [[0, 1]]

def test_book_without_chapters_is_one_chapter():
    raw = RAW.replace("CHAPTER", "").replace("PART I", "")
    assert len(build_book(raw, "1")["chapters"]) == 1
```

- [ ] **Step 3: Run** `python -m pytest -q`. Expected: import errors.
- [ ] **Step 4: Implement.** Decisions the tests don't show:
  - Headings are whole lines: `CHAPTER|Chapter` plus a roman or arabic number, `PRELUDE`, `PROLOGUE`, `FINALE`, `EPILOGUE`. `PART|BOOK|VOLUME` lines set the prefix for the chapters after them. Titles are normalised to `Part I, Chapter II`. If the first title comes again later and has fewer than 200 words the first time, it is the contents page, and the book starts at its second appearance. Real short chapters stay. Text before the first real chapter (title page, translator's preface) is left out.
  - Remove whole `[Illustration…]` blocks, including captions over several lines. Remove `_`. Accept `START OF THE` and `START OF THIS`. Decode as `utf-8-sig`, falling back to `cp1252`.
  - Parts: `k = max(1, round(total / target))`. Cut after the paragraph whose running total is nearest to `total * n / k`, for `n = 1 … k-1`.
  - Sentences come from spaCy's `doc.sents`.
- [ ] **Step 5: Run the tests** (expected: 3 passed), then `python prepare.py 145` and `python prepare.py 2554`. Expected: 88 chapters and 210 parts; 40 chapters and 137 parts.
- [ ] **Step 6: Commit** `feat: clean Gutenberg books and split them into parts`

---

### Task 2: Vocabulary report

**Files:** Create `simplifier/vocabulary.py`. Modify `prepare.py`, `tests/test_core.py`

**Interfaces — produces:** `ARCHAIC: set[str]`, `score(word: str) -> float`, `is_uncommon(word: str) -> bool`, `measure(paragraphs: list[dict]) -> dict` (the `vocabulary` object)

- [ ] **Step 1: Write the failing test**

```python
def test_words_are_ranked_from_hardest():
    result = measure([{"original": ["The forlorn sisters saw a sister in frippery."]}])
    words = [w[0] for w in result["words"]]
    assert words[:2] == ["frippery", "forlorn"]
    assert words.count("sister") == 1 and "sisters" not in words
    assert is_uncommon("whilst") and not is_uncommon("house")
```

- [ ] **Step 2: Run it** (expected: fails), then implement:
  - Download the word list to `data/words/` on first use.
  - Group by spaCy lemma. A lemma's score is the best score among its forms, because some lemmas are odd. Levels: under 2 `very hard`, under 3 `hard`, under 3.3 `uncommon`, otherwise `common`. Score 0 is `not in list` and goes last, because it mixes rare, foreign and misspelled words.
  - Skip names using the rule from your word counter guide: tagged as a name more than half the time and in lowercase less than 10% of the time.
  - `variety` is the average share of different words in windows of 500 words, so long and short books can be compared.
  - `ARCHAIC` holds old words that frequency lists rate as common: thou, thee, thy, thine, ye, hath, hast, doth, dost, whilst, ere, hither, thither, whence, whither, hence, betwixt, nay, 'tis, 'twas, methinks, prithee, wherefore, oft, shalt.
- [ ] **Step 3: Run the tests**, then `python prepare.py 2554`. Expected: totals and the 20 hardest words are printed.
- [ ] **Step 4: Commit** `feat: rank vocabulary by difficulty`

---

### Task 3: Ollama helper and characters

**Files:** Create `simplifier/llm.py`, `simplifier/people.py`. Modify `prepare.py`, `tests/test_core.py`

**Interfaces — produces:**
- `llm.ask(system: str, user: str, schema: dict, think: bool = False) -> dict`, `llm.embed(texts: list[str]) -> np.ndarray` (normalised), both cached in `data/cache.sqlite` under a hash of model, prompt, schema, options and `think`
- `llm.cached(system: str, user: str, schema: dict, think: bool) -> dict | None`: a stored answer, without ever calling Ollama
- `llm.choices(options: list[list[str]]) -> dict`: a schema with the required keys `"1"`, `"2"` and so on, each limited to its own list
- `people.find_forms(text: str) -> list[tuple[str, int]]`, `people.group_forms(forms) -> list[dict]`
- `people.name_marks(sentences: list[str], characters: list[dict]) -> tuple[list, list]`: certain marks, and `[sentence, start, end, [ids]]` for forms that fit more than one person

- [ ] **Step 1: Write the failing tests**

```python
PEOPLE = [{"id": "c1", "name": "Mr. Casaubon", "full_name": "Edward Casaubon", "forms": ["Mr. Casaubon", "Casaubon"]},
          {"id": "c2", "name": "Dorothea", "full_name": "Dorothea Brooke", "forms": ["Dorothea", "Mrs. Casaubon", "Miss Brooke"]},
          {"id": "c3", "name": "Celia", "full_name": "Celia Brooke", "forms": ["Celia", "Miss Brooke"]}]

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
```

- [ ] **Step 2: Run them** (expected: fail), then implement:
  - `ask` allows 3,000 output tokens, or 10,000 with thinking. If a thinking answer comes back empty, because the limit was used up, it asks once more without thinking.
  - `find_forms`: optional title plus one or more capitalised words, counted only when not at the start of a sentence. Keep forms used 5 or more times that are more often capitalised than lowercase. Titles: Mr, Mrs, Ms, Dr, St, Miss, Sir, Lady, Lord, Captain, Colonel, Major, Madame, Uncle, Aunt, Father, Mother, Prince, Princess, Count, Countess.
  - `group_forms`: one call with all forms and counts. The prompt says: group forms of the same person, leave out places and everything else, don't merge people who share a surname, `name` is the form the book uses most, `full_name` uses the book's own spelling and the name the person has when first introduced, and `gender` is given for everyone.
  - Print a warning for every `full_name` containing a word that never occurs in the book, and for every form with 20 or more uses that ended up with nobody.
  - If Ollama can't be reached, stop with: `Ollama is not running. Start it and run the same command again. Finished work is kept.`
- [ ] **Step 3: Run the tests**, then `python prepare.py 2554` and read `data/2554/characters.json`. Expected: Raskolnikov, Rodya and Rodion Romanovitch are one person; Dounia and Avdotya Romanovna are one person; Marmeladov and Sonia are two.
- [ ] **Step 4: Commit** `feat: find and group characters`

---

### Task 4: Short sentences and modern words

**Files:** Create `simplifier/simplify.py`. Modify `prepare.py`, `tests/test_core.py`

**Interfaces:**
- Consumes: `llm.ask`, `vocabulary.score`, `vocabulary.is_uncommon`
- Produces: `pieces(sentence: str) -> list[str]`, `shorten(sentence: str) -> list[str]`, `keeps_content(original: str, new: list[str]) -> bool`, `same_meaning(original: str, new: list[str]) -> tuple[bool, str]`, `accept_word(old: str, new: str) -> bool`, `modern_words(paragraphs: list[dict], forms: set[str]) -> None` (fills `words`)

- [ ] **Step 1: Write the failing tests**

```python
def test_speech_and_narration_are_separate_pieces():
    s = "“Come, mamma,” Dounia whispered in dismay; “we are distressing him.”"
    assert len(pieces(s)) == 3 and "".join(pieces(s)) == s
    assert shorten(s) == [s]        # no piece is too long, so Ollama isn't asked

def test_bad_rewrites_are_refused():
    original = "The old man, who had lost his son in the war, walked slowly to the gate."
    assert keeps_content(original, ["The old man had lost his son in the war.", "He walked slowly to the gate."])
    assert not keeps_content(original, ["The man walked."])
    assert not keeps_content(original, ["The old man had lost his son in the war.", "He walked slowly to the gate.",
                                        "Love, vanity and money ruined marriage in those days."])
    assert accept_word("forlorn", "sad") and not accept_word("sad", "forlorn")
```

- [ ] **Step 2: Run them** (expected: fail), then implement:
  - `pieces` cuts at `“` and `”`, but only where the quote starts the sentence or follows a comma, colon, semicolon or dash. A quoted word inside narration, as in `were unquestionably “good:”`, is not speech. `shorten` sends only pieces over 20 words, without their quote marks, and puts the answer back in place: the marks return, the first new sentence follows the text before it, and the text after the piece follows the last one.
  - System prompt:

```text
You split one long sentence into several short ones for readers with a short attention span.
Rules:
- Every new sentence has at most 18 words and is a complete sentence with its own subject and verb. No fragments.
- Repeat the subject (a name, he, she, it, they) when a new sentence needs one.
- Keep the author's words, facts and order. Do not explain, comment, summarise or leave anything out.
Example: "The old man, who had lost his son in the war, and whose house stood empty, walked slowly to the gate, hoping for a letter." ->
["The old man had lost his son in the war.", "His house stood empty.", "He walked slowly to the gate.", "He was hoping for a letter."]
```

  - `keeps_content` compares content-word lemmas: at least 70% of the original's must remain, and at most 30% of the new ones may be new. This is the cheap first check.
  - Then `same_meaning` asks the model, with the prompt below and the answer fields `original_says`, `new_says`, `problem`, `same`, in that order.
  - If either check fails, ask `shorten` once more and add: `A first try was wrong: <problem> Avoid this mistake.` If that fails too, keep the original words and cut only at semicolons. Count these cases.

```text
You compare an original sentence from a novel with a version split into short sentences. Decide whether the meaning is the same.
It is NOT the same if: a different person does something, a "not" or "never" was lost or added, a condition or cause changed, a fact is missing, or something was invented.
These are fine: more sentences, a repeated subject, simpler grammar, old words that stayed.
First write in one short line each what the original says and what the new version says about who does what. Then name the problem, or leave it empty. Then decide.
```

  - For speech, add this to the prompt: `The text is what a character says aloud. Keep it as direct speech with I, you and we, exactly as this character would say it. Do not add quotation marks.`
  - `modern_words` numbers the uncommon words like `[3:word]` across a block of paragraphs of up to 400 words and asks for one replacement of one or two everyday words in the same grammatical form, or the same word if nothing fits. Accept if it is at most three words and its rarest word scores at least 0.5 higher than the old one. Skip name forms.
- [ ] **Step 3: Run the tests**, then `python prepare.py 2554 --parts 3` and `python prepare.py 145 --parts 3`. Expected: each prints how many pieces were split and how many kept, plus ten before/after pairs. Read all twenty. No accepted pair may reverse the meaning. If one does, adjust the prompts before going on.
- [ ] **Step 4: Commit** `feat: shorten sentences and modernise words`

---

### Task 5: Who is who

**Files:** Modify `simplifier/people.py`, `prepare.py`, `tests/test_core.py`

**Interfaces — produces:** `needs_speaker(paragraph: str) -> bool`, `mark_people(book: dict, characters: list[dict], part_limit: int | None) -> None` (fills `marks` for both texts, and `speaker`)

- [ ] **Step 1: Write the failing test**

```python
def test_only_speech_without_a_speaker_needs_one():
    assert needs_speaker("“No!”")
    assert needs_speaker("“This goes on in the next paragraph.")
    assert not needs_speaker("“No!” cried John.")
    assert not needs_speaker("“I am ill,” he muttered, “very ill.”")
    assert not needs_speaker("He went home.")
```

- [ ] **Step 2: Run it** (expected: fails), then implement:
  - `needs_speaker`: there is an opening quote mark, and the text outside the quotes has no speech verb (said, asked, cried, replied, answered, returned, exclaimed, whispered, muttered, murmured, added, observed, remarked, continued, began, repeated, inquired, shouted, called, declared, interrupted, went on, wept, sobbed, sighed, groaned, screamed, yelled, roared, laughed, begged, urged, stopped).
  - Numbered in the text: `he him his she her hers`; `the|this|that` plus up to two words plus a person noun (man, woman, girl, boy, lady, gentleman, fellow, doctor, priest, clergyman, servant, landlady, landlord, officer, student, stranger, child, widow, banker); unsure name forms; and `[n:SPEECH]` before each paragraph that needs a speaker.
  - One call covers consecutive paragraphs of one chapter until 20 numbers are reached, with the three paragraphs before them as context. The answer uses `llm.choices`, so every number gets an answer. The options are the characters named in that chapter plus `unknown`, limited by gender: `he/him/his` can't be a woman and `she/her/hers` can't be a man. In my trial this rules out 4 of 5 mistakes.
  - The prompt explains possessives: `For [n:his] and [n:her] choose the owner: in "his mother" it is the son, not the mother.`
  - Ask only about the original text, with thinking on. `unknown` is not stored.
  - The short text inherits the answers. For each original sentence, call `shorten` again (it is cached) to get its short sentences. If all `he/him/his` marks in the original sentence are the same character, every `he/him/his` in its short sentences gets that character, and the same goes for `she/her/hers`. Descriptions are matched by their exact text. Anything else stays unmarked. Names are found again with `name_marks`.
- [ ] **Step 3: Run the tests**, then `python prepare.py 2554 --parts 3`. Expected: 30 random marks are printed with their sentence. Check them by hand and write the share that is right into the README.
- [ ] **Step 4: Commit** `feat: resolve pronouns, descriptions and speakers`

---

### Task 6: Summaries and the spoiler-free search

**Files:** Create `simplifier/search.py`. Modify `simplifier/simplify.py`, `prepare.py`, `tests/test_core.py`

**Interfaces — produces:**
- `simplify.summarise(chapter_text: str) -> str`
- `search.build_chunks(book: dict) -> list[dict]`: `{"first": int, "last": int, "text": str}`, at most 2,000 characters
- `search.passages(chunks, vectors, query_vector, forms: list[str], limit: int) -> list[dict]`
- `search.who_is(book_id: str, name: str, paragraph: int) -> dict`: `{"first_seen": int | None, "answer": str}`

- [ ] **Step 1: Write the failing test**

```python
def test_who_is_never_sees_later_text():
    texts = ["John is a baker.", "Mary sings.", "John buys bread.", "John is the murderer."]
    chunks = [{"first": i, "last": i, "text": t} for i, t in enumerate(texts)]
    vectors = np.ones((4, 2), dtype=np.float32)
    found = passages(chunks, vectors, np.ones(2), ["John"], limit=2)
    assert [c["first"] for c in found] == [0, 1, 2]
    assert passages(chunks, vectors, np.ones(2), ["John"], limit=0) == chunks[:1]
```

- [ ] **Step 2: Run it** (expected: fails), then implement:
  - `passages` first keeps only chunks with `last <= limit`. From those it takes the first two and the last three that contain one of the forms, plus the three with the best vector score, without duplicates, in story order.
  - Chunks never cross a part boundary. They use the original text.
  - `who_is` uses the start of the reader's part as the limit if the name already appears before it, and otherwise the clicked paragraph itself. In that second case, paragraphs of the current part up to the clicked one are used directly instead of whole chunks. This makes answers repeatable, so the cache works.
  - The prompt asks for two or three plain sentences, using only the passages, and says to answer "The story has not explained this yet." if they don't help. It never contains the book's title or author.
  - If the answer names a character whose forms don't appear in the text up to the limit, return that same fixed sentence instead.
  - The prompt also says: state only what a passage says directly about this person, and leave a detail out if it is not certain that it is about them.
  - `who_is` looks for the prepared answer first, with `llm.cached(..., think=True)`. If there is none, it calls `ask` without thinking, because a reader shouldn't wait over a minute.
  - The last preparation step calls `who_is` for every character in `characters.json`, in every part where they appear. These answers land in the cache, so readers get them at once, even without Ollama.
  - Summaries: 80 to 120 words, short sentences, only everyday words, present tense, from that chapter only.
- [ ] **Step 3: Run the tests**, then `python prepare.py 2554 --parts 3`. Read the summary and three character notes. Expected: nothing from later chapters.
- [ ] **Step 4: Commit** `feat: add summaries and spoiler-free character notes`

---

### Task 7: The reader page

**Files:** Create `app.py`, `static/index.html`, `static/reader.html`, `static/reader.js`, `static/style.css`, `static/fonts/`

**Interfaces — produces:**
- `GET /api/books` → id, title, author, vocabulary numbers without the word list
- `GET /api/books/{id}` → chapters, characters, vocabulary
- `GET /api/books/{id}/parts/{n}` → `{"first": int, "chapter": int, "paragraphs": [...]}`, with parts numbered from 0 through the whole book
- JavaScript: `render(paragraph, settings) -> HTMLElement`, `settings` saved in `localStorage` under `settings`, and the position under `position:<id>` as a paragraph number

- [ ] **Step 1: API and library page.** The library shows one card per book: title, author, reading time at 200 words per minute, unique words, variety and share of hard words, with a link to the ranked word list.
- [ ] **Step 2: Render text.** Every word is a `<span class="w">`. Order: choose the text (`short` or `original`), apply marks, then replacements from `words`. Keep a capital first letter, and correct "a"/"an" in front of a replaced word. The speaker goes after the first closing quote mark as `, John said.`, or at the end of the paragraph if there is none.
- [ ] **Step 3: Reading help menu**

| Setting | Original | Easier | Easiest |
|---|---|---|---|
| Short sentences | off | on | on |
| Modern words | off | off | on |
| Short paragraphs (a break after every 4 sentences) | off | on | on |
| Add missing speakers | off | on | on |
| Names: as written / hover / always the same name | as written | hover | same name (hover also works) |

  `Easier` is the default. Changing one switch sets the preset label to "My own".

- [ ] **Step 4: Look menu**, all as CSS variables:

| Setting | Values (default first) |
|---|---|
| Theme | Cream `#FBF3E0`/`#222222`, White `#FFFFFF`/`#1A1A1A`, Grey `#D9D9D6`/`#1A1A1A`, Dark `#161616`/`#E8E3D9`, Black and yellow `#000000`/`#FFE600` |
| Font | Atkinson Hyperlegible, Georgia, Arial, OpenDyslexic |
| Size | 20 px, from 16 to 48 |
| Line height | 1.6, from 1.4 to 2.4 |
| Letter / word spacing | 0, up to 0.12 em / 0.16 em |
| Line width | 65 characters, from 40 to 80 |
| Layout | Pages, Scrolling |
| Focus mode | Off, On (other paragraphs at 35% opacity) |

  Fonts are the woff2 files from Fontsource (SIL Open Font License), stored locally together with their licence files.

- [ ] **Step 5: Pages.** CSS columns with the column width equal to the page width, moved with `scrollLeft`. Arrow keys, Page Up/Down, buttons and swipe turn pages. After any setting changes, return to the saved paragraph. Text is left-aligned. Buttons are at least 44 px with visible focus. No animation under `prefers-reduced-motion`.
- [ ] **Step 6: Hover.** Marked people have a dashed underline and replaced words a dotted one. The bubble shows the full name, or the original word. It also opens on keyboard focus and on tap.
- [ ] **Step 7: Chapter summary** sits behind a button at the start of each chapter labelled "Summary (tells you what happens in this chapter)".
- [ ] **Step 8: Check in the browser** with `uvicorn app:app --reload`: every preset, every theme, 48 px text in a 400 px wide window (nothing cut off), and a reload in the middle of a part (same paragraph). Take screenshots.
- [ ] **Step 9: Commit** `feat: add the reader`

---

### Task 8: Dictionary and "who is this"

**Files:** Create `simplifier/dictionary.py`. Modify `app.py`, `static/reader.js`, `static/style.css`, `tests/test_core.py`

**Interfaces — produces:** `define(word: str) -> dict` (`{"word", "sound", "meanings": [[part of speech, text]]}`), `GET /api/define?word=`, `GET /api/books/{id}/who?name=&paragraph=`

- [ ] **Step 1: Write the failing test**

```python
def test_dictionary_finds_base_forms():
    assert define("sisters")["word"] == "sister"
    assert define("acquiesced")["meanings"][0][0] == "verb"
    assert define("whilst")["meanings"] == []
```

- [ ] **Step 2: Run it** (expected: fails), then implement with `wn.Wordnet("oewn:2025+", lemmatizer=Morphy(...))`. Download the data into `data/wordnet` on first use. Prefer entries that aren't capitalised, so "sisters" doesn't open the nun, and return at most three meanings.
- [ ] **Step 3: Popup.** A click on a word opens it with the dictionary entry and the original word if it was replaced. If there is no entry but there is a replacement, show "Here it means: …". A click on a person, or any selected text, shows "Who or what is this?", which calls `who` with the paragraph number. While waiting: "Looking back through the story…". Under every answer: "Written by AI from the story so far. It can be wrong." Escape closes it, and only one is open at a time.
- [ ] **Step 4: Check in the browser:** "forlorn", "whilst", Raskolnikov on page 1 and in part 3, and the selected text "Hay Market".
- [ ] **Step 5: Commit** `feat: add dictionary and character lookup`

---

### Task 9: Audio

**Files:** Create `simplifier/speech.py`. Modify `app.py`, `static/reader.js`

**Interfaces — produces:** `speak(text: str, voice: str) -> Path` (a WAV in `data/audio/`, named by a hash of voice and text), `GET /api/speak?text=&voice=`

- [ ] **Step 1: Implement** with `Kokoro("models/kokoro-v1.0.int8.onnx", "models/voices-v1.0.bin").create(text, voice=voice, lang="en-us")`. Voices offered: `af_heart`, `am_michael`, `bf_emma` and `bm_george` (the last two with `en-gb`). Limit `text` to 1,000 characters.
- [ ] **Step 2: Listen button.** Plays the visible version sentence by sentence, requests the next sentence while one plays, highlights the current sentence with a background and an underline, and turns the page when needed. Speed 0.7 to 1.5 uses `playbackRate`, so nothing is generated twice. Space pauses.
- [ ] **Step 3: Popup buttons** "Hear the word" and "Hear the meaning".
- [ ] **Step 4: Check in the browser:** a full page plays without gaps, a page turn follows, and both popup buttons work.
- [ ] **Step 5: Commit** `feat: add audio`

---

### Task 10: First full book

**Files:** Create `README.md`

- [ ] **Step 1:** Prepare *Alice's Adventures in Wonderland* first: `python prepare.py 11`, check `data/11/characters.json` by hand, and run it again without a limit. Expected: 12 chapters, 17 parts, about 5 hours. `prepare.py` prints the step, the progress and the estimated time left.
- [ ] **Step 2:** Read one part from the beginning, the middle and the end in the browser at "Easiest". Note wrong names, lost meaning and odd words. Fix prompts only for mistakes that repeat. *Crime and Punishment* (about 41 hours) comes after that.
- [ ] **Step 3:** Write the README: install (including the two Kokoro file downloads), prepare a book, correct characters, start the reader, known limits, and credits (Project Gutenberg, FrequencyWords CC BY-SA 4.0, Open English WordNet CC BY 4.0, Kokoro Apache-2.0, fonts OFL).
- [ ] **Step 4:** Run `python -m pytest -q` (expected: all pass) and commit `docs: add README`

## Later, if you want it

Pre-made audio for whole books, more languages, marking letters and verse, an admin page.
