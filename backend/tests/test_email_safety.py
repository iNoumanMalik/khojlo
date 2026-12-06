"""Email safety: no bounces to dummy addresses, and tests never reach a real SMTP server."""
import logging

import pytest

from app.core.config import settings
from app.services import email_service


class _FakeSMTP:
    sent: list = []

    def __init__(self, *a, **k): ...
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def starttls(self): ...
    def login(self, *a): ...
    def send_message(self, message): _FakeSMTP.sent.append(message["To"])


@pytest.fixture
def smtp_on(monkeypatch):
    _FakeSMTP.sent = []
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.test")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "u")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "p")
    monkeypatch.setattr("smtplib.SMTP", _FakeSMTP)
    return _FakeSMTP


@pytest.mark.parametrize("address", [
    "owner@khojlo.app", "Ali@Khojlo.App", "x@example.com", "a@mail.test", "a@b.invalid",
])
def test_dummy_addresses_are_detected(address):
    assert email_service.is_dummy_address(address)


@pytest.mark.parametrize("address", ["me@gmail.com", "me+owner@gmail.com", "a@khojlo.app.evil.com"])
def test_real_addresses_are_not_dummy(address):
    assert not email_service.is_dummy_address(address)


def test_dummy_address_is_skipped_and_logged(smtp_on, caplog):
    with caplog.at_level(logging.INFO):
        email_service.send_account_notice(
            to="owner@khojlo.app", subject="Your Khojlo account has been banned",
            heading="h", body="b")
    assert smtp_on.sent == []
    assert "owner@khojlo.app" in caplog.text


def test_real_address_still_sends(smtp_on):
    email_service.send_account_notice(to="me@gmail.com", subject="s", heading="h", body="b")
    assert smtp_on.sent == ["me@gmail.com"]


def test_dummy_otp_code_is_logged_in_development(smtp_on, caplog):
    with caplog.at_level(logging.INFO):
        email_service.send_verify_email_otp("customer@khojlo.app", "123456")
    assert "123456" in caplog.text
    assert smtp_on.sent == []


def test_otp_code_is_not_logged_in_production(smtp_on, caplog, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with caplog.at_level(logging.INFO):
        email_service.send_verify_email_otp("customer@khojlo.app", "123456")
    assert "123456" not in caplog.text


def test_tests_cannot_reach_real_smtp():
    import smtplib
    with pytest.raises(AssertionError):
        smtplib.SMTP("smtp.gmail.com", 587)
