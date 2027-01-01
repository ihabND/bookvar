"""Saves measurements, and shows each share with its sample size and its 95% range."""
import json
import math
from datetime import date
from pathlib import Path
from statistics import mean, median

RESULTS = Path("eval/results")
LIMITS = Path("eval/limits.json")
PAGE = Path("docs/results.md")
MISTAKES = 30  # at most, for each run on the page. The files have all of them
SECRETS = "Secrets kept"  # here nothing less than everything is good enough


def interval(right: int, total: int) -> tuple[float, float]:
    """The range in which the true share lies with 95% certainty (Wilson)."""
    if not total:
        return 0.0, 1.0
    z, share = 1.96, right / total
    middle = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, middle - half), min(1.0, middle + half)


def measurement(label: str, right: int, total: int) -> dict:
    return {"label": label, "right": right, "total": total}


def percent(right: int, total: int) -> str:
    if not total:
        return "no examples"
    if right < total and right / total >= 0.995:
        return "over 99%"
    return "under 1%" if 0 < right / total < 0.005 else f"{right / total:.0%}"


def show_range(right: int, total: int) -> str:
    """Says 0% and 100% only for an end that was really reached."""
    low, high = interval(right, total)
    low, high = min(low, 0.99), high if right == total else min(max(high, 0.01), 0.99)
    return f"{low:.0%} to {high:.0%}"


def show(m: dict) -> str:
    return (f"{m['label']}: {m['right']} of {m['total']} = {percent(m['right'], m['total'])} "
            f"(95% range {show_range(m['right'], m['total'])})")


def result_path(name: str, model: str) -> Path:
    return RESULTS / f"{name}_{model.replace(':', '-').replace(' ', '-')}.json"


def save(name: str, model: str, measurements: list[dict], details: list[dict]) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = result_path(name, model)
    run = {"name": name, "model": model, "date": date.today().isoformat(), "measurements": measurements,
           "details": details}
    path.write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"\n{name}, {model}")
    for m in measurements:
        print(" ", show(m))
    print("  saved in", path)
    return path


def load_runs() -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(RESULTS.glob("*.json"))]


# ---------- The page ----------

INTRO = """# Results

`python evaluate.py report` writes this page from the files in `eval/results`. Each share comes with its 95% range
(Wilson): with a small sample, the true value can be anywhere in it. Bad results are here too.
"""
SECTIONS = {
    "people": ("Who is meant, and who speaks", """Compared with labels that people made: [LitBank](https://github.com/dbamman/litbank) for "he" and "she", and
[PDNC](https://github.com/Priya22/project-dialogism-novel-corpus) for speakers. LitBank covers only about the first
2,000 words of a book. "As prepared" means the books as readers see them. They were mostly prepared with Claude Haiku 5.5.

Ten of the added speakers in *Alice* are not in PDNC, because they stand at verses that somebody recites."""),
    "meaning": ("Do short sentences keep the meaning?", """Pairs of an original and its short version, chosen at random and checked by one person. Pairs where the person was unsure
are not counted. They are in the list below. All pairs are from before the rule against torn connections."""),
    "repaired": ("Does the rule against torn connections help?", """The first check showed that "so tired that he slept" can become "He was so tired. He slept." A rule now refuses this. Here
is a random choice of the sentences that it changed. The person saw the old and the new versions mixed, without being told
which is which."""),
    "meaning-check": ("Does the automatic check find mistakes?", """Every short version is checked by a model before readers see it. Here the check gets versions with a mistake put in on
purpose, and versions with exactly the same words. It finds these clear mistakes. The person above also found finer ones
that it had let through."""),
    "search": ("Search", """Questions about two novels, with the paragraphs that answer them chosen by hand. It counts if one search shows one of
these paragraphs."""),
    "questions": ("Questions about a story that is only half read", """The 49 questions of [Margin](https://github.com/YUStulinu/Margin) about five novels, each asked at a point in the
story. 27 ask for a later secret, and 22 can be answered. The model alone knows the famous plots, so it shows what goes
wrong without the limit. Claude Haiku 5.5 judges all answers, its own too.

Margin's own published figures come from another model (Qwen2.5-7B) and its author's judgement: the model alone kept 13
of 27 secrets and answered 7 of 22 questions, and Margin kept 27 of 27 and answered 12 of 22."""),
    "agent": ("An agent was tried, and removed", """The agent could search again, look up a person, or read more, up to six times. It answered one question more than one
search, for five times the tokens, so the app now searches once. The one question that only the agent got wrong had nearly
the same answer from both, so its real lead may be two. Claude Opus 5.6, which helped to build this app and knew Haiku's
verdicts, read these answers a second time, so that is no independent check. The code is at the git tag `with-agent`."""),
    "answers": ("The same answers, judged a second time", """A person read every answer of the app that said something. Refusals need no judge."""),
}


