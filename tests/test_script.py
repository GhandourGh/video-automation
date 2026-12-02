from vam.config import StoryCfg
from vam.stages.script import deterministic_problems, max_overlap, split_sentences


def test_split_sentences_keeps_quotes():
    s = split_sentences('He smiled. "Hold this," she said. Then silence! Done?')
    assert s == ['He smiled.', '"Hold this," she said.', 'Then silence!', 'Done?']


def test_overlap_detects_reuse():
    a = "the quick brown fox jumps over the lazy dog near the river bank today"
    assert max_overlap(a, [a]) == 1.0
    assert max_overlap(a, ["completely different words in another order entirely here"]) == 0.0


def test_deterministic_checks():
    cfg = StoryCfg(words_min=10, words_max=50)
    script = {"title": "A good enough title", "scenes": [{"narration": "one two three", "visual": "x"}] * 8}
    assert deterministic_problems(script, cfg, []) == []
    short = {"title": "A good enough title", "scenes": [{"narration": "one", "visual": "x"}] * 3}
    probs = deterministic_problems(short, cfg, [])
    assert any("8-14 scenes" in p for p in probs) and any("words" in p for p in probs)
