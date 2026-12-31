# Book Simplifier

Makes Project Gutenberg classics easier to read. You prepare a book once, and readers then open it in the browser.
Readers can switch on short sentences, modern words, speaker names and hints about who "he" or "she" is. They can click
a word for its meaning, ask who a character is without spoilers, and have the book read aloud.

## Set up

```
uv venv
uv pip install -r requirements.txt
ollama pull qwen3.6:35b
ollama pull bge-m3
```

For the voice, download [kokoro-v1.0.int8.onnx](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx)
and [voices-v1.0.bin](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin)
into the folder `models`. The word list and the dictionary download themselves the first time they are needed.

## Prepare a book

The number is the one in the book's Gutenberg address, such as 11 for Alice's Adventures in Wonderland.

```
.venv\Scripts\python prepare.py 11 --parts 2    # a trial with the first two parts
.venv\Scripts\python prepare.py 11              # the whole book
```

1. The trial prints examples of every step: shortened sentences, replaced words, and who is meant.
2. Then open `data/11/characters.json`. A mistake there repeats through the whole book, so it's worth two minutes.
   Correct names, `gender` ("m", "f" or "") and `forms`, the names the book uses for this person.
3. Prepare the whole book. You can stop at any time and run the same command again, because finished work is kept.

`--fast` skips the model's thinking time. That is quicker, but more pronouns will point to the wrong person.

## Read

```
.venv\Scripts\python -m uvicorn app:app
```

Then open http://127.0.0.1:8000. Restart this command after you prepare a book again. Reading never costs anything: it uses prepared answers, and Ollama for new questions.

## Using Claude instead of Ollama

```
.venv\Scripts\python prepare.py 11 --claude
```

This uses Claude Haiku 5.5, the fastest and cheapest Claude. It costs money, so it is only used with `--claude`. The book's text is then sent to Anthropic.
Ollama is still needed for the search. You can start a book with Ollama and continue with Claude: finished answers are
not asked again.

1. Sign in once. This needs a Claude Console account with credit. A Claude Pro subscription does not cover it.

   ```
   ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
   ```

2. Set a monthly spend limit at https://platform.claude.com/spending/spend-limits, so that a mistake can't get expensive.

Estimated from the number of questions: under $1 for Alice, $1 to $3 for Crime and Punishment, and $2 to $6 for
Middlemarch. The program prints about how much each run cost. The model is `CLAUDE_MODEL` in `simplifier/llm.py`. If you choose
another one, change the price in `CLAUDE_DOLLARS` too.

## Known limits

- Hints about who is meant and who speaks are guesses by a model, and some are wrong.
- "Always the same name" also changes speech, so "Rodya, wake up" becomes "Raskolnikov, wake up".
- Some long sentences stay long, because no safe way to split them was found.
- The dictionary lists general meanings. "Here it means" shows the one that fits the sentence, if there is one.
- "Who is this" answers can contain a wrong detail. Every answer says so.
- Letters and verse are treated like normal paragraphs.

## Tests

```
.venv\Scripts\python -m pytest -q
```

## Credits

Books: [Project Gutenberg](https://www.gutenberg.org). Word frequencies:
[FrequencyWords](https://github.com/hermitdave/FrequencyWords) (CC BY-SA 4.0). Dictionary:
[Open English WordNet](https://en-word.net) (CC BY 4.0). Voice: [Kokoro](https://github.com/hexgrad/kokoro) (Apache-2.0).
Fonts: Atkinson Hyperlegible and OpenDyslexic (SIL Open Font License).

If you publish a simplified book, first remove the Project Gutenberg name and licence from it.
