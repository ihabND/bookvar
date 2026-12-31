# Similar projects

Checked on 31 December 2026. Facts come from each project's own page or repository unless a line says otherwise. I read the pages and READMEs but did not install or run anything, so "covers" means "the project says it does this". "Last change" is the date of the last push shown by GitHub on that day.

## 1. Short answer

I found nothing that does the whole thing. Most of the parts exist, but in separate projects.

The closest matches:

- **[Leaf](https://github.com/xnileshtiwari/leaf)**: a desktop reader that simplifies pages at three levels, explains selected words and reads aloud with a local voice. It is the closest on simplification.
- **[Lorekeeper](https://github.com/maliijaz/lorekeeper)**: a local reader using Ollama that explains characters and places from the pages already read. It is the closest on "who is this?" and on technology.
- **[Margin](https://github.com/YUStulinu/Margin)**: a local reader with the best-tested spoiler limit I found, tried on five public-domain novels.
- **[Clarify](https://apps.apple.com/us/app/-/id6759541929)** and **[Magibook](https://apps.apple.com/us/app/magibook-inc/id6480576897)**: phone and tablet apps that offer classics in simpler English. They are the closest commercial products.

Leaf, Lorekeeper and Margin were all started in the second half of 2026 and have 0 or 1 GitHub stars. They are useful as examples and as code to learn from, but not as proven products.

## 2. Comparison table

| Name | Type | Price | Open source and licence | Planned features it covers |
|---|---|---|---|---|
| [Leaf](https://github.com/xnileshtiwari/leaf) | Desktop e-reader | Free; cloud models cost extra | Yes, GPL-3.0. 1 star, last change 2026-12-13 | Simplified pages (easy, medium, maximum), explanation of a selected word or character, themes, read-aloud |
| [Lorekeeper](https://github.com/maliijaz/lorekeeper) | Windows e-reader with a local server | Free | Yes, MIT. 0 stars, last change 2026-09-25 | Spoiler-free characters and places, names grouped with their aliases, clickable names, questions about the book, fonts, spacing, themes |
| [Margin](https://github.com/YUStulinu/Margin) | Desktop e-reader with a local Python service | Free | Yes, MIT. 0 stars, last change 2026-12-25 | Gutenberg clean-up, spoiler-free "who is this?", chapter summaries, character list, rare words |
| [LORE](https://github.com/Jatin-Roopchandani/LORE) | Web reader, hosted or self-hosted | Free; works with a free Gemini key, a paid cloud model or a local model | Yes, MIT. 339 stars, last change 2026-12-29 | Spoiler-free questions with cited passages, character profiles, Gutenberg search |
| [BookWeaver](https://github.com/lapcevichme/BookWeaver) | Self-hosted web reader | Free; needs a cloud model key | Code is public but has no licence. 9 stars, last change 2026-12-25 | Books prepared in advance, spoiler-free character cards, highlighted names, chapter summaries, fonts |
| [Lore Reader](https://github.com/Sebstar2000/lore-reader) | Self-hosted web reader, early alpha | Free; needs a model provider | Yes, AGPL-3.0, with the reading engine under MPL-2.0. 0 stars, last change 2026-12-30 | "Explain this", "Who is this?" and "Where was I?", read-aloud, Gutenberg books |
| [Book Tutor](https://github.com/bpicori/book-tutor) | Reader that runs in the browser | Free; local models possible | Yes, AGPL-3.0. 0 stars, last change 2026-11-07 | Chapter previews, word definitions, saved words, read-aloud, fonts and themes |
| [haystack-gutenberg-simplifier](https://github.com/javadbayzavi/haystack-gutenberg-simplifier) | Server program without a reader | Free; uses a paid cloud model | Yes, MIT. 0 stars, last change 2026-09-08 | Gutenberg clean-up, rewriting for ages 3 to 11, optional narration |
| [nheengatu](https://github.com/pdrgds/nheengatu) | Command-line tool | Free; can use Ollama | Yes, MIT. 4 stars, last change 2026-10-27 | Simplifies a whole EPUB to a chosen language level and splits long sentences |
| [Readable Classics](https://github.com/ReadableClassics/ReadableClassics) | Prepared web editions, one book so far | Free | Text is public, CC BY-NC 4.0. 0 stars, last change 2026-06-28 | Modern English beside the original, chapter summaries, index of people and places |
| [Clarify](https://apps.apple.com/us/app/-/id6759541929) | iPhone and iPad app | Free | No | Simplified paragraphs with the original one tap away, explanations, over 150 classics, fonts and colours |
| [Magibook](https://apps.apple.com/us/app/magibook-inc/id6480576897) | iPhone and iPad app | Free, with subscriptions from $9.99 to $59.99 (period not stated) | No | Classics at several reading levels, dictionary, audio with highlighted words. It mentions dyslexia and ADHD |
| [Adaptive Reader](https://www.adaptivereader.com/) | Digital and print editions, also for schools | Paid; prices not confirmed | No | Classics rewritten with AI at two levels |
| [SwipeBook](https://apps.apple.com/app/id951472766) | iOS app, last updated in 2015 | $3.99 per book | No | Swipe to switch between original and modern English |
| [Kindle](https://kdp.amazon.com/en_US/help/topic/G202187230) (X-Ray, Word Wise, Ask this Book) | Commercial e-reader | Features included with supported books | No | Character and place notes, short definitions above hard words, spoiler-free questions |
| [Immersive Reader](https://support.microsoft.com/en-au/education/student-help-center/boost-reading-comprehension-with-learning-tools) | Reading mode in Word, Edge, OneNote and others | Free | No | Line focus, spacing, colours, syllables, picture dictionary, read-aloud |
| [Readest](https://github.com/readest/readest) | E-reader for desktop, phone and web | Free version available; paid plans not checked | Yes, AGPL-3.0. About 28,000 stars, last change 2026-12-31 | Fonts, themes, reading ruler, one paragraph at a time, dictionary, read-aloud. AI summaries are only planned |
| [Oxford Bookworms](https://oup.es/en/oxfordbookwormslibrary) | Graded readers written by people | Paid; prices not checked | No | Adapted texts at seven levels, from 250 to 2,500 headwords, over 260 books |
| [Barrington Stoke](https://collins.co.uk/pages/support-for-dyslexia) | Dyslexia-friendly books edited by people | Paid; prices not checked | No | Special font, wide spacing, tinted paper, short chapters, edited language |
| [AI-generated graded readers, Gifu University](https://www1.gifu-u.ac.jp/~masaru/a1/ai-generated_graded_readers.html) | Free prepared books | Free | No licence stated | At least 145 classics rewritten by ChatGPT for CEFR A2 to B1. The prompts are published |

I also saw these and left them out of the table because they overlap with entries above: [Penguin Readers](https://www.penguinreaders.co.uk/) (graded readers), [Everway Classics](https://www.everway.com/products/classics/features/) (12 simplified novels and plays for schools), [Shakescleare](https://www.litcharts.com/shakescleare/shakespeare-translations) (Shakespeare in modern English), [curie](https://github.com/Fank1/curie) (character hints added to an EPUB as footnotes, no licence), and [Loremark](https://github.com/bennyxzeng/Loremark) and [annalist](https://github.com/gravewhisper/annalist) (more spoiler-free companions, seen only in GitHub's search list).

## 3. The closest projects

### Leaf

**What it does.** Leaf is a changed version of the Foliate e-reader. It rewrites the current page at one of three levels, explains a selected word or character using the surrounding text, and reads aloud with the Kokoro voice model. It works with cloud models and with Ollama.

**What it does well.** Simplification is off until the reader asks for it. It gives the model the previous and next page so the text flows, and prepares up to ten pages ahead. Read-aloud highlights each word and also works on the simplified text.

**What is missing.** It simplifies while you read, so the reader needs a model running. The three levels change everything at once. The README does not mention a spoiler limit, dialogue speakers, consistent names or chapter summaries. Its one-command installer is for Linux only.

### Lorekeeper

**What it does.** Lorekeeper reads a whole book in advance with a local model and builds an encyclopedia of its characters, places and events. Every fact is stored with its page number, and readers only see facts from pages they have reached.

**What it does well.** It runs on Windows with Ollama and picks a model that fits the graphics card (`qwen3:8b` from 7 GB of video memory). It hides aliases until the book reveals them, so a secret identity stays secret. The reader is plain HTML, CSS and JavaScript on a Python FastAPI server, with eight fonts and four themes.

**What is missing.** It does not simplify text, add speakers or read aloud. It is aimed at fantasy and science fiction. Its own README says small models sometimes attach a wrong alias, and that a 100,000-word novel takes a few hours on an 8 GB graphics card.

### Margin

**What it does.** Margin is a desktop reader with a local 7B model. You select a passage and ask "who is this?", and it answers from the pages you have read.

**What it does well.** It measured the spoiler problem. With 27 questions designed to cause spoilers:

| Method | Answers that spoiled the book |
|---|---|
| Model alone, without the book | 52% |
| Search over the whole book | 67% |
| Search limited to pages already read | 0% |

The limit has a cost: it answered 50 to 55% of the 22 fair questions, compared with 64% when it could search the whole book. The set is small and the author made it.

**What is missing.** It does not simplify text, add speakers or read aloud, and it is not a web app.

### Clarify

**What it does.** Clarify shows simpler wording paragraph by paragraph and keeps the original one tap away. It has over 150 classics and accepts your own EPUB and PDF files.

**What it does well.** Comparing with the original is easy, and no account is needed.

**What is missing.** The listing does not mention spoiler-free character help, dialogue speakers, chapter summaries or read-aloud. It is closed source and made for Apple devices.

### Magibook

**What it does.** Magibook offers classics at several reading levels, with a dictionary and audio that highlights each word. The current listing says four levels. A [July 2024 article](https://www.aol.com/app-uses-ai-dumb-down-171605001.html) described five versions of ten books.

**What it does well.** It is the only commercial app I found that offers rewritten classics and also mentions ADHD and dyslexia.

**What is missing.** The listing does not mention spoiler-free character help or dialogue speakers. The article also shows a risk: critics objected that the app changed the meaning and softened sensitive words in *Huckleberry Finn*.

### Kindle

**What it does.** X-Ray shows notes about a character, place or term when you press on a word. [Ask this Book](https://9to5mac.com/2025/12/15/kindle-ask-this-book-ai-powered-feature-launches-in-ios-app/) answers questions and, according to Amazon, reveals information only up to your current position. Word Wise shows short definitions above hard words (I saw this only in search results that quote the Kindle guide).

**What it does well.** It is the most widely available version of spoiler-free help.

**What is missing.** It does not rewrite the text. Ask this Book started in December 2025 on iPhone, in the US, for selected English books. Search results from TechRadar and Android Authority say it is now reaching some Kindle devices and Android, but I could not read those two articles.

## 4. What nobody seems to offer

This is limited to what I found in one day of searching, mostly in English. Something may exist that I missed.

- **The full name when you point at a pronoun.** Lorekeeper and BookWeaver make names clickable. I found no reader that does this for "he" or "she".
- **Missing speakers added to the dialogue as a reading aid.** Speaker detection exists, but I found it used for audiobooks and research. One app, CastReader, appears to show coloured character badges next to speech; I saw this only in a search result.
- **Separate switches for each kind of simplification.** Others offer levels, or a switch between original and simplified text. I found none that lets a reader turn on shorter sentences but keep the old words.
- **A design for people whose mental illness affects concentration.** Some products mention ADHD or dyslexia. I found none that names this group.
- **Simplified text and spoiler-free help in one free, local web app,** with books prepared in advance so readers do not need a model.

## 5. What is worth borrowing

### Ideas

1. **Limit the search, not only the prompt.** Margin's test shows that a model already knows famous classics and will spoil them. Never pass unread text to the model, and check the answer for names the reader has not met. Close Reader, an Android app, also hides the book's title from the model (seen only in a search result).
2. **Let code change the text and let the model only label it.** [dialogue-attribution](https://github.com/rubenwalther/dialogue-attribution) (MIT) finds the quotes with fixed rules, numbers them, and asks the model to pick a speaker from a closed list. The model cannot change the author's words.
3. **Use the local model for speakers.** In a [2025 study](https://arxiv.org/html/2406.11380v3), Llama 3 8B named the right speaker for 90.6% of quotes in 22 novels, against 78.5% for BookNLP. Both were given a correct character list, so real results will be lower. Around one quote in ten may still be wrong, so mark added speakers visibly and skip unsure ones.
4. **Simplify in small pieces and check that nothing is lost.** nheengatu keeps every sentence in order and splits long ones instead of dropping content. Readable Classics compares each rewritten text with its source in a separate step. A [German study](https://arxiv.org/html/2312.09907v1) of older models shows why: they left out the introduction of a character but still called him "he".
5. **Do not simplify everything by default.** In a [2026 study](https://aclanthology.org/2026.nlp4pi-1.26/) on adults with ADHD or autism, with 200 people in its main experiment, AI summaries improved understanding of hard texts but reduced it for easier ones. The texts were scientific, not novels, but this supports separate switches and an easy way back to the original.
6. **Copy the layout habits of Barrington Stoke:** short chapters, wide spacing, and off-white backgrounds. Readest's reading ruler and one-paragraph mode are also worth offering.

### Code and data you may be able to reuse

| Item | Licence | Use |
|---|---|---|
| [Lorekeeper](https://github.com/maliijaz/lorekeeper) | MIT | Page-tagged facts, alias handling and Ollama calls, in Python |
| [Margin](https://github.com/YUStulinu/Margin), folder `service/` | MIT | Spoiler limit, answer check and tests, in Python. Its rare-word feature uses wordfreq (see the warnings below) |
| [SayFable books](https://github.com/kubataba/sayfable-books), releases v1 to v3 only | Markup CC BY 4.0, code Apache-2.0 | 31 classics with speakers, aliases and scenes already marked, including *Pride and Prejudice*, *Dracula* and *Frankenstein* |
| [Project Dialogism Novel Corpus](https://github.com/Priya22/project-dialogism-novel-corpus) | CC BY 4.0, stated in its README | Novels with speakers marked by people, for testing accuracy |
| [LitBank](https://github.com/dbamman/litbank) | CC BY 4.0 | 100 Gutenberg samples with names, pronouns and speakers marked, for testing |
| [fastcoref](https://github.com/shon-otmazgin/fastcoref) | MIT | Linking pronouns to names |
| [BookNLP](https://github.com/booknlp/booknlp) | MIT | Characters, pronouns and speakers in whole books |
| [Kokoro](https://github.com/hexgrad/kokoro) and [Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI) | Apache-2.0 | Free local text-to-speech |
| [abogen](https://github.com/denizsafak/abogen) | MIT | Audiobooks with matching subtitles; runs on Windows |
| [foliate-js](https://github.com/johnfactotum/foliate-js) | MIT | Showing e-books in a browser |
| [Open English WordNet](https://github.com/globalwordnet/english-wordnet) | CC BY 4.0 | Offline dictionary |
| [CEFR-J word list](https://github.com/openlanguageprofiles/olp-en-cefrj) | Free with citation; its C1/C2 list is CC BY-SA 4.0 | Ranking words by difficulty |
| [FrequencyWords](https://github.com/hermitdave/FrequencyWords) | Code MIT, lists CC BY-SA 4.0 | Ranking words by how common they are |
| [Atkinson Hyperlegible](https://github.com/googlefonts/atkinson-hyperlegible), [Lexend](https://github.com/googlefonts/lexend), [OpenDyslexic](https://github.com/antijingoist/opendyslexic) | OFL-1.1 | Easy-to-read fonts |

The SayFable markup fits only the exact text it was made from, because it stores character positions. Its authors report 96.2% agreement with human labels in seven novels, counting only the 81% of quotes they could match. Language models made the markup, and people checked samples of it. From release v4 on, all rights are reserved.

### Licence and setup warnings

- **wordfreq:** this is a common Python library for word frequency, but its [licence](https://github.com/rspeer/wordfreq/blob/HEAD/LICENSE.txt) is given to human developers only and excludes generative AI models. A separate file tells AI agents not to use it at all. If an AI assistant writes this project, choose another word list.
- **Project Gutenberg name:** its [licence](https://www.gutenberg.org/policy/license.html) allows no changes to the contents of a book that carries the name. Remove the header, licence and name from simplified versions before sharing them. A credit with a link in an acknowledgements section is allowed.
- **Gutenberg downloads:** the [site](https://www.gutenberg.org/policy/robot_access.html) blocks automated access to its normal pages. Use its listed harvest method or a mirror.
- **BookNLP:** its README installs it on Python 3.7, it also requires TensorFlow, and its last release was in July 2024. Open issues report problems on Windows and with loading the models. Treat it as optional.
- **Maverick**, another pronoun-linking tool, is [non-commercial](https://github.com/SapienzaNLP/maverick-coref) (CC BY-NC-SA 4.0 in its licence file).
- **Piper**, another voice tool: the older MIT version is [archived](https://github.com/rhasspy/piper), and the [current one](https://github.com/OHF-Voice/piper1-gpl) is GPL-3.0.
- **GPL and AGPL projects** (Leaf, Readest, Lore Reader's server, Book Tutor): copying their code means sharing your project under the same licence if you distribute it. For AGPL this also applies if people use it over a network.
- **No licence** (BookWeaver, curie): you can read the code but not reuse it.
- **ETR-fr**, a French easy-to-read dataset: the [paper](https://arxiv.org/html/2510.00691v1) says it is available, but the [repository](https://github.com/FrLdy/ETR-fr) says it is not public and is given to researchers on request.

## 6. Sources

All checked on 31 December 2026.

**Similar projects**
- Leaf: https://github.com/xnileshtiwari/leaf
- Lorekeeper: https://github.com/maliijaz/lorekeeper
- Margin: https://github.com/YUStulinu/Margin
- LORE: https://github.com/Jatin-Roopchandani/LORE
- BookWeaver: https://github.com/lapcevichme/BookWeaver
- Lore Reader: https://github.com/Sebstar2000/lore-reader
- Book Tutor: https://github.com/bpicori/book-tutor
- haystack-gutenberg-simplifier: https://github.com/javadbayzavi/haystack-gutenberg-simplifier
- nheengatu: https://github.com/pdrgds/nheengatu
- Readable Classics: https://github.com/ReadableClassics/ReadableClassics
- curie: https://github.com/Fank1/curie
- Readest: https://github.com/readest/readest
- Clarify: https://apps.apple.com/us/app/-/id6759541929
- Magibook: https://apps.apple.com/us/app/magibook-inc/id6480576897 and https://www.aol.com/app-uses-ai-dumb-down-171605001.html
- Adaptive Reader: https://www.adaptivereader.com/, https://thescopeboston.org/9134/q-a-changemakers/adaptive-reader and https://www.wbur.org/hereandnow/2025/02/21/adaptive-reader-ai-books
- SwipeBook: https://apps.apple.com/app/id951472766
- Kindle: https://kdp.amazon.com/en_US/help/topic/G202187230, https://9to5mac.com/2025/12/15/kindle-ask-this-book-ai-powered-feature-launches-in-ios-app/ and https://www.macrumors.com/2025/12/15/kindle-app-ios-gains-in-book-ai-chatbot/
- Immersive Reader: https://support.microsoft.com/en-au/education/student-help-center/boost-reading-comprehension-with-learning-tools
- Oxford Bookworms: https://oup.es/en/oxfordbookwormslibrary
- Penguin Readers: https://www.penguinreaders.co.uk/
- Barrington Stoke: https://collins.co.uk/pages/support-for-dyslexia
- Everway Classics: https://www.everway.com/products/classics/features/
- Shakescleare: https://www.litcharts.com/shakescleare/shakespeare-translations
- Gifu University graded readers: https://www1.gifu-u.ac.jp/~masaru/a1/ai-generated_graded_readers.html

**Code, data and licences**
- The links in section 5, plus the GitHub API for licences, stars and dates
- BookNLP release date: https://pypi.org/project/booknlp/
- Project Gutenberg: https://www.gutenberg.org/policy/license.html and https://www.gutenberg.org/policy/robot_access.html

**Research**
- Llama 3 and speakers in novels: https://arxiv.org/html/2406.11380v3
- AI summaries for readers with ADHD or autism (abstract page only): https://aclanthology.org/2026.nlp4pi-1.26/
- Simplifying German stories: https://arxiv.org/html/2312.09907v1
- French easy-to-read texts: https://arxiv.org/html/2510.00691v1 and https://github.com/FrLdy/ETR-fr

**Not confirmed**
- Seen only in search results: Close Reader (https://play.google.com/store/apps/details?id=app.closereader), CastReader (https://apps.apple.com/us/app/id6757636395), Loremark, annalist, Word Wise, and the wider release of Ask this Book ([TechRadar](https://techradar.com/tablets/ereaders/amazons-ask-this-book-feature-is-finally-rolling-out-to-kindles-but-certain-models-and-regions-may-be-excluded), [Android Authority](https://androidauthority.com/amazon-kindle-recaps-feature-3749553/))
- Adaptive Reader's prices and number of titles. An undated article mentions 14 books and two levels, about sixth and ninth grade
- Rewordify, a free text simplifier, could not be checked because its site returned an error
