# Book Simplifier: design

Source: `project_requirements.odt`, plus two later requests (quality over speed when choosing the model; a report on similar projects in `docs/similar-projects.md`).

## 1. What this is and why

A local web app that makes Project Gutenberg classics readable for people with a lower attention span, concentration or vocabulary, including people whose mental illness affects concentration. The admin (you) prepares a book once, which can take hours of Ollama work. Readers then open it instantly and choose how much help they want.

**Goals**
- The reader decides which help is on. Every simplification is a separate switch, and the original is always one click away.
- Nothing shown to the reader spoils the story beyond the point they have reached, unless they open a chapter summary themselves.
- Preparing a book can be stopped and restarted without losing work.

**Not goals:** deployment, user accounts, an admin web page, uploading books as a reader, languages other than English.

**This would be a failure even if it works:** the simplified text says something the author didn't, or the reader page is itself cluttered and distracting.

## 2. What the research says

| Question | Finding | Decision |
|---|---|---|
| Sentence length | A study with screen-reader users found the best comprehension and lowest workload below 20 words (Kadayat and Eika, 2020). A W3C cognitive accessibility wiki page suggests fewer than 15. GOV.UK says to split anything over 25. The popular "14 words = 90% understood" figure is second-hand and weak. | Split every sentence **over 20 words**. Ask the model for **at most 18**. |
| Chapter length | No study gives one ideal number. Longer sections on screen caused more unintentional mind-wandering and worse comprehension (Forrin et al., 2021). Average fiction reading speed is 260 words per minute (Brysbaert, 2019). | Parts of **about 1,500 words**: 6 minutes at average speed, about 10 at a slower 150. Show it as small **pages**, not one long scroll. Shorter chapters are never combined. |
| Vision options | In a survey of 133 adults with low vision, 72% of those who answered relied mainly on larger letters. In WebAIM's 2018 survey 51% used a high contrast mode, mostly light text on dark. | Text size comes first, then themes, then spacing. |
| Spacing | WCAG 1.4.8 and 1.4.12: line height 1.5 or more, lines of 80 characters at most, no justified text, letter spacing up to 0.12 and word spacing up to 0.16 of the font size. | These are the defaults and ranges. |
| Special fonts | A 2026 meta-analysis found no reliable effect of dyslexia fonts on speed or accuracy. Bionic Reading made no difference in a 2024 study. | Offer OpenDyslexic as a preference, promise nothing. Leave Bionic Reading out. |
| One level for everyone? | In a 2026 study with adults with ADHD or autism, AI summaries of science articles improved understanding of hard texts but reduced it for easier ones. | Separate switches, and the original always one click away. |
| Colour blindness | Contrast matters more than hue. | Never show meaning by colour alone: marked words also get different underlines. |

None of these studies tested exactly this audience, so the numbers are sensible starting points. They are constants at the top of the files.

## 3. What I measured on your PC

RTX 4060 (8 GB), 32 GB RAM, using *Middlemarch* and *Crime and Punishment*.

| | Middlemarch | Crime and Punishment |
|---|---|---|
| Chapters found | 88 (86 + prelude + finale) | 40 (39 + epilogue) |
| Median chapter | 3,555 words | 5,004 words |
| Parts of about 1,500 words | 210 | 137 |
| Words in sentences over 20 words (sample) | 72% | 48% |
| Same, after splitting with grammar rules only | 61% | 42% |
| Words rare in modern everyday speech | 5.5% | 4.2% |

**Sentences: rules or Ollama?** Ollama. Grammar rules (spaCy, splitting at semicolons and between full clauses) barely reduced the problem and sometimes cut in the wrong place.

**Names: rules or Ollama?** Both. A plain pattern finds all the name forms in under a second for both books. Ollama then groups them into people.

**Which model?** `qwen3.6:35b`, the best of the ones you already have. I gave all three the same passages:

| Model | Speed | Result |
|---|---|---|
| `qwen3.6:35b` | about 40 tokens per second | Best results |
| `gemma4:31b-it-qat` | 2 tokens per second | Worse on these passages: gave a line tagged "she asked" to a man, and changed the meaning of a split sentence |
| `qwen3:8b` | 46 tokens per second | Merged different people into one, and returned nothing for "who is meant" |

**Trial on real text.** I ran the planned steps on short passages. These are small samples, so treat them as signs, not as accuracy figures.

