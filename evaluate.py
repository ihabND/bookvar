"""Measures how good the app is. The results go to eval/results.

python evaluate.py data                    downloads the labels that people made
python evaluate.py people                  scores the prepared books: who speaks, and who "he" and "she" are
python evaluate.py people --model NAME     asks this Ollama model again for the first parts, and scores its answers
python evaluate.py check meaning           shows you 51 sentences with their short version, and saves what you say
python evaluate.py meaning                 counts your answers
python evaluate.py meaning --model NAME    tests this model's own meaning check with sentences broken on purpose
"""
import argparse
import copy
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from evaluation import meaning, people, report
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
    parser.add_argument("what", choices=["data", "people", "meaning", "check"])
    parser.add_argument("set", nargs="?", choices=["meaning"], help="what you want to check")
    parser.add_argument("--model", help="an Ollama model that answers instead of the stored answers")
    args = parser.parse_args()
    tracing.start()
    if args.what == "data":
        download_labels()
    elif args.what == "people":
        measure_people(args.model)
    elif args.what == "check":
        {"meaning": meaning.check}[args.set or "meaning"]()
    elif args.model:
        report.save("meaning-check", args.model, *meaning.test_the_check(args.model))
    else:
        report.save("meaning", "as prepared", *meaning.by_hand())


if __name__ == "__main__":
    main()
