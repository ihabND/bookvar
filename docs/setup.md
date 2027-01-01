# Set up and use

This page is for the full version, which prepares books and answers new questions. To only read, use
[Bookvar for Windows](windows.md).

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com). With
[Claude Code](https://code.claude.com/docs/en/setup), you only need the small model `bge-m3`. The big one needs about 24 GB
of memory (graphics card and main memory together). On Windows, install Claude Code with the installer on that page, not
with npm. Everything was built and tested on Windows 11 with Python 3.13.

```
uv venv --python 3.13
uv pip install -r requirements.txt
ollama pull bge-m3
ollama pull qwen3.6:35b      # only without Claude Code
```

For the voice, download [kokoro-v1.0.int8.onnx](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx)
and [voices-v1.0.bin](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin)
into the folder `models`. The word list and the dictionary download themselves the first time they are needed.

## Read

Double-click `run_project_local.bat`. It starts the reader and opens it in the browser. Or use the terminal:

```
.venv\Scripts\python -m uvicorn app:app
```

Then open http://127.0.0.1:8000. Restart this command after you prepare a book again. Reading uses prepared answers. For a
new question, the reader asks Claude Haiku if Claude Code is installed, which counts towards your Claude plan. Otherwise
Ollama answers, which is free but can take minutes. Ollama always finds the passages.

## Add and manage books

Click **Manage books** on the start page. There you can:

1. Search for a book by title, author or Gutenberg number, and add it. The first search downloads the list of all
   Gutenberg books (6 MB). Or open **Paste your own text** and add a short story or some chapters, up to 50,000 words.
   Mark it as free of copyright if the public demo may include it.
2. Check its characters. A mistake there repeats through the whole book.
3. Prepare it with Claude or Ollama, and watch, stop or continue it. Books are prepared one after another.
4. Export it as a book file, which other people can read without AI.
5. Delete it again.

The preparation stops when the reader is closed. "Continue" goes on where it stopped. The panel only works on this
computer, and other websites can't use it.

## Prepare a book in the terminal

The number is the one in the book's Gutenberg address, such as 11 for Alice's Adventures in Wonderland.

```
.venv\Scripts\python prepare.py 11 --parts 2    # a trial with the first two parts
.venv\Scripts\python prepare.py 11              # the whole book
```

1. The trial prints examples of every step: shortened sentences, replaced words, and who is meant.
2. Then open `data/11/characters.json`. A mistake there repeats through the whole book, so it's worth two minutes.
   Correct names, `gender` ("m", "f" or "") and `forms`, the names the book uses for this person.
3. Prepare the whole book. You can stop at any time (Ctrl+C, it first finishes the current questions) and run the same
   command again, because finished work is kept.

`--fast` skips the model's thinking time. That is quicker, but more pronouns will point to the wrong person.

### With Claude instead of Ollama

```
.venv\Scripts\python prepare.py 11 --claude
```

This is much faster. It asks Claude Haiku 5.5 through [Claude Code](https://code.claude.com/docs/en/setup), which must be
installed and signed in with your Claude plan. It counts towards the plan's limits and costs nothing extra:

- API keys are never used, and the program stops if Claude Code reports paid usage. To be sure, keep "Usage credits"
  turned off at https://claude.ai/settings/usage.
- When a limit of your plan is reached, the program stops. Run the same command again after the limit resets, or run it
  without `--claude`. Finished answers are kept either way, and are not asked again.

The book's text is sent to Anthropic. Ollama is still needed for the search. Your plan is only for your own use, so don't
offer `--claude` to other people through your account.

## Give a prepared book to other people

**Export book file** on the page "Manage books" makes one file, such as `Frankenstein.bookvar`. People with
[Bookvar for Windows](windows.md) double-click it to add the book. In the terminal:

```
.venv\Scripts\python -m simplifier.export 84
```

The file also holds answered questions. Write them into `questions/84.json` first, in the same form as the others there.
`paragraph` is the place after which the question appears. The export asks a model only for answers that aren't stored yet,
and stops if a question gets no answer. Check every answer against the book before you publish the file.

Only publish books whose author and translator died more than 70 years ago, and that are free in the USA too.

## Make the Windows version

`windows/build.py` collects everything in `build/Bookvar`, and [Inno Setup](https://jrsoftware.org/isinfo.php) turns it into
`build/Bookvar-Setup.exe`. Addresses and checksums of all parts are in `windows/parts.json`.

```
.venv\Scripts\python windows/build.py --books books
ISCC /DVersion=1.0.0 windows\bookvar.iss
```

For a new version, change `VERSION` in `simplifier/settings.py` and push a tag with the same number, such as `v1.0.1`.
GitHub then makes the installer, tests it and prepares a draft on the releases page. Nobody sees it until you publish it.

A release that only has book files must not become the "latest" one, because the download links lead there:

```
gh release create books-2 books/Frankenstein.bookvar --latest=false --title "More books" --notes "Double-click a book to add it."
```

## Use the book tools in another AI program

`mcp_server.py` offers four tools for a book through the Model Context Protocol. You choose the book and the
last paragraph that you have read. The AI program can't see or change this limit.

```
claude mcp add novel -- .venv\Scripts\python mcp_server.py 2554 600
```

## See every model call

Start [Phoenix](https://github.com/Arize-ai/phoenix), a trace viewer that runs on your computer, and tell the app where
it is. Then http://127.0.0.1:6006 shows each question with its search, model calls, tokens and times.

```
uvx --python 3.13 --from arize-phoenix==23.5.0 phoenix serve
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://127.0.0.1:6006"
.venv\Scripts\python -m uvicorn app:app
```

## Docker

```
docker build -t bookvar .
docker run --rm -p 127.0.0.1:8000:8080 -v ./data:/app/data -v ./models:/app/models:ro -e OLLAMA_HOST=http://host.docker.internal:11434 bookvar
```

This uses your own books and the Ollama on your computer. The demo needs neither. `make_demo.py` first collects its
books, notes and answered questions in `demo-data`: five novels, and all pasted texts that are marked as free of copyright. The next
`docker build` puts them into the image:

```
.venv\Scripts\python make_demo.py
docker build -t bookvar .
docker run --rm -p 127.0.0.1:8000:8080 -m 1g -e DEMO=1 -e DATA_FOLDER=demo-data bookvar
```

The demo also runs with a read-only disk: add `--read-only --tmpfs /tmp:exec`.

## Host the demo on AWS

One Lambda function runs the image and gets a public address. It costs nothing while nobody visits it, except about
$0.10 a month for each GB of the stored image. Replace `NUMBER` and `REGION` with those of your AWS project.

```
aws ecr create-repository --repository-name bookvar
aws ecr get-login-password | docker login --username AWS --password-stdin NUMBER.dkr.ecr.REGION.amazonaws.com
docker build --provenance=false -t NUMBER.dkr.ecr.REGION.amazonaws.com/bookvar:1 .
docker push NUMBER.dkr.ecr.REGION.amazonaws.com/bookvar:1
aws cloudformation deploy --stack-name bookvar-demo --template-file aws/demo.yaml --capabilities CAPABILITY_IAM --parameter-overrides Image=NUMBER.dkr.ecr.REGION.amazonaws.com/bookvar:1
aws cloudformation describe-stacks --stack-name bookvar-demo --query Stacks[0].Outputs
```

For an update, build and push the image with the next number and run `aws cloudformation deploy` with that number. This
deletes everything again:

```
aws cloudformation delete-stack --stack-name bookvar-demo
aws ecr delete-repository --repository-name bookvar --force
```

## Tests and evaluation

```
.venv\Scripts\python -m pytest -q
.venv\Scripts\python evaluate.py --help
```
