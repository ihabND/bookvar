# Bookvar

A web reader that makes old classics easier to read, and an AI that answers questions about the story without giving
away what comes later.

**[Download for Windows](https://github.com/ihabND/bookvar/releases/latest)**: five prepared novels that you can read at once,
without AI, an account or the internet. [How to install it](docs/windows.md).

![A reader switches on short sentences and modern words, points at “his” to see who is meant, and asks why Dounia wants to marry Luzhin](docs/reader.gif)

Each text is prepared once with a language model. It can be a novel from Project Gutenberg, or a short story or chapter
that you paste. After that, readers can switch on short sentences, modern words, speaker names and hints about who "he"
or "she" is. They can click a word for its meaning, have the book read aloud, and ask questions about what they have read
so far. They can highlight passages in four colours and add notes, which stay in their own browser. The original text is
always one click away.

## What it looks like

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/pictures/original.png" alt="A page of Alice's Adventures in Wonderland as it was written"><br><b>As it was written.</b> The first paragraph is one sentence of 101 words.</td>
    <td width="50%" valign="top"><img src="docs/pictures/easier.png" alt="The same page with short sentences, one modern word and underlined names"><br><b>The same page, made easier.</b> Short sentences, modern words in yellow, and a line under everybody you can ask about.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/pictures/who-is-meant.png" alt="A click on “he” has opened a short note about Mr. Utterson"><br><b>Who is “he”?</b> A click shows the person and what the story has said about them so far.</td>
    <td width="50%" valign="top"><img src="docs/pictures/word.png" alt="A click on “undemonstrative” shows that it means unemotional here"><br><b>What does this word mean?</b> The dictionary works without the internet and can read the word aloud.</td>
  </tr>
</table>

<details><summary>More pictures: questions, notes, settings and a dark look</summary>

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/pictures/questions.png" alt="Answered questions next to The Strange Case of Dr. Jekyll and Mr. Hyde. The answer to “Who is Mr. Hyde really?” is “The story has not explained this yet.”"><br><b>Questions without spoilers.</b> The answer uses only what you have read, so the secret stays a secret.</td>
    <td width="50%" valign="top"><img src="docs/pictures/notes.png" alt="Highlights in four colours and a note next to the first page of Crime and Punishment"><br><b>Highlights and notes.</b> They stay on your computer.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/pictures/settings.png" alt="The settings for reading help, next to A Portrait of the Artist as a Young Man"><br><b>You choose how much help you want.</b> Each part can be switched on or off.</td>
    <td width="50%" valign="top"><img src="docs/pictures/dark.png" alt="A dark page with the font OpenDyslexic and thin dotted lines under names"><br><b>Your own look.</b> Five colour themes and five fonts. Here: dark, OpenDyslexic and “Quiet marks”.</td>
  </tr>
</table>

</details>

The pictures show the Windows version.

## Results

| What was measured | Result | 95% range |
|---|---|---|
| Later secrets kept, when a reader in the middle of a novel asks for them | **27 of 27** | 88% to 100% |
| The same questions to the model alone, without this app | 10 of 27 | 22% to 56% |
| Questions answered that the text so far can answer | 17 of 22 | 57% to 90% |
| The same questions to the model alone, which knows the whole plot | 19 of 22 | 67% to 95% |
| Hints that name the right person behind "he" and "she", *Alice* / *A Portrait of the Artist* | 77 of 79 / 88 of 97 | 91% to 99% / 83% to 95% |
| Added speaker names that are right, *Alice* | 32 of 32 | 89% to 100% |
| Short sentences that keep the meaning, checked by a person before the new rule below | 38 of 44, and 7 more unsure | 73% to 94% |

The questions come from [Margin](https://github.com/YUStulinu/Margin), the labels for people from
[LitBank](https://github.com/dbamman/litbank) and
[PDNC](https://github.com/Priya22/project-dialogism-novel-corpus). The model is Claude Haiku 5.5, which also judged the
answers.

All results, with sample sizes, ranges and the bad ones: [docs/results.md](docs/results.md).

### What the measurements changed

- **A person found a mistake that the model's own check had missed.** In *Alice*, "her head was so full of the Lobster
  Quadrille, that she hardly knew what she was saying" had become "Her head was so full of the Lobster Quadrille. She
  hardly knew what she was saying." A rule now refuses such sentences. It changed 94 of about 4,900 split passages.
  Whether the new versions are better for readers has not been measured yet.
- **A better search was tried and not kept.** Keyword search, both kinds of search together, and shorter passages found no
  more of the 16 test passages in the same amount of text. The simple version stayed.
- **An agent was built, measured and removed.** It could search again, look up a person or read more, up to six times. It
  answered 18 of 22 questions and one search 17, for five times the tokens (29,224 and 5,534) and in 10 seconds instead of
  4. Both kept all 27 secrets, because both had the same limit and checks in the code. The agent did find more of the hard
  passages, 14 of 16 against 10. The agent's code is at the tag [`with-agent`](https://github.com/ihabND/bookvar/tree/with-agent).
- **A result that looked wrong was wrong.** Failed model calls had counted as wrong answers, or as kept secrets. Now they
  are repeated, never stored and never counted.

## How it works

```mermaid
flowchart LR
  subgraph once [Once for each book]
    G[Project Gutenberg book or your own text] --> C[Clean up, chapters and paragraphs]
    C --> M[Language model: characters, short sentences, modern words, who is meant, summaries]
    M --> K[Second question: is the meaning the same?]
    K --> B[(Prepared book)]
    C --> V[Embeddings] --> B
  end
  subgraph reading [While reading]
    R[Reader in the browser] -- question --> S[One search]
    S --> T[Book tools]
    T -- only up to the reader's place --> B
    S -- passages --> A[Language model: answer with quotes]
    A --> Q[Every quote is checked against the book]
    Q --> R
  end
  X[Claude Code and other AI programs] -- MCP --> T
  A -. every model call .-> P[Phoenix traces]
```

**Ask the book** searches once for the passages that fit the question best, and adds the last paragraphs that were read.
The model answers from these and must give quotes. The code looks for each quote in the book, and an answer without a real
quote is replaced by "The story has not explained this yet."

Other AI programs can look around in a book step by step, with the same limit. They get four tools through the Model
Context Protocol (MCP): search passages, look up a person, read paragraphs, and read a chapter summary.

Every question can be traced, step by step, with [Phoenix](https://github.com/Arize-ai/phoenix) or any other OpenTelemetry viewer:

<img src="docs/trace.png" width="300" alt="The trace of one question, answered by the free local model: an embedding for the search, and the answer, with times and tokens">

This question was answered by the free local model, which is much slower than Claude Haiku.

## Five decisions

1. **The spoiler limit is in the tools, not in the prompt.** The tools return nothing after the reader's place, and the
   model neither sees nor sets this place. A model that has read the famous novels in training can't be asked nicely to
   forget them, so its answers are also checked: a real quote is required, and so is that no later character is named.
2. **The vectors are in a NumPy file, not in a vector database.** *Crime and Punishment* has about 700 passages. One
   matrix product searches them all in less than a millisecond.
3. **One search, not an agent.** An agent answered one question more out of 22, for five times the tokens. That was not
   worth it, so the simple version stayed.
4. **The tests use labels that other people made.** LitBank, PDNC and Margin's questions existed before this app, so they
   were not chosen to make it look good.
5. **Two texts and layers, instead of one rewritten book.** The original and the version with short sentences are both
   kept. Names, modern words and hints lie on top, so each reader switches on only what helps.

## Known limits

- Hints about who is meant and who speaks are guesses by a model, and some are wrong.
- The app searches only once. If that misses the passage, the answer can be incomplete or wrong, or the app says that the
  story has not explained this yet, even if it has. This happens when the text only says "he" and the question uses the
  name. Asking with other words can help.
- A question such as "What happened to Marmeladov?" can get an old answer, because the search may find an earlier scene. The
  demo therefore asks "How did Marmeladov die?"
- The figures for questions are for Claude Haiku. The free local model can answer too, but was not measured.
- "Always the same name" also changes speech, so "Rodya, wake up" becomes "Raskolnikov, wake up".
- Some long sentences stay long, because no safe way to split them was found.
- The dictionary lists general meanings. "Here it means" shows the one that fits the sentence, if there is one.
- Letters and verse are treated like normal paragraphs.
- No study with readers has been done yet. The figures measure the AI, not whether people understand a book better.

## Run it

[docs/setup.md](docs/setup.md) explains how to set it up, prepare books, use the tools in Claude Code, see the traces,
and run it with Docker. A template for AWS Lambda is included, but it has not been used yet.

## Why I built it

I wanted more people to be able to read the classics, and I wanted to experiment with how literature can be changed and
shaped. I also write prose myself; [here is one of my stories](https://binku.rs/ihab-novalic-proza/), in my native language.

The name is a play on *bukvar*, the Serbian word for the book that children learn to read from.

## Credits

Books: [Project Gutenberg](https://www.gutenberg.org). Labels for the evaluation:
[LitBank](https://github.com/dbamman/litbank) (CC BY 4.0),
[PDNC](https://github.com/Priya22/project-dialogism-novel-corpus) (CC BY 4.0) and
[Margin](https://github.com/YUStulinu/Margin) (MIT). Word frequencies:
[FrequencyWords](https://github.com/hermitdave/FrequencyWords) (CC BY-SA 4.0). Dictionary:
[Open English WordNet](https://en-word.net) (CC BY 4.0). Voice: [Kokoro](https://github.com/hexgrad/kokoro) (Apache-2.0).
Fonts: Atkinson Hyperlegible, Lexend and OpenDyslexic (SIL Open Font License).

If you publish a simplified book, first remove the Project Gutenberg name and licence from it.