| Step | Result | What I changed because of it |
|---|---|---|
| Splitting sentences | Speech was turned into narration, and two results reversed the meaning (a lost "not", a wrong person) | Speech is handled separately, and a second pass compares the meaning |
| Meaning check | Caught both known mistakes and passed the good one. Of 11 random sentences, 7 were split and 4 kept as they were | Kept sentences are only cut at semicolons |
| Modern words | 25 of 42 replaced, nearly all fitting. Weak ones: "delirious" became "sick", "tipsily" became "drunk" | None |
| Who is meant | 52 of 57 right. 4 of the 5 mistakes had the wrong gender | "He" can only be a man, "she" only a woman |
| The same with the gender rule | 27 of 29 right, and 29 of 29 with thinking mode | Thinking is on for this step |
| "Who is this" notes | No spoilers in five notes. The three about Svidrigaïlov each had a wrong detail. Thinking removed two mistakes but added another | Thinking is on, the prompt is stricter, and every note is labelled as AI-written |
| Voice | 2 to 5 times faster than real time on the processor | Audio is made while you listen |

**Time to prepare a book**, estimated from those speeds, with the graphics card busy the whole time:

| Book | Words | Best quality | `--fast` |
|---|---|---|---|
| Alice's Adventures in Wonderland | 27,000 | about 5 hours | about 2 hours |
| Crime and Punishment | 205,000 | about 41 hours | about 19 hours |
| Middlemarch | 320,000 | about 68 hours | about 36 hours |

`--fast` turns thinking off for "who is meant" and the notes. The meaning check always stays on. You can stop and continue at any time, so long books can run over several nights.

## 4. Approaches considered

| | How it works | Trade-off |
|---|---|---|
| A. One full rewrite per level | Ollama writes an "easy" and a "very easy" book | Simplest to show, but it invented meaning in my test ("Love was just like a dog's"), and readers can't mix options |
| B. Everything live | Ollama simplifies while you read | No preparation, but slow, and against your "prepared in advance" |
| **C. Two texts plus switchable layers** | Store the original and a short-sentence version. Words, names, speakers and pronouns are layers on top of both. | Slightly more data, but every option combines with every other, and each change can be traced to the original |

**Chosen: C.** It is the only one where "someone needs shorter sentences, someone else newer words" works without preparing every combination.

For the page itself: plain HTML, CSS and JavaScript served by FastAPI, which you already use. Streamlit was the alternative, but selecting words, hovering and turning pages are all awkward in it.

No database server and no Docker. Each book is a folder of JSON files plus one NumPy file, like your earlier RAG project.

## 5. How a book is prepared

`python prepare.py 2554` runs these steps in order. Every Ollama answer is saved in a small SQLite cache, so a restart continues where it stopped, and `--parts 3` prepares only the first three parts as a trial.

