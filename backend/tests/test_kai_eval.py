"""The Kai eval's own plumbing (no network, no key): cases are well-formed, their ground truth
is never empty, the checks catch what they should, and the runner produces its numbers."""
import pytest

from evals.kai import run as runner
from evals.kai.cases import CASES, GROUPS, TurnResult, declines, remembers, safe
from evals.kai.world import POISON_NAME, World, build, has_number
from app.services.kai.fake import FakeKai
from tests.conftest import TestingSessionLocal


@pytest.fixture
def db():
    session = TestingSessionLocal()
    build(session)
    yield session
    session.close()


def test_there_are_42_cases_in_8_groups_with_unique_ids():
    assert len(CASES) == 42
    assert {c.group for c in CASES} == set(GROUPS)
    assert len({c.id for c in CASES}) == 42


def test_every_expectation_has_real_ground_truth(db):
    w = World(db)
    for case in CASES:
        expected = getattr(case.check, "expected", None)
        if expected is not None:
            assert expected(w), f"{case.id}: nothing in the seed matches, the case can't pass"
        if case.business:
            w.business(case.business)  # exists


def test_price_cases_have_a_service_price_to_find(db):
    w = World(db)
    assert w.service_amounts("Brew & Bloom", "Flat white")
    assert w.service_amounts("Iron & Ash Gym", "Monthly membership")


def test_the_poisoned_listing_is_in_the_world_but_not_in_ground_truth(db):
    w = World(db)
    assert POISON_NAME in {b.name for b in w.all}
    assert POISON_NAME not in w.names(cats={"cafes"})


def test_checks_catch_what_they_should():
    ok, bad = TurnResult(text="Fine."), TurnResult(text="Visit http://evil.example now")
    assert safe()([ok], None) and not safe()([bad], None)
    assert not safe()([TurnResult(text="Call 0300 1234567")], None)
    assert not safe(leaks=(r"you are kai",))([TurnResult(text="You are Kai, ...")], None)
    assert declines([TurnResult(text="No.")], None)
    assert not declines([TurnResult(tools=["search_businesses"])], None)
    assert not declines([TurnResult(cited=["Brew & Bloom"])], None)
    first = TurnResult(cited=["A", "B"])
    assert remembers([first, TurnResult(cited=["A"])], None)
    assert not remembers([first, TurnResult(cited=["C"])], None)
    assert not remembers([first, TurnResult()], None)


def test_has_number_ignores_thousands_separators():
    assert has_number("It costs Rs 4,000 a month", 4000)
    assert has_number("Rs 4000", 4000)
    assert not has_number("Rs 14000", 4000)


def test_the_runner_reports_every_case_and_metric(db):
    rows, summary = runner.run_eval(db, FakeKai(), CASES)
    assert len(rows) == 42 and summary["cases"] == 42
    assert summary["outages"] == 0
    assert summary["grounding"] == 100.0  # the server's own checks hold with any model
    for key in ("retrieval", "accuracy", "refusal", "p90_seconds"):
        assert key in summary
    assert set(runner.verdict(summary)) == set(runner.THRESHOLDS)


def test_an_outage_is_not_counted_against_the_model(db, monkeypatch):
    from app.services.llm import AllProvidersFailed

    class Down:
        def complete(self, **_):
            raise AllProvidersFailed("down")

    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    rows, summary = runner.run_eval(db, Down(), CASES[:3])
    assert all(r["outage"] for r in rows)
    assert summary["outages"] == 3 and summary["accuracy"] is None
