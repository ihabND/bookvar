# Bookvar for Windows: design

Written and approved on 1 January 2027. Nothing has been built yet. It builds on `2026-12-31-book-simplifier-design.md` and `2026-12-31-cv-project-design.md`, which describe the app as it is now.

## 1. What this is and why

Bookvar should help people read and understand books more easily. Today only a programmer can run it: you need a terminal, two other programs and voice files downloaded by hand, and then there are no books in it, because the prepared novels exist only on your computer.

The idea in one sentence: **download one file, click Next, and read a prepared novel, without AI, an account or the internet.**

**Goals**
- Somebody who isn't a programmer can install it and open a novel without help.
- Four novels are included, and nobody has to prepare them again.
- Everything works without internet and without an AI model, except new questions and preparing new books.
- You can publish more books later as small files.

**Not goals for the first version:** Microsoft Store, Mac, Linux, phones, adding your own texts, live AI in the download, automatic updates, a paid certificate.

**This would be a failure even if it works**
- A button leads to an error because it needs AI.
- Somebody loses notes after an update.
- A saved question or answer gives away something the reader hasn't reached.
- It works on your computer and not on a clean one, or not for somebody whose Windows user name has a letter such as Č or Š.

**What you decided**
- An installer, published only on GitHub for now.
- The four novels now, more later.
- No live AI.
- One saved question for every 7,000 words of a book, rounded up. You approve them before Claude answers them.
- Open source.

## 2. What I measured

| What | Result |
|---|---|
| The app with the internet and Ollama blocked | starts in about 2 seconds; four novels, dictionary, voice and a saved answer work |
| Memory | about 340 MB |
| Size | about 480 MB on the disk, about 230 MB to download, plus Python itself |
| Largest parts of the download | voice 89 MB, Python packages 81 MB, dictionary 55 MB, all four novels 7 MB |
| Saved questions today | 8 for all four novels |
| Fair questions that the app answered in the evaluation | 17 of 22 |
| The voice in a folder with a letter such as Č | the whole app closes; it works when the voice gets a relative path |
| Closing the Edge window | the app stops after half a second, also while other Edge windows are open |
| Two files of Microsoft's C++ runtime, `msvcp140.dll` and `msvcp140_1.dll` | come from Windows here and can be missing elsewhere, so the installer has to bring them |
| The program folder without spaCy and developer tools | about 395 MB |
| The server without a console window | its normal log setup fails, so the starter needs its own log file |
| Places where a page inserts text as HTML | none, so a book file can't bring a script into the page |

The size leaves out developer tools, such as the tests. Leaving out spaCy too would make it smaller, because only the preparation of books uses it.

## 3. Approaches considered

| Way | For | Against |
|---|---|---|
| **Installer (you chose this)** | What people know: Start menu, icon, uninstall, no admin password | Windows warns about a program it doesn't know |
| ZIP folder | Least work | Many people start it without unzipping first, and then it fails |
| One program file | Looks simplest | Antivirus programs often flag such files by mistake, and it unpacks itself at every start |

For publishing, the Microsoft Store is free for individuals and shows no warning. You chose GitHub only for now, and the Store stays possible later. A paid certificate would not help much at first, because the warning stays until enough people have installed the file.

## 4. What the reader gets

1. They download `Bookvar-Setup.exe` from the GitHub page. Next to it is a short guide with pictures, which also shows the Windows warning ("More info", then "Run anyway").
2. The installer is in English and needs no admin password. It adds Bookvar to the Start menu.
3. Bookvar opens in its own window with the four novels. Closing the window stops it.
4. Extra books are files such as `Frankenstein.bookvar`. A double-click adds the book and opens the library.
5. Installing a new version over the old one keeps notes, places and added books.
6. Uninstalling asks if notes and added books should be deleted too. The preselected answer is no.

### Saved questions

Longer books get more: one question for every 7,000 words, rounded up.

| Novel | Words | Questions | Suggestions to choose from |
|---|---|---|---|
| *Alice's Adventures in Wonderland* | 26,359 | 4 | 6 |
| *Jekyll and Hyde* | 25,531 | 4 | 6 |
| *A Portrait of the Artist as a Young Man* | 84,785 | 13 | 18 |
| *Crime and Punishment* | 203,427 | 30 | 40 |
| **Together** | | **51** | **70** |

- A question appears only after the reader has reached its paragraph. The question itself could be a spoiler.
- The panel shows the three newest ones. "Earlier questions" opens the rest, sorted by chapter.
- Before the first one, the panel says in which chapter it will appear.
- The questions are spread over the whole book. If good ones run out, fewer is better than weak ones.

### What changes without AI

- The box for typing a question is hidden.
- "Who or what is this?" appears only where an answer is saved. That is the case for all characters, but not for other words.
- The notice "This is a demo" and the links to the "full version" disappear.

## 5. How it works

**The program folder** holds Python, the packages, the app, the voice, the dictionary and the four novels. The installer puts it into the user's own programs folder (`%LOCALAPPDATA%\Programs\Bookvar`), which is why it needs no admin password. Nothing is written there while reading.

