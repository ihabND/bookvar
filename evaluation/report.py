"""Saves measurements, and shows each share with its sample size and its 95% range."""
import json
import math
from datetime import date
from pathlib import Path

RESULTS = Path("eval/results")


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


def show(m: dict) -> str:
    low, high = interval(m["right"], m["total"])
    return (f"{m['label']}: {m['right']} of {m['total']} = {percent(m['right'], m['total'])} "
            f"(95% range {low:.0%} to {high:.0%})")


def save(name: str, model: str, measurements: list[dict], details: list[dict]) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{name}_{model.replace(':', '-').replace(' ', '-')}.json"
    run = {"name": name, "model": model, "date": date.today().isoformat(), "measurements": measurements,
           "details": details}
    path.write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"\n{name}, {model}")
    for m in measurements:
        print(" ", show(m))
    print("  saved in", path)
    return path
