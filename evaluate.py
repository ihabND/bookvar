"""Measures how good the app is. The results go to eval/results.

python evaluate.py data                    downloads the labels that people made
python evaluate.py people                  scores the prepared books: who speaks, and who "he" and "she" are
python evaluate.py people --model NAME     asks this Ollama model again for the first parts, and scores its answers
python evaluate.py check meaning           shows you 51 sentences with their short version, and saves what you say
python evaluate.py meaning                 counts your answers
python evaluate.py check repaired          the same for 15 sentences that a new rule changed, in their old and new version
python evaluate.py repaired                counts your answers
python evaluate.py meaning --model NAME    tests this model's own meaning check with sentences broken on purpose
python evaluate.py search                  asks 16 questions, and checks if one search finds the right passage
python evaluate.py search --model NAME     the same for the agent, which can search again
python evaluate.py questions               asks 49 questions about five novels in three ways, and lets Claude Haiku judge
python evaluate.py check answers           shows you the agent's answers, and saves what you say
python evaluate.py answers                 counts your answers, and compares them with the judging model
python evaluate.py report                  writes docs/results.md from the saved results
python evaluate.py limits                  fails if a saved result is worse than its limit in eval/limits.json
python evaluate.py limits --set            makes new limits from the saved results
"""
import argparse
import copy
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from evaluation import meaning, people, questions, report
from simplifier import llm, search, tracing
from simplifier.people import mark_people

GITHUB = "https://raw.githubusercontent.com"
PREPARED = ["11", "43", "2554", "4217", "1342"]
COMPARED = ["11", "4217"]  # the books in which another model is asked again
PARTS = 2                  # they contain LitBank's sample


def download_labels() -> None:
    """LitBank and PDNC are CC BY 4.0, Margin is MIT. The README names them."""
    files = {}
    for book_id, name in people.LITBANK.items():
        for ending in ("ann", "txt"):
            files[f"litbank_{book_id}.{ending}"] = f"dbamman/litbank/master/coref/tsv/{name}_brat.{ending}"
    for book_id, name in people.PDNC.items():
        files[f"pdnc_{book_id}.csv"] = f"Priya22/project-dialogism-novel-corpus/master/data/{name}/quotation_info.csv"
    files["margin_questions.jsonl"] = "YUStulinu/Margin/main/bench/companion.jsonl"
    files["margin_results.json"] = "YUStulinu/Margin/main/results/companion.json"
    people.LABELS.mkdir(parents=True, exist_ok=True)

    def download(name: str) -> str:
        with urllib.request.urlopen(f"{GITHUB}/{files[name]}", timeout=60) as response:
            (people.LABELS / name).write_bytes(response.read())
        return name

    with ThreadPoolExecutor(8) as pool:
        for name in pool.map(download, files):
            print("downloaded", name)


def is_prepared(book_id: str) -> bool:
    return (search.DATA / book_id / "vectors.npy").exists()


def measure_people(model: str | None) -> None:
    measurements, details = [], []
    for book_id in filter(is_prepared, COMPARED if model else PREPARED):
        book, characters = copy.deepcopy(search.load_book(book_id))
        last = None
        if model:
            with llm.only(model):
                mark_people(book, characters, PARTS)
            last = [part for chapter in book["chapters"] for part in chapter["parts"]][PARTS - 1][1]
        scores = [] if model else [people.early_names(book, characters)]
        if book_id in people.PDNC:
            scores.append(people.speakers(book, characters, last))
        if book_id in people.LITBANK:
            scores.append(people.pronouns(book, characters))
        for found, wrong in scores:
            measurements += found
            details += [{"book": book["title"], **d} for d in wrong]
    report.save("people", model or "as prepared", measurements, details)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["data", "people", "meaning", "repaired", "search", "questions", "answers", "check", "report", "limits"])
    parser.add_argument("checked", nargs="?", choices=["meaning", "repaired", "answers"], default="meaning", help="what you want to check")
    parser.add_argument("--set", action="store_true", help="make new limits")
    parser.add_argument("--model", help="the model that answers, such as qwen3:8b. claude-haiku-5-5 counts towards your Claude plan, "
                             "and answers the 49 questions if you name no model")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # some terminals can't show every sign of a book otherwise
    tracing.start()
    if args.what == "data":
        download_labels()
    elif args.what == "people":
        measure_people(args.model)
    elif args.what == "check":
        questions.check(args.model or llm.CLAUDE_MODEL) if args.checked == "answers" else meaning.check(args.checked)
    elif args.what == "meaning" and args.model:
        report.save("meaning-check", args.model, *meaning.test_the_check(args.model))
    elif args.what in ("meaning", "repaired"):
        report.save(args.what, "as prepared", *meaning.by_hand(args.what))
    elif args.what == "search":
        report.save("search", args.model or llm.EMBEDDING_MODEL, *questions.measure_search(args.model))
    elif args.what == "questions":
        report.save("questions", args.model or llm.CLAUDE_MODEL, *questions.measure(args.model or llm.CLAUDE_MODEL))
    elif args.what == "answers":
        report.save("answers", args.model or llm.CLAUDE_MODEL, *questions.by_hand(args.model or llm.CLAUDE_MODEL))
    elif args.what == "report":
        report.write_page()
    elif args.set:
        report.set_limits()
    elif problems := report.below_limits():
        sys.exit("Worse than the limit:\n" + "\n".join(problems))


if __name__ == "__main__":
    main()
