"""The feed eval's verdict (`evals/recs/run.py`): judged on many runs, never on one lucky one."""
import pytest

from evals.recs.run import NEW, OLD, average, check, compare


def run(recall=0.02, ndcg=-0.02, new_share=0.45, categories=5.7):
    old = {"recall@10": 0.70, "ndcg@10": 0.49, "new_share@10": 0.33,
           "categories@6_with_2_interests": 4.2}
    return {OLD: old, NEW: {"recall@10": 0.70 + recall, "ndcg@10": 0.49 + ndcg,
                            "new_share@10": new_share,
                            "categories@6_with_2_interests": categories}}


def test_the_difference_is_paired_and_averaged():
    runs = [run(recall=0.01), run(recall=0.03), run(recall=-0.01)]
    out = compare(runs, "recall@10")
    assert out["difference"] == pytest.approx(0.01)
    assert (out["wins"], out["runs"]) == (2, 3)
    assert out["margin"] == pytest.approx(1.96 * 0.02 / 3 ** 0.5)
    assert average(runs)[NEW]["recall@10"] == pytest.approx(0.71)


def test_a_good_feed_passes_every_check():
    assert all(check([run(), run(recall=0.03)]).values())


@pytest.mark.parametrize(("runs", "failing"), [
    ([run(recall=0.30), run(recall=-0.10), run(recall=-0.10)], "recall"),  # one lucky run
    ([run(ndcg=-0.06)], "nDCG"),
    ([run(new_share=0.29)], "new businesses"),
    ([run(categories=2.9)], "categories"),
])
def test_each_check_can_fail(runs, failing):
    failed = [label for label, ok in check(runs).items() if not ok]
    assert len(failed) == 1 and failing in failed[0]
