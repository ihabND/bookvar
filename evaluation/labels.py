"""Shows examples one after another and saves what a person says about them."""
import json
import textwrap
from pathlib import Path

PATH = Path("eval/labels.jsonl")
ANSWERS = {"y": True, "n": False, "?": None}


def load(name: str) -> dict[str, bool | None]:
    """{id: label}; None means that the person was unsure."""
    if not PATH.exists():
        return {}
    rows = [json.loads(line) for line in PATH.read_text(encoding="utf-8").splitlines()]
    return {row["id"]: row["label"] for row in rows if row["set"] == name}


def ask(name: str, items: list[dict], question: str) -> None:
    """Asks only about items without a label, and saves after every answer. An item can have its own question."""
    done = load(name)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    for number, item in enumerate(items, 1):
        if item["id"] in done:
            continue
        print(f"\n{'─' * 90}\n{number} of {len(items)}\n")
        for line in item["text"].splitlines():
            print(textwrap.fill(line, 90, subsequent_indent="  " if line.startswith("- ") else ""))
        reply = ""
        while reply not in (*ANSWERS, "q"):
            reply = input(f"\n{item.get('question', question)}  y = yes, n = no, ? = unsure, q = stop: ").strip().lower()
        if reply == "q":
            print("Saved. Run the same command again to continue.")
            return
        with PATH.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps({"set": name, "id": item["id"], "label": ANSWERS[reply]}) + "\n")
    print("\nAll done, thank you.")
