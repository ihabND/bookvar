# Book Simplifier

Makes Project Gutenberg classics easier to read. You prepare a book once, and readers then open it in the browser.

## Set up

```
uv venv
uv pip install -r requirements.txt
ollama pull qwen3.6:35b
ollama pull bge-m3
```

## Prepare a book

The number is the one in the book's Gutenberg address, such as 11 for Alice's Adventures in Wonderland.

```
.venv\Scripts\python prepare.py 11             # Ollama: free and private, but takes hours
.venv\Scripts\python prepare.py 11 --claude    # Claude: much faster, but costs money
```

You can stop at any time and run the same command again. Finished work is kept. You can also start with Ollama and
continue with `--claude`: answers that Ollama already gave are not asked again.

## Using Claude

Claude is only used with `--claude`. The book's text is then sent to Anthropic. Ollama is still needed for the search.

1. Sign in once. This needs a Claude Console account with credit. A Claude Pro subscription does not cover it.

   ```
   ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
   ```

2. Set a monthly spend limit at https://platform.claude.com/spending/spend-limits, so that a mistake can't get expensive.

The program prints about how much each run cost. The model is `CLAUDE_MODEL` in `simplifier/llm.py`. If you choose
another one, change the price in `CLAUDE_DOLLARS` too.
