# Book Simplifier

Makes Project Gutenberg classics easier to read. You prepare a book once, and readers then open it in the browser.
Readers can switch on short sentences, modern words, speaker names and hints about who "he" or "she" is. They can click
a word for its meaning, ask who a character is without spoilers, and have the book read aloud.

How to set it up, prepare books and host the demo: [docs/setup.md](docs/setup.md).

## Known limits

- Hints about who is meant and who speaks are guesses by a model, and some are wrong.
- "Always the same name" also changes speech, so "Rodya, wake up" becomes "Raskolnikov, wake up".
- Some long sentences stay long, because no safe way to split them was found.
- The dictionary lists general meanings. "Here it means" shows the one that fits the sentence, if there is one.
- "Who is this" answers can contain a wrong detail. Every answer says so.
- Letters and verse are treated like normal paragraphs.

## Credits

Books: [Project Gutenberg](https://www.gutenberg.org). Word frequencies:
[FrequencyWords](https://github.com/hermitdave/FrequencyWords) (CC BY-SA 4.0). Dictionary:
[Open English WordNet](https://en-word.net) (CC BY 4.0). Voice: [Kokoro](https://github.com/hexgrad/kokoro) (Apache-2.0).
Fonts: Atkinson Hyperlegible and OpenDyslexic (SIL Open Font License).

If you publish a simplified book, first remove the Project Gutenberg name and licence from it.