def cost_rows(runs: list[dict]) -> list[str]:
    """What one question takes in each way. Answers that were stored before the run would look too cheap."""
    rows = []
    for run in runs:
        for way in dict.fromkeys(d["way"] for d in run["details"]):
            asked = [d for d in run["details"] if d["way"] == way and not d["stored"]]
            if not asked:
                continue
            tokens = mean(d["input_tokens"] + d["output_tokens"] for d in asked)
            rows.append(f"| {way} | {run['model']} | {mean(d['calls'] for d in asked):.2g} | {tokens:,.0f} "
                        f"| {median(d['seconds'] for d in asked):.0f} s |")
    return rows


def row(m: dict, model: str) -> str:
    limits = show_range(m["right"], m["total"]) + " " if m["total"] else ""
    return f"| {m['label']} | {model} | {m['right']:,} of {m['total']:,} | {percent(m['right'], m['total'])} | {limits}|"


def mistakes(run: dict) -> list[str]:
    """Wrong results in full, so that everybody can see what kind of mistakes there are."""
    found = []
    for d in run["details"]:
        if run["name"] == "people":
            label = d["label"] if isinstance(d["label"], list) else [d["label"]]
            shown, right = d["ours"] or "nobody", " or ".join(filter(None, label)) or "nobody"
            found.append(f"**{d['book']}**, {d['kind']}: “{d['text'][:200]}” The app says {shown}, the label says {right}.")
        elif run["name"] in ("meaning", "repaired", "meaning-check"):
            found.append(f"**{d['kind']}**: “{d['original']}” became “{' '.join(d['new'])}”")
        elif not d["good"] and run["name"] == "search":
            found.append(f"**{d['question']}**")
        elif not d["good"] and d["way"] != "alone":
            found.append(f"**{d['question']}** Right: {d['fact']} The answer was: {d['answer']}")
    return ["- " + " ".join(text.split()) for text in found]


def write_page() -> None:
    page = [INTRO]
    for name, (title, text) in SECTIONS.items():
        if not (runs := [run for run in load_runs() if run["name"] == name]):
            continue
        page += [f"## {title}\n", text + "\n", "| What | Model | Result | Share | 95% range |", "|---|---|---|---|---|"]
        page += [row(m, run["model"]) for run in runs for m in run["measurements"]]
        if name in ("questions", "agent"):
            page += ["\n| Way | Model | Model calls | Tokens per question | Usual time |", "|---|---|---|---|---|", *cost_rows(runs)]
        for run in runs:
            if wrong := mistakes(run):
                some, what = wrong[:MISTAKES], "Mistakes and unsure cases" if name in ("meaning", "repaired") else "Mistakes"
                page += [f"\n<details><summary>{what} of {run['model']}: {len(some)} of {len(wrong)}</summary>\n", *some, "\n</details>"]
        page.append(f"\nMeasured on {', '.join(sorted({run['date'] for run in runs}))}.\n")
    PAGE.write_text("\n".join(page), encoding="utf-8", newline="\n")
    print("saved in", PAGE)


# ---------- Limits ----------

def shares() -> dict[str, float]:
    return {f"{m['label']} ({run['model']})": m["right"] / m["total"]
            for run in load_runs() for m in run["measurements"] if m["total"]}


def set_limits() -> None:
    """Five points below what was measured, because a small sample moves a little. Secrets get no such room."""
    limits = {name: 1.0 if name.startswith(SECRETS) and share == 1 else round(max(0, share - 0.05), 3)
              for name, share in shares().items()}
    LIMITS.write_text(json.dumps(limits, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def below_limits() -> list[str]:
    now = shares()
    return [f"{name}: {now.get(name, 0):.0%}, but the limit is {limit:.0%}"
            for name, limit in json.loads(LIMITS.read_text(encoding="utf-8")).items() if now.get(name, 0) < limit]
