import pytest
from sqlalchemy.engine import make_url

from app.jobs.local_db import _fingerprint, check_source


@pytest.mark.parametrize("url", [
    "postgresql+psycopg2://localhost:5432/khojlo_ai",  # it would delete its own source
    "sqlite:///demo.db",
])
def test_refuses_a_source_that_is_not_the_team_database(url):
    with pytest.raises(SystemExit):
        check_source(make_url(url))


def test_accepts_the_team_database():
    check_source(make_url("postgresql://user:pw@db.example.com:5432/postgres"))


def test_fingerprint_ignores_order_but_not_content():
    assert _fingerprint(b"a\nb\n") == _fingerprint(b"b\na\n")
    assert _fingerprint(b"a\nb\n") != _fingerprint(b"a\nc\n")
