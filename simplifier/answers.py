"""Answers questions about a book: one search, one answer, and every answer needs a real quote."""
import re

from simplifier import llm, search, tracing
from simplifier.search import NOT_YET
from simplifier.tools import BookTools

ANSWER_PROMPT = f"""A reader is in the middle of a novel and asks a question about it. First copy one to three short quotes from the paragraphs that answer the question. Copy them word for word, each from one paragraph, with the number of the paragraph. Then answer in one to three short sentences with everyday words. Use only the text below. Never add anything you know from elsewhere. If the text does not answer the question, give no quotes and answer: {NOT_YET}"""
QUOTE = llm.make_object(paragraph={"type": "integer"}, text={"type": "string"})
ANSWER = llm.make_object(quotes=llm.make_list(QUOTE), answer={"type": "string"})


def real_quotes(quotes: list[dict], tools: BookTools) -> list[dict]:
    """The quotes that are in the text read so far, in the book's own spelling and with the right paragraph."""
    found = []
    for quote in quotes:
        words = re.findall(r"\w+", quote["text"])
        if len(words) < 3:
            continue
        pattern = re.compile(r"\b" + r"[\W_]+".join(map(re.escape, words)) + r"\b[.,;:!?…]*", re.I)
        # the paragraph that the model named comes first
        for number in sorted(range(tools.start, tools.position + 1), key=lambda n: n != quote["paragraph"]):
            if match := pattern.search(" ".join(tools.book["paragraphs"][number]["original"])):
                found.append({"paragraph": number, "text": match[0]})
                break
    return found


def answer(question: str, tools: BookTools) -> dict:
    """{"answer": ..., "quotes": [...]}. An answer without a real quote, or with a later person, is not shown."""
    with tracing.span("ask the book"):
        texts = [tools.search_passages(question), tools.recent()]
        user = "\n\n".join(texts) + f"\n\nQuestion: {question}"
        reply = llm.ask(ANSWER_PROMPT, user, ANSWER, purpose="answer")
        if not reply:
            raise llm.NotAvailable(llm.NO_ANSWER)
        quotes = real_quotes(reply["quotes"], tools)
        if not quotes or search.names_too_early(reply["answer"], tools.characters, tools.read_so_far):
            return {"answer": NOT_YET, "quotes": []}
        return {"answer": reply["answer"], "quotes": quotes}
