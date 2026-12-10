"""Module 8 R2: names nobody may take, because they'd pass for Khojlo itself or for its
Verified badge (BR-26). Read through `text_normalize`, so "Kh0jlo" and "v e r i f i e d"
count too. Admin accounts are exempt.

A name that already exists isn't checked again until someone changes it.
"""
from __future__ import annotations

import re

from app.services.text_normalize import clean, words

_KHOJLO = re.compile(clean(r"khoj+[li]+o+|کھوجلو"))
# As they read once the letter tricks are undone.
_BUSINESS = {"official": "official", "offical": "official", "verified": "verified",
             clean("آفیشل"): "official"}
_PERSON = {**_BUSINESS, "support": "support", "admin": "admin", "administrator": "admin"}

FALLBACK_NAME = "Khojlo user"


def _reserved(name: str, reserved: dict[str, str]) -> str | None:
    text = words(name).lower()
    if _KHOJLO.search(re.sub(r"[\W_]+", "", text)):
        return "Khojlo"
    return next((reserved[w] for w in re.split(r"[\W_]+", text) if w in reserved), None)


def business_name_problem(name: str) -> str | None:
    """Why a business can't have this name, or None if it can."""
    word = _reserved(name, _BUSINESS)
    if word is None:
        return None
    if word == "Khojlo":
        return "“Khojlo” can’t be part of a business’s name."
    return f"Leave “{word}” out of the name. The Verified badge shows that instead."


def person_name_problem(name: str) -> str | None:
    """Why a person can't have this name, or None if they can."""
    word = _reserved(name, _PERSON)
    return None if word is None else f"“{word}” can’t be part of your name. Please use your own."


def safe_person_name(name: str) -> str:
    """For Google sign-ups, where there's no form to show an error on."""
    return FALLBACK_NAME if person_name_problem(name) else name
