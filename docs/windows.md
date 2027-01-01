# Bookvar for Windows

Bookvar helps you read classic novels in English. It can split long sentences, explain hard words, show who "he" or "she"
is, and read the book aloud. You don't need an account, and it works without the internet.

You need Windows 10 or 11 and about 450 MB of free space.

## Install

1. Open the [download page](https://github.com/ihabND/bookvar/releases/latest) and click **Bookvar-Setup.exe** (about 150 MB).
2. Open the file. You don't need an administrator password.
3. Windows may show a blue window: "Windows protected your PC". It does that with every new program that few people have
   installed so far. Click **More info**, then **Run anyway**.
4. Click through the installer. Then Bookvar opens.

After that, you find Bookvar in the Start menu.

**If there is no "Run anyway":** some new computers have "Smart App Control", which blocks all programs that Microsoft
doesn't know. Then Bookvar can't be installed on this computer for now. Please don't turn this protection off only for
Bookvar.

## Read

![A page of The Great Gatsby. A click on “her” has opened a short note about Catherine](windows-reading.png)

- Click a **name**, or a word such as "he" or "she", to see who it is. Nothing is said about later parts of the book.
- Click any **other word** for its meaning.
- **Ask the book** shows questions with answers. More of them appear as you read.
- Select some text to highlight it or to write a note.
- **Listen** reads the page aloud.
- **Settings** changes the font, the colours and how much the text is simplified. "Original" shows the book as it was written.
  If the marks in the text distract you, switch on "Quiet marks" (from version 1.0.1).

AI wrote the short sentences, the notes about people and the answers. They can contain mistakes. The original text is
always there to compare.

## Add a book

More books are on the [download page](https://github.com/ihabND/bookvar/releases). They end with `.bookvar`. Download one
and double-click it. The book is added and your library opens.

## Update

Download the new Bookvar-Setup.exe and open it. Your notes, highlights, added books and your place in each book stay.

## Remove

Open Windows **Settings**, then **Apps**, find Bookvar and click **Uninstall**. It asks if it should also delete your notes
and added books.

## Questions

**Why does a "he" or "she" sometimes show nothing?** Sometimes the book hasn't said yet who it is, and the name would give
something away. Sometimes Bookvar isn't sure, and a wrong name would be worse than none. If a person has no name in the
book, Bookvar shows the book's own words instead, such as "my father" (from version 1.0.1).

**Where are my notes?** Only on your computer, in the folder `%LOCALAPPDATA%\Bookvar`. Without Microsoft Edge, Bookvar
opens in your usual browser, which then keeps the notes. In the notes panel you can download them as a text file.

**It says that another program uses its place.** Restart the computer and open Bookvar again.

**Something else is wrong.** [Write what happened](https://github.com/ihabND/bookvar/issues). If you can, add the file
`bookvar.log` from the folder above. It doesn't contain your notes.