1. **Clean.** Download from Gutenberg's own mirror (`gutenberg.pglaf.org`), because the main site forbids scripts. Remove licence, contents page, illustrations and italics marks. Find chapters and split them into parts at paragraph ends.
2. **Vocabulary.** Total and unique words, variety (measured per 500 words, so long books don't win automatically), and all words ranked from hardest to easiest.
3. **Characters.** Find name forms, let Ollama group them, and save `characters.json`. **You can correct this file and run again**; only affected parts are redone. A mistake here repeats through the whole book, so it's worth two minutes.
4. **Short sentences.** Speech and narration are cut apart, and every piece over 20 words goes to Ollama. A second question then compares the meaning of both versions. If it changed, there is one more try. After that the original wording stays and is only cut at semicolons.
5. **Modern words.** Uncommon words are found by frequency. Ollama picks a replacement that fits the sentence. It is only accepted if it really is more common.
6. **Who is who.** This step uses thinking mode. Pronouns, descriptions like "the old woman", and speech without a speaker are numbered in the text. Ollama must choose a character from the list, or "unknown", for every number. Unknown shows nothing, because a wrong name is worse than none.
7. **Summaries.** One per original chapter, each made from that chapter only.
8. **Search index and "who is this" notes.** `bge-m3` vectors for the RAG, then ready-made notes for every character, in every part where they appear.

**Added on 31 December: Claude as a faster alternative.** `prepare.py 2554 --claude` asks Claude Haiku 5.5, the fastest Claude, the same questions. It asks through Claude Code, so it uses the admin's Claude plan and no paid API key, and stops if anything would cost extra. It is never used on its own, because it sends the book's text to Anthropic. Finished answers are kept, so a book can start with Ollama and continue with Claude. Reading only ever uses Ollama.

## 6. What the reader sees

```
┌──────────────────────────────────────────────────────────────┐
│ ☰ Chapters     Part One, Chapter 1 · part 2 of 3     Aa  🔊  │
│                                                              │
│   “Brother, are you better?” she asked.                      │
│                              ┄┄┄                             │
│   “No!”, Raskolnikov said.   ┌──────────────────────────┐    │
│                              │ Pulcheria Alexandrovna   │    │
│   He turned to the wall.     │ Raskolnikova             │    │
│   He felt sad.               └──────────────────────────┘    │
│           ┄┄┄                                                │
│                                                              │
│  ‹                      page 4 of 11                      ›  │
└──────────────────────────────────────────────────────────────┘
```

- **Reading help** (each on or off): short sentences, modern words, short paragraphs, speaker names, names. Names has three settings: as written, show on hover, or always use the same name. Three presets set them together: Original, Easier, Easiest.
- **Look:** size, font, line height, letter and word spacing, line width, five themes, pages or scrolling, and a focus mode that dims everything except the current paragraph.
- **Click a word:** dictionary entry, pronunciation, buttons to hear the word and its definition, and the original word if it was replaced.
- **Click a name, or select any text:** "Who or what is this?" answers using only the text up to that paragraph. Characters answer at once. Places and other selections are looked up live, which takes about half a minute, or a minute if the model has to load first. Every note says it was written by AI and can be wrong.
- **Listen:** reads sentence by sentence and highlights the current one. It reads whichever version is on screen.
- Position and settings are remembered in the browser. The position is a paragraph number, so it survives switching versions.

## 7. How spoilers are prevented

The search only receives passages that end at or before the selected paragraph, so later text never reaches the model. A similar project, Margin, measured this on a small set of trick questions: the model alone spoiled 52% of answers, searching the whole book 67%, and searching only the pages already read 0%.

Two leaks remain, and both are handled:
- The model may know the book already. The prompt forbids outside knowledge and never names the book. An answer that mentions a character the reader hasn't met yet is thrown away.
- A full name can be a spoiler (a later married name). The grouping prompt asks for the name used when the person first appears, and you can correct it in `characters.json`.

## 8. Libraries and licences

| Used for | Choice | Licence | Note |
|---|---|---|---|
| How common a word is | FrequencyWords (film and TV subtitles) | lists CC BY-SA 4.0 | Replaces wordfreq, see below |
| Dictionary | `wn` with Open English WordNet | data CC BY 4.0 | Works offline. Misses a few old words such as "whilst", where the book's own replacement is shown instead |
| Voice | Kokoro | Apache-2.0 | Current Piper is GPL-3.0 |
| Fonts | Atkinson Hyperlegible, OpenDyslexic | OFL | |

**wordfreq is out.** Your word counter guides use it, but its README answers "May I use wordfreq in a project developed with generative AI?" with "No." I used it in early tests before I had read that, then switched and measured the word figures above again.

**BookNLP is out.** Its README targets Python 3.7, and in a 2025 study a small Llama 3 model beat it at naming speakers (90.6% against 78.5%).

If you ever publish the simplified books, remove the Project Gutenberg name and licence from them first. A credit with a link is allowed.

## 9. Known limits

- Pronoun and speaker guesses will sometimes be wrong. Even with a perfect character list, the study above missed about one speaker in ten. That's why they are switchable and marked as added.
- "Always use the same name" also changes speech, so "Rodya, wake up" becomes "Raskolnikov, wake up".
- A dictionary entry lists general meanings, not only the one used in the sentence.
- Some long sentences stay long, because no safe way to split them was found.
- "Who is this" notes can contain a wrong detail. The label under each note says so.
- Verse and letters are treated as normal paragraphs.

## 10. Sources

I opened the sources marked with * myself. The others I know from search results and abstracts, not from the full papers.

- Sentence length: Kadayat and Eika 2020 (no link confirmed), [W3C task force wiki](https://www.w3.org/WAI/GL/task-forces/coga/wiki/Clear_and_simple_writing), [GOV.UK clear language](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/clear-language/)
- Text sections and mind-wandering: [Forrin et al. 2021](https://par.nsf.gov/servlets/purl/10284384)
- Reading speed: [Brysbaert 2019](https://www.gwern.net/doc/psychology/linguistics/2019-brysbaert.pdf)
- Low vision: [Wu et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7172011), [WebAIM survey 2018](https://webaim.org/projects/lowvisionsurvey2)
- Spacing: [WCAG 1.4.8](https://www.w3.org/WAI/WCAG22/Understanding/visual-presentation), [WCAG 1.4.12](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing)
- Fonts: [dyslexia font meta-analysis 2026](https://strathprints.strath.ac.uk/97732/), [Bionic Reading 2024](https://pubmed.ncbi.nlm.nih.gov/38723450/)
- Readers with ADHD or autism: [2026 study](https://aclanthology.org/2026.nlp4pi-1.26/) * (abstract)
- Speakers in novels: [Llama 3 study](https://arxiv.org/html/2406.11380v3) *
- Spoiler test: [Margin](https://github.com/YUStulinu/Margin) *
- Word lists: [FrequencyWords](https://github.com/hermitdave/FrequencyWords) *, [wordfreq](https://github.com/rspeer/wordfreq) *