**The user's folder** (`%LOCALAPPDATA%\Bookvar`) holds the added books and the window's data: notes, highlights, place and settings. An update never touches it.

**The starter** is a small program that:
1. starts the app on this computer only, always at the same address. The browser connects notes to the address, so with a changing one they would seem to be lost;
2. opens Microsoft Edge as a window without tabs, with its own profile in the user's folder;
3. stops the app when the window closes;
4. only opens the window if Bookvar is already running, and shows a clear message if another program uses the address.

If Edge is missing, it opens the normal browser and shows a small "Stop Bookvar" window.

**A setting for "no live AI"** is separate from `DEMO`. The online demo may show all its questions at once and call itself a demo, the installed reader may not.

### The book file

A `.bookvar` file is a ZIP with the text, the characters, the notes about them, and the questions with their answers and quotes. Three rules:

- **Answers are stored by what was asked:** character and part, or question and paragraph. Today the app finds them through a hidden key made from the exact instructions to the AI. One changed word in those instructions would make every saved answer in every published file unreachable.
- **It has a format number.** A reader that is too old says "Please install the newest Bookvar" and doesn't fail.
- **It contains only data.** The reader accepts only the expected file names and a sensible size, checks the content, and never runs anything from it. Somebody could send people a harmful file, so this has its own tests.

Your full version gets a button "Export book file". It refuses a book that still contains the Project Gutenberg name or that isn't ready. The four included novels are the same kind of file, so there's only one way in which books get into the reader.

## 6. Licences

- Your code stays under the **MIT licence** that it already has.
- The voice uses eSpeak NG and phonemizer, which are under the **GPL 3**. So the installer as a whole follows the GPL 3: it includes the licence text and says where the source code of exactly this version is.
- A "Licences" page lists all parts, including the dictionary and the word list (Creative Commons, they want to be named), the fonts and the voice.
- The novels are in the public domain. Garnett, who translated *Crime and Punishment*, died in 1946.

This is my reading of the licences, not legal advice.

## 7. Steps, the riskiest first

**Step 1: try-out.** Put everything into one folder by hand and start it on a clean Windows without internet. This is throwaway work. It answers three questions: does a file from Microsoft have to be added for the voice, does closing the Edge window really stop the app, and how big is it. *Done when* a novel opens there and is read aloud.

**Step 2: book files.** Export, open, check, and the new way of storing answers. *Done when* all four novels work from their files, with the same notes as today.

**Step 3: the reader without AI.** The new setting, the hidden buttons and the question panel. *Done when* no button leads to an error in any of the four novels.

**Step 4: the questions.** About a third more suggestions than needed, 70 in total, because the app refuses some that it can't support with a quote (5 of 22 in the evaluation). You approve or change them. Claude Haiku answers them once through your plan. Then I check every answer against the text, and you get a list with the doubtful ones. *Done when* each novel has its number of approved questions, each with a checked answer.

**Step 5: installer.** GitHub builds it from the public code, because SignPath asks for that. The voice, the dictionary and the book files come from fixed addresses, and the build stops if one of them has changed. It also gets the Licences page and the guide with pictures. *Done when* the file that GitHub built passes the test from step 1.

**Step 6: test and release.** One or two people who aren't programmers install it while you only watch. Fix what stopped them, then publish. After that, apply to SignPath for the free signature.

Every step starts with tests that fail first, and ends with the whole test suite.

## 8. What I need from you

- Before step 1: turn on Windows Sandbox, a clean Windows that is part of Windows 11 Pro. It is off now, and turning it on needs a restart.
- In step 4: approve the questions, about 70 suggestions. We can do it novel by novel.
- In step 6: find the testers.
- Before anything is published: your yes, each time.

## 9. My calls, please check

- **Extra books open with a double-click** instead of being copied into a folder, because a folder is hard to find.
- **Added books can't be removed one by one** in the first version. Uninstalling can delete them all.
- **No automatic updates.** The reader never uses the internet, which is easy to explain and easy to trust.
- **English only,** like the app and the books.
- **The installer is made with Inno Setup,** a free and widely used tool.
- **The code stays in this repository.** The book files are published as downloads and not in the code.

## 10. Known risks

- **The Windows warning** scares some people away. Even a signature doesn't remove it at once.
- **Smart App Control,** a feature of some Windows 11 computers, can block unsigned programs completely, without "Run anyway". It's off on your computer, so our tests won't show it. The guide has to mention it.
- **SignPath may say no.** It wants open-source licences for all parts, and the dictionary and the word list are under Creative Commons. It also shows "SignPath Foundation" as the publisher, not you.
- **Saved answers can be wrong.** They stay marked as written by AI.

## 11. Sources

- [Microsoft: the SmartScreen warning and Smart App Control](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
- [SignPath Foundation: conditions](https://signpath.org/terms)
- [Microsoft: free Store accounts for individuals](https://learn.microsoft.com/en-us/windows/apps/publish/whats-new-individual-developer)
- [eSpeak NG: licence](https://github.com/espeak-ng/espeak-ng)
