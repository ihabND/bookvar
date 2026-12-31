from evaluation.report import interval, percent
from simplifier import llm


def test_interval_is_honest_about_small_samples():
    low, high = interval(76, 78)
    assert (round(low, 2), round(high, 2)) == (0.91, 0.99)


def test_a_share_is_never_rounded_to_all_or_nothing():
    assert [percent(*p) for p in ((1043, 1046), (1, 1000), (5, 5), (0, 27), (76, 78))] == [
        "over 99%", "under 1%", "100%", "0%", "97%"]


def test_only_one_model_is_used(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm, "call_ollama", lambda *a: {"from": llm.MODEL})
    monkeypatch.setattr(llm, "call_claude", lambda *a: {"from": "claude"})
    monkeypatch.setattr(llm, "use_claude", True)
    llm.ask("s", "u", {})
    with llm.only("qwen3:8b"):
        assert llm.ask("s", "u", {}) == {"from": "qwen3:8b"}
    assert llm.ask("s", "u", {}) == {"from": "claude"}
