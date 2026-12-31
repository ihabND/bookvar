from simplifier.clean import build_book, split_into_parts
from simplifier.vocabulary import is_uncommon, measure

RAW = ("Title: My Book\nAuthor: A Writer\n*** START OF THE PROJECT GUTENBERG EBOOK MY BOOK ***\n"
       "PART I\nCHAPTER I\nCHAPTER II\nCHAPTER III\n\nPART I\n\nCHAPTER I\n\n" + "The _old_ man\nwalked home. " * 80 +
       "\n\nCHAPTER II\n\n" + "She slept. " * 120 +
       "\n\nCHAPTER III\n\nShe left.\n*** END OF THE PROJECT GUTENBERG EBOOK MY BOOK ***\nlicence")


def test_build_book():
    book = build_book(RAW, "1")
    assert (book["title"], book["author"]) == ("My Book", "A Writer")
    assert [c["title"] for c in book["chapters"]] == ["Part I, Chapter I", "Part I, Chapter II", "Part I, Chapter III"]
    text = " ".join(s for p in book["paragraphs"] for s in p["original"])
    assert "The old man walked home." in text and "licence" not in text


def test_parts_split_long_and_keep_short():
    assert split_into_parts([100] * 30) == [[0, 14], [15, 29]]
    assert split_into_parts([200, 300]) == [[0, 1]]


def test_book_without_chapters_is_one_chapter():
    raw = RAW.replace("CHAPTER", "").replace("PART I", "")
    assert len(build_book(raw, "1")["chapters"]) == 1


def test_words_are_ranked_from_hardest():
    result = measure([{"original": ["The forlorn sisters saw a sister in frippery."]}])
    words = [w[0] for w in result["words"]]
    assert words[:2] == ["frippery", "forlorn"]
    assert words.count("sister") == 1 and "sisters" not in words
    assert is_uncommon("whilst") and not is_uncommon("house")
    assert measure([{"original": ["He franked the letter."]}])["words"][0][0] != "frank"
