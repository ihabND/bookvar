"""What the agent can do with a book. The position is fixed in code, so no tool can show text the reader hasn't read."""
import re
from collections.abc import Callable

from simplifier import llm, search

PASSAGES = 5  # ten shorter ones, or a search for rare words as well, found no more in the same amount of text
MOST_PARAGRAPHS = 40
MOST_CHARACTERS = 10000  # of one reply, so that several replies fit into the model's memory
RECENT_CHARACTERS = 1500


class BookTools:
    """The docstrings of the tools are what the model reads."""

    def __init__(self, book_id: str, position: int):
        """position is the number of the last paragraph that has been read."""
        self.book, self.characters = search.load_book(book_id)
        self.chunks, self.vectors = search.load_index(book_id)
        self.only_new = False  # the agent turns this on: a second search then leaves out what the first one has shown
        self.found: set[int] = set()
        self.start = search.story_start(self.book)
        self.position = max(0, min(position, len(self.book["paragraphs"]) - 1))
        self.read_so_far = search.get_text(self.book, self.start, self.position)

    def all(self) -> list[Callable]:
        return [self.search_passages, self.find_person, self.read_paragraphs, self.chapter_summary]

    def show(self, first: int, last: int) -> str:
        """The paragraphs with their numbers. Every text of the book goes through here."""
        numbers = range(max(first, self.start), min(last, self.position) + 1)
        return "\n".join(f"[{n}] {' '.join(self.book['paragraphs'][n]['original'])}" for n in numbers)

    def show_passages(self, chunks: list[dict]) -> str:
        chunks = sorted(chunks, key=lambda chunk: chunk["first"])
        return "\n\n".join(self.show(c["first"], c["last"]) for c in chunks)[:MOST_CHARACTERS]

    def read_chunks(self) -> list[int]:
        return [i for i, chunk in enumerate(self.chunks) if self.start <= chunk["first"] <= self.position]

    def search_passages(self, query: str) -> str:
        """Finds the passages that fit best to a question or a description. Use it first for most questions.

        Args:
            query: what the passage should be about, in a few words or a short sentence
        """
        vector = llm.embed([str(query)])[0]
        chunks = [i for i in self.read_chunks() if i not in self.found]
        best, size = [], 0
        for i in sorted(chunks, key=lambda i: -float(self.vectors[i] @ vector))[:PASSAGES]:
            size += len(self.chunks[i]["text"])
            if best and size > MOST_CHARACTERS:
                break
            best.append(i)
        if self.only_new:
            self.found.update(best)
        return self.show_passages([self.chunks[i] for i in best]) or "There are no other passages."

    def find_person(self, name: str) -> str:
        """Shows the names of a person and the first and latest passages in which the person is named.

        Args:
            name: one name of the person, as the book writes it
        """
        name = re.sub(r"^(?:the|an?) ", "", str(name).strip(), flags=re.I)
        person = next((c for c in self.characters if name.lower() in {f.lower() for f in c["forms"]}), None)
        names = [f for f in (person["forms"] if person else [name]) if search.mentions(self.read_so_far, [f])]
        form = next((f for f in person["forms"] if f.lower() == name.lower()), name) if person else name
        if not name or not names or person and not search.is_known(form, person, self.read_so_far):
            return f"Nobody called “{name}” has appeared so far."
        named = [i for i in self.read_chunks()
                 if search.mentions(self.show(self.chunks[i]["first"], self.chunks[i]["last"]), names)]
        chosen = [self.chunks[i] for i in sorted({*named[:2], *named[-3:]})]
        return f"Names so far: {', '.join(names)}\n\n{self.show_passages(chosen)}"

    def read_paragraphs(self, first: int, last: int) -> str:
        """Reads paragraphs in order. Use it to see what happens just before or after a passage. At most 40 at once.

        Args:
            first: number of the first paragraph
            last: number of the last paragraph
        """
        first, last = max(int(first), self.start), int(last)
        if first > min(last, self.position):
            return f"There is nothing to read there. The paragraphs read so far are {self.start} to {self.position}."
        return self.show(first, min(last, first + MOST_PARAGRAPHS - 1))[:MOST_CHARACTERS]

    def chapter_summary(self, chapter: int) -> str:
        """A short summary of a finished chapter. Use it for questions about a longer part of the story.

        Args:
            chapter: number of the chapter, counted from 1
        """
        finished = [c for c in self.book["chapters"]
                    if self.start <= c["parts"][0][0] and c["parts"][-1][1] <= self.position]
        if not 1 <= int(chapter) <= len(finished):
            titles = ", ".join(f"{n} = {c['title']}" for n, c in enumerate(finished, 1))
            return f"This chapter is not finished yet. Finished so far: {titles or 'none'}."
        found = finished[int(chapter) - 1]
        return f"{found['title']}: {found.get('summary') or 'There is no summary of this chapter.'}"

    def recent(self) -> str:
        """The last text that has been read."""
        return self.show(self.position - 30, self.position)[-RECENT_CHARACTERS:]
