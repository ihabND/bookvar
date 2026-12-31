# Results

`python evaluate.py report` writes this page from the files in `eval/results`. Each share comes with its 95% range
(Wilson): with a small sample, the true value can be anywhere in it. Bad results are here too.

## Who is meant, and who speaks

Compared with labels that people made: [LitBank](https://github.com/dbamman/litbank) for "he" and "she", and
[PDNC](https://github.com/Priya22/project-dialogism-novel-corpus) for speakers. LitBank covers only about the first
2,000 words of a book. "As prepared" means the books as readers see them. They were mostly prepared with Claude Haiku 5.5.
The other rows are models that run on one computer, asked again for the same text.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Hints that show only what the book has said, Alice's Adventures in Wonderland | as prepared | 1,046 of 1,046 | 100% | 99% to 100% |
| Added speakers that are right, Alice's Adventures in Wonderland | as prepared | 32 of 32 | 100% | 89% to 100% |
| Added speakers where PDNC has speech, Alice's Adventures in Wonderland | as prepared | 32 of 44 | 73% | 58% to 84% |
| Speech without a named speaker that gets one, Alice's Adventures in Wonderland | as prepared | 5 of 7 | 71% | 36% to 92% |
| He and she with the right name, Alice's Adventures in Wonderland | as prepared | 76 of 78 | 97% | 91% to 99% |
| He and she that get a name, Alice's Adventures in Wonderland | as prepared | 77 of 78 | 99% | 93% to 99% |
| Hints that show only what the book has said, The strange case of Dr. Jekyll and Mr. Hyde | as prepared | 538 of 538 | 100% | 99% to 100% |
| Hints that show only what the book has said, Crime and Punishment | as prepared | 6,267 of 6,267 | 100% | 99% to 100% |
| Hints that show only what the book has said, A Portrait of the Artist as a Young Man | as prepared | 2,374 of 2,374 | 100% | 99% to 100% |
| He and she with the right name, A Portrait of the Artist as a Young Man | as prepared | 88 of 97 | 91% | 83% to 95% |
| He and she that get a name, A Portrait of the Artist as a Young Man | as prepared | 97 of 129 | 75% | 67% to 82% |

Measured on 2026-12-31.

## Search

Questions about two novels, with the paragraphs that answer them chosen by hand. It counts if one search shows one of
these paragraphs. The agent can search again.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| One search finds the right passage | bge-m3 | 10 of 16 | 62% | 39% to 82% |

Measured on 2026-12-31.
