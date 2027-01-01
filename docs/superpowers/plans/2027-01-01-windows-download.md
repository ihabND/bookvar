# Bookvar for Windows: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One installer with which somebody who isn't a programmer can read the four prepared novels on Windows, without AI, an account or the internet.

**Architecture:** A book becomes one `.bookvar` file that holds its text, character notes and answered questions in readable form. A setting `NO_AI` makes the app read only those files. A small starter runs the app in Python's own folder and shows it in an Edge window. A build script puts everything into one folder, and Inno Setup turns it into an installer.

**Tech stack:** Python 3.13.15 (the embeddable package for the installer), FastAPI, plain JavaScript, Microsoft Edge, Inno Setup 6.7.1 (already on GitHub's `windows-2025` machines), GitHub Actions.

**Spec:** `docs/superpowers/specs/2027-01-01-windows-download-design.md`

## Global constraints

- Work on a local branch `windows-download` made from `main`. **Ask the user before every push, tag, release and application.**
- The full version with AI keeps working as it does now. All existing tests stay green.
- No prompt, schema or text order that goes to a model changes. Otherwise the stored answers no longer match.
- One saved question for every 7,000 words of a book, rounded up: *Alice* 4, *Jekyll and Hyde* 4, *A Portrait* 13, *Crime and Punishment* 30.
- The reader never uses the internet and listens only on 127.0.0.1, port 27182.
- Nothing is written into the program folder while reading. Notes and added books are in `%LOCALAPPDATA%\Bookvar`.
- The installer is in English and needs no admin password.
- Only Task 6 asks a model. Ask the user first.
- Simple code, lines up to 120 characters, `ruff` clean. Tests must also pass on Ubuntu, where GitHub runs them.

## Review focus

1. The Windows user name has a letter such as Č: the app opens and the voice speaks. (Tasks 1 and 8)
2. A book file is cut off, is another kind of ZIP, or was changed by somebody: a clear message, and no book is changed. (Tasks 2 and 7)
3. Another program uses port 27182: a clear message, and its page is not shown as Bookvar. (Task 7)
4. The reader double-clicks the icon twice, or a book file while Bookvar is open: one app, one more window at most. (Task 7)
5. An update is installed while Bookvar is open: the installer asks to close it, and the notes are still there afterwards. (Task 9)

## Files

| File | What it does |
|---|---|
| `simplifier/book_file.py` (new) | Writes, checks and adds `.bookvar` files |
| `simplifier/saved.py` (new) | Finds saved notes and questions of a book |
| `export.py` (new) | Makes a book file from a prepared book |
| `questions/<number>.json` (new) | The approved questions, replaces `demo/examples.json` |
| `windows/start.py` (new) | The starter |
| `windows/build.py`, `windows/parts.json`, `windows/requirements-reader.txt` (new) | Put the program folder together |
| `windows/bookvar.iss`, `.github/workflows/installer.yml` (new) | The installer and its build on GitHub |
| `static/licences.html` (new) | All parts and their licences |
| `settings.py`, `search.py`, `llm.py`, `dictionary.py`, `speech.py`, `app.py`, `make_demo.py` | Learn the mode without AI |
| `static/index.html`, `static/reader.html`, `static/reader.js`, `static/admin.js` | The pages for it, and the export button |

---

### Task 1: Try-out on a clean Windows

Throwaway work outside the repository, in `D:\Programiranje\Moje\bookvar-tryout`. Nothing of it is kept except the answers.

- [ ] **Step 1:** Unpack `https://www.python.org/ftp/python/3.13.15/python-3.13.15-embed-amd64.zip` into `python\`, install the packages of `requirements.txt` without `spacy`, `en_core_web_sm`, `mcp`, `pytest` and `ruff` into `python\Lib\site-packages`, and add that folder to `python313._pth`. Copy the app, `static`, `models` and `demo-data`. Where `app.py` needs spaCy through `admin`, take that import out of the copy.
- [ ] **Step 2:** Write a throwaway starter: uvicorn in a thread with its own log file, then Edge with `--app=http://127.0.0.1:27182/ --user-data-dir=<folder> --no-first-run --no-default-browser-check --disable-background-mode`, then wait for the Edge process to end.
- [ ] **Step 3:** Run it on this computer from a folder named `Čitač knjiga`. Expected: the voice closes the app. Then apply the relative path from Task 8, Step 3. Expected: the voice speaks.
- [ ] **Step 4:** Ask the user to turn on Windows Sandbox and restart. Start a sandbox with `<Networking>Disable</Networking>` and the folder mapped read-only, copy it inside, and run it.
- [ ] **Step 5:** Write the answers into section 2 of the spec: Is `msvcp140.dll` or another file missing? Does the Edge process end when the window closes, also when another Edge window is open? Is Edge in the sandbox? How big is the folder?
- [ ] **Step 6:** Show the user the result. If Edge doesn't end reliably, change Task 7 before going on: the page then tells the app every 5 seconds that it is open, and the app stops 30 seconds after the last message.

### Task 2: The book file

**Files:** Create `simplifier/book_file.py`, `simplifier/saved.py`, `tests/test_book_file.py`. Modify `tests/conftest.py`.

**Interfaces, produced:**
```python
# simplifier/book_file.py
FORMAT = 1
NAMES = {"info.json", "book.json", "characters.json", "notes.json", "questions.json"}
MOST_BYTES = 50_000_000                                  # all files together, unpacked
class BadBookFile(Exception): ...                        # the message is for the reader
def write_book_file(info: dict, folder: Path, target: Path) -> Path   # folder holds the other four files
def read_book_file(path: Path) -> dict[str, bytes]       # checked, or BadBookFile
def add_book_file(path: Path, data: Path) -> int         # unpacks into data/<id>/, returns the id
# simplifier/saved.py
def note(book_id: str, person_id: str, part_start: int) -> str | None
def questions(book_id: str, read: int | None) -> dict    # {"questions": [{"paragraph", "question"}], "next": int | None}
def answer(book_id: str, question: str) -> dict | None   # {"answer", "quotes"}
```

The files inside:
- `info.json`: `{"format": 1, "id": 2554, "title": "…", "author": "…", "made": "2027-01-08T10:00:00"}`
- `notes.json`: `{"<person id>": {"<first paragraph of the part>": "<answer>"}}`. `search.who_is` gives one answer per person and part, so this is complete.
- `questions.json`: `[{"paragraph": 1369, "question": "…", "answer": "…", "quotes": [{"paragraph": 1290, "text": "…"}]}]`
- `book.json` and `characters.json` as they are today.

- [ ] **Step 1:** Add a fixture `tiny_book_file` to `conftest.py`. It writes the tiny book with one note (`c1`, part 4, "Anna finds things.") and three questions at paragraphs 2, 5 and 9 as `Tiny.bookvar`.
- [ ] **Step 2: Write the failing tests**

```python
def test_a_book_file_brings_everything(tiny_book_file, tmp_path):
    assert book_file.add_book_file(tiny_book_file, tmp_path) == 1
    assert {p.name for p in (tmp_path / "1").iterdir()} == book_file.NAMES

@pytest.mark.parametrize("damage, message", [
    (cut_in_half, "damaged"), (not_a_zip, "damaged"), (without("notes.json"), "damaged"),
    (with_extra("../evil.py"), "damaged"), (with_extra("run.exe"), "damaged"), (with_bytes(50_000_001), "too large"),
    (with_format(2), "newest Bookvar"), (with_id("../../x"), "damaged"), (with_part_outside_the_text, "damaged")])
def test_a_bad_file_changes_nothing(tiny_book_file, tmp_path, damage, message):
    book_file.add_book_file(tiny_book_file, tmp_path)
    before = fingerprints(tmp_path)
    with pytest.raises(book_file.BadBookFile, match=message):
        book_file.add_book_file(damage(tiny_book_file), tmp_path)
    assert fingerprints(tmp_path) == before

def test_questions_wait_for_the_reader(added_book):
    assert saved.questions("1", 1) == {"questions": [], "next": 2}
    assert [q["paragraph"] for q in saved.questions("1", 5)["questions"]] == [5, 2]   # the newest first
    assert saved.questions("1", 5)["next"] == 9
    assert saved.questions("1", None)["next"] is None                                 # the demo shows all three
```
Move `fingerprints` from `test_demo.py` to `conftest.py`.

- [ ] **Step 3:** Run `.venv\Scripts\python -m pytest -q tests/test_book_file.py`. Expected: fails, the modules don't exist.
- [ ] **Step 4:** Implement both files. Add a size check from the ZIP's list and again while unpacking, because the list can lie. Unpack into `data/<id>.new`, check everything, then replace the old folder, so that a failure leaves the old book. Messages: "This book file is damaged. Please download it again.", "This book file is too large.", "This book needs the newest Bookvar."
- [ ] **Step 5:** Run the tests again, then all tests. Expected: all pass. Commit: `feat: book files that hold a whole prepared book`

### Task 3: The app without AI

**Files:** Modify `simplifier/settings.py`, `search.py`, `llm.py`, `dictionary.py`, `app.py`, `tests/test_demo.py`. Create `tests/test_no_ai.py`.

**Interfaces, produced:**
- `settings.VERSION = "1.0.0"`, `settings.NO_AI` (true if `DEMO=1` or `NO_AI=1`), `settings.DICTIONARY` (from `DICTIONARY_FOLDER`, otherwise `DATA / "wordnet"`).
- `search.ready_books() -> list[int]`: folders with `info.json` if `NO_AI`, otherwise with `vectors.npy`.
- `GET /api/settings` → `{"app": "Bookvar", "version": "1.0.0", "ai": bool, "demo": bool}`
- `GET /api/books/{id}/questions?read=<paragraph>` → `saved.questions(...)`. The demo ignores `read`.

- [ ] **Step 1: Write the failing tests.** Both start a real server with `OLLAMA_HOST=127.0.0.1:9`, like `test_demo.py` does. Move its start and stop into a fixture `start_server(settings: dict) -> httpx.Client` in `conftest.py`.

```python
def test_the_reader_works_without_ai(reader):     # NO_AI=1, one added book
    assert reader.get("/api/settings").json() == {"app": "Bookvar", "version": VERSION, "ai": False, "demo": False}
    assert [b["title"] for b in reader.get("/api/books").json()] == ["Tiny"]
    assert reader.get("/api/books/1/who", params={"name": "Anna", "paragraph": 6}).json()["answer"] == "Anna finds things."
    assert reader.get("/api/books/1/questions", params={"read": 1}).json() == {"questions": [], "next": 2}
    saved = reader.post("/api/books/1/ask", json={"question": "Who found it?", "paragraph": 5})
    assert saved.json() == ANSWER
    assert reader.post("/api/books/1/ask", json={"question": "What else?", "paragraph": 5}).status_code == 404
    assert reader.get("/api/admin/books").status_code == 404

def test_the_reader_does_not_load_spacy():
    code = "import app, sys; sys.exit('spacy' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], env=os.environ | {"NO_AI": "1"}).returncode == 0
```
Change `test_demo.py` to the same files: `/api/settings` has `"demo": True`, and all questions appear whatever `read` is.

- [ ] **Step 2:** Run them. Expected: fail.
- [ ] **Step 3:** Implement. In `search.who_is`, everything up to `first_seen` stays; with `NO_AI`, a person's answer then comes from `saved.note`, and other text raises `llm.NotAvailable("This needs an AI model.")`. Import `admin` in `app.py` only if `not settings.NO_AI`. Remove the read-only branch from `llm.open_cache`, which nothing needs any more; `refuse_if_offline` stays as a safety net and uses `settings.NO_AI`.
- [ ] **Step 4:** Run all tests and `ruff check .`. Commit: `feat: read prepared books without any AI model`

### Task 4: The pages without AI

**Files:** Modify `static/index.html`, `static/reader.html`, `static/reader.js`.

**Consumes:** `/api/settings` and `/api/books/{id}/questions` from Task 3.

- [ ] **Step 1:** Library page: "Manage books" only with `ai`, the demo notice only with `demo`. New line at the bottom: a link "Licences" and the version.
- [ ] **Step 2:** `explain()`: without `ai`, no button "Who or what is this?", and no lookup for selected text that isn't a person. The toolbar button `#ask` appears without `ai` only if one single word is selected, because then the dictionary can help.
- [ ] **Step 3:** Replace `showExamples` with `showSaved()`. It runs when the panel opens and at the end of `showPlace()`, and asks for `read = returnTo?.read ?? lastRead()`. It shows the first three as buttons and the rest under `<details>` "Earlier questions", grouped by chapter. If there are none yet: "The first question appears in Chapter 3." If `demo`: all of them, without `<details>`. Ignore a reply that arrives after a newer one.
- [ ] **Step 4:** Texts. Question panel without `ai`: "These questions were answered beforehand. More appear as you read." Notes panel without `ai` and `demo`: "Saved on this computer. Updates keep them."
- [ ] **Step 5:** Check with Playwright against a real server with `NO_AI=1` and the four novels. For each novel, open 10 places spread over the book, click a person, a pronoun and a plain word, select a sentence, and open the question panel. Expected: no reply with status 400 or higher, no error in the console, no text "demo" or "full version". Then check the full version once: typing a question is still possible.
- [ ] **Step 6:** Commit: `feat: a reader that shows only what works without AI`

### Task 5: Export

**Files:** Create `export.py`, `tests/test_export.py`, `questions/*.json`. Modify `make_demo.py`, `simplifier/admin.py`, `static/admin.js`. Delete `demo/examples.json`.

**Interfaces, produced:**
- `export.make(book_id: str, target: Path) -> Path` collects the notes of everybody in `people_in` for every part (today `make_demo.use_everything`), answers `questions/<id>.json`, and calls `write_book_file`.
- `class NotReady(Exception)`; command `python export.py 2554 [--to books]`; route `POST /api/admin/books/{number}/export` → the file as a download.

- [ ] **Step 1: Write the failing tests**

```python
def test_an_exported_book_gives_the_same_notes(tiny_book, recorded_answers, tmp_path):
    expected = {(c, n): search.who_is("1", c, n)["answer"] for c in ("c1", "c2") for n in (3, 7, 11)}
    add_and_switch_to_no_ai(export.make("1", tmp_path))
    assert {key: search.who_is("1", *key)["answer"] for key in expected} == expected

def test_a_book_that_must_not_be_shared_is_refused(tiny_book, tmp_path): ...
    # text contains "Project Gutenberg" -> NotReady, match="Project Gutenberg"
    # own text without "public": True   -> NotReady, match="free of copyright"
    # no vectors.npy                    -> NotReady, match="not prepared"

def test_a_question_without_an_answer_is_named(tiny_book, unanswered, tmp_path): ...
    # NotReady, and the message contains the question
```
- [ ] **Step 2:** Run them (fail), implement, run again (pass).
- [ ] **Step 3:** Turn the eight questions of `demo/examples.json` into `questions/11.json`, `43.json`, `2554.json` and `4217.json`: `[{"paragraph": 51, "question": "…"}]`.
- [ ] **Step 4:** `make_demo.py` now makes its books with `export.make(...)` and adds them to `demo-data`, next to the dictionary. Its rule for which books are free stays.
- [ ] **Step 5:** Button "Export book file" next to "Read" in `admin.js`, only for finished books. The reason for a refusal appears in the card.
- [ ] **Step 6:** Export the four novels and compare them with today's demo. Expected: all 1,176 notes are the same, and no model is called (`llm.usage["calls"] == 0`).
- [ ] **Step 7:** All tests, `ruff`, commit: `feat: export a prepared book as one file`

### Task 6: The questions

**Files:** Modify `questions/*.json`.

- [ ] **Step 1:** Write suggestions: 6 for *Alice*, 6 for *Jekyll and Hyde*, 18 for *A Portrait*, 40 for *Crime and Punishment*. The eight existing ones are among them. Spread them evenly over the whole book. Each one asks something the text has answered by that paragraph, and doesn't hint at anything later. One or two per novel ask for something that isn't known yet, such as "Does Raskolnikov go to prison?", because they show the protection against spoilers.
- [ ] **Step 2:** Show them to the user novel by novel, each with its chapter and the sentence that answers it. Keep what they approve.
- [ ] **Step 3:** Ask for permission, then let Claude Haiku answer them (up to 70 questions, about 5,500 tokens each, so roughly 390,000 tokens of the Claude plan). Ollama must run for the search.
- [ ] **Step 4:** Check every answer against the text: is it right, do the quotes support it, does it give away something later? Give the user the list, with the doubtful ones first.
- [ ] **Step 5:** Keep 4, 4, 13 and 30. If a novel has fewer good ones, keep fewer. Export the four files and commit: `feat: questions for the four novels`

### Task 7: The starter

**Files:** Create `windows/start.py`, `tests/test_windows_start.py`.

**Interfaces, produced:**
```python
PORT = 27182
PROGRAM = Path(__file__).resolve().parent                # the build puts start.py at the top of the program folder
HOME = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Bookvar"
def who_answers(port: int) -> Literal["bookvar", "other", None]
def add_included(books: Path, data: Path) -> None        # adds a missing book, or one with a newer "made"
def find_edge() -> Path | None
def window_command(edge: Path, port: int, profile: Path) -> list[str]
def main(arguments: list[str]) -> int                    # [], ["x.bookvar"] or ["--check"]
```
The tests use `from windows import start`.

- [ ] **Step 1: Write the failing tests**

```python
def test_it_knows_who_uses_the_port(...): ...
    # free port -> None; http.server -> "other"; something that never replies -> "other" within 3 seconds; the app -> "bookvar"
def test_included_books_are_added_once(...): ...
    # missing -> added; same "made" -> files untouched (mtime); older "made" on disk -> replaced; newer on disk -> kept
def test_a_bad_book_file_is_explained_and_the_app_still_opens(...): ...
    # show_message called once with the text of BadBookFile, open_window called once
def test_another_program_on_the_port(...): ...
    # show_message called once, open_window never
def test_a_second_start_only_opens_a_window(...): ...
    # who_answers -> "bookvar": no server is started, open_window called once
```
- [ ] **Step 2:** Run them (fail), then implement. The values that matter:
  - Before `import app`: `os.chdir(PROGRAM)`, `NO_AI=1`, `DATA_FOLDER=HOME/books`, `DICTIONARY_FOLDER=PROGRAM/dictionary`.
  - `uvicorn.Server` runs in a thread with `log_config=None`. Python's `logging` writes to `HOME/bookvar.log`, at most 1 MB. Uvicorn's own setup fails without a console.
  - A book file is added before the window opens. If its book is open already, the new version appears at the next start.
  - Messages use `MessageBoxW` through `ctypes`, loaded only when needed, so that the tests run on Ubuntu. The embeddable Python has no tkinter.
  - Without Edge: `webbrowser.open`, and the message "Bookvar is open in your browser. Click OK to stop it."
  - Port taken: "Bookvar can't start, because another program uses its place (port 27182). Restart the computer and try again."
  - A named mutex `BookvarRunning` exists while the app runs, for the installer.
  - `--check` opens no window. It checks for every included book a note, the questions and one answer, then one word and one spoken sentence that is new each time (finished recordings are kept in TEMP and would hide a broken voice), prints what it did, and returns 0 or 1.
- [ ] **Step 3:** All tests, `ruff`, commit: `feat: start Bookvar in its own window`

### Task 8: The program folder

**Files:** Create `windows/build.py`, `windows/parts.json`, `windows/requirements-reader.txt`, `static/licences.html`, `static/icon.ico`, `tests/test_windows_build.py`. Modify `simplifier/speech.py`, `.gitignore` (`build/`).

`parts.json` holds an address and a SHA-256 for each part, and the build stops if one differs:

| Part | Address | SHA-256 |
|---|---|---|
| Python | `https://www.python.org/ftp/python/3.13.15/python-3.13.15-embed-amd64.zip` | compute once, compare with the one on python.org |
| Voice | `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx` | `6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb` |
| Voices | same folder, `voices-v1.0.bin` | `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d` |
| Dictionary | `https://en-word.net/static/english-wordnet-2025-plus.xml.gz` | `31f4af16c54b532fd5484d4cc33aee588a31bb5b70683ae8197842fde5b586bc` |
| Four novels | the GitHub release `books-1` | from Task 6 |

- [ ] **Step 1: Write the failing tests**

```python
def test_the_reader_uses_the_same_versions():     # every line of requirements-reader.txt is also in requirements.txt
def test_a_changed_part_stops_the_build(tmp_path): ...   # wrong SHA-256 -> SystemExit, and no file is left behind
def test_every_part_is_on_the_licence_page(): ...        # every package, both voice parts, dictionary, word list, fonts, Python
def test_the_voice_gets_a_relative_path(monkeypatch): ...
    # data folder "C:/Users/Č/x/espeak-ng-data", current folder "C:/Users/Č" -> the argument for eSpeak is ASCII
```
- [ ] **Step 2:** Implement `build.py [--books <folder>]`. It writes `build/Bookvar/` with `python/`, `start.py`, `app.py`, `simplifier/`, `static/`, `models/`, `dictionary/`, `books/` and `licences/`. `requirements-reader.txt` has `fastapi`, `uvicorn`, `ollama`, `httpx`, `wn`, `numpy`, `kokoro-onnx`, `soundfile` and `opentelemetry-sdk`, and `msvc-runtime`, whose `msvcp140.dll` and `msvcp140_1.dll` go next to `python.exe`. Of `opentelemetry-sdk` only what `tracing.py` imports at the start is needed. The dictionary is made with `wn.add(...)` and keeps only `wn.db`. Licence texts come from each package's own folder.
- [ ] **Step 3:** In `speech.py`, before `Kokoro` is made and only if the path isn't ASCII, replace `EspeakAPI._data_path_argument` of `phonemizer.backend.espeak.api` with a function that returns `os.path.relpath(data_path).encode()`. Setting the path in `EspeakConfig` is not enough, because phonemizer makes it absolute again.
- [ ] **Step 4:** Licence page: each part with its licence and link. The voice section says that the installer as a whole follows the GPL 3, and links to the source code of this version.
- [ ] **Step 5:** Build, copy the folder to `Čitač knjiga`, set `TEMP` and `LOCALAPPDATA` to folders with a Č too, and run `python\python.exe start.py --check`. Expected: exit code 0.
- [ ] **Step 6:** Run the same in Windows Sandbox without internet. Expected: exit code 0, then a novel opens in its window and is read aloud.
- [ ] **Step 7:** All tests, `ruff`, commit: `feat: build the Windows reader as one folder`

### Task 9: The installer

**Files:** Create `windows/bookvar.iss`, `.github/workflows/installer.yml`.

- [ ] **Step 1:** `bookvar.iss` with these values:
  - `PrivilegesRequired=lowest`, `DefaultDirName={autopf}\Bookvar`, `ArchitecturesAllowed=x64compatible`, `MinVersion=10.0`, `AppMutex=BookvarRunning`, `OutputBaseFilename=Bookvar-Setup`, a fixed `AppId`, and the version from `settings.VERSION`.
  - Start menu entry: `python\pythonw.exe "start.py"` with the icon. Desktop icon as a choice, not preselected.
  - `.bookvar` files open with `python\pythonw.exe "start.py" "%1"`, registered for this user only.
  - Before copying an update, delete the old `python`, `simplifier` and `static` folders, so that no old file stays.
  - On uninstall: "Delete your notes and added books too?" with "No" preselected. A silent uninstall keeps them.
- [ ] **Step 2:** `installer.yml` runs on `windows-2025`, by hand or for a tag `v*`: build, compile, install silently, run `--check` in the installed folder, install a second time over it, check again, uninstall silently. Expected: the program folder is gone and `%LOCALAPPDATA%\Bookvar` is still there. Then it uploads the installer. For a tag it also makes a **draft** release, which only the user publishes.
- [ ] **Step 3:** Commit: `feat: an installer for Windows`
- [ ] **Step 4:** Ask the user, then publish the release `books-1` with the four novels and push the branch. Both are public.
- [ ] **Step 5:** Run the workflow. Download its installer and test it in the sandbox without internet by hand: install, read, write a note, start a second time, open a book file, install again over the running app, look for the note, uninstall with both answers.

### Task 10: Test with people and release

**Files:** Create `docs/windows.md`. Modify `README.md`, `docs/setup.md`.

- [ ] **Step 1:** `docs/windows.md`: download, the Windows warning with pictures ("More info", "Run anyway"), what to do if Smart App Control blocks it, adding a book, where notes are, and uninstalling. Short sentences and no technical words.
- [ ] **Step 2:** One or two people who aren't programmers install it from the draft while the user only watches. Write down where they stop, and fix it.
- [ ] **Step 3:** README: "Download for Windows" at the top. `setup.md`: how to export and publish a book, and how to make a new version.
- [ ] **Step 4:** All tests and a review of the whole branch. Ask the user, then merge into `main`, tag `v1.0.0` and publish the release.
- [ ] **Step 5:** Ask the user, then prepare the application to SignPath. They send it themselves, because it needs their account. If SignPath agrees, add signing to `installer.yml`.
- [ ] **Step 6:** Offer to change the Bookvar link in LinkedIn Featured to the download page.

## Order

1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10. Task 1 comes first because its answers can change Tasks 7 and 8. Task 6 needs the user's time and can run next to 7.
