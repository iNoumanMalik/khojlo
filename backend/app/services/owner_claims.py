"""Module 8 R2: "Owner's claim, not checked by Khojlo" (FR-37).

A listing may say it's halal certified or PTA approved, and Khojlo can't check that. Rather
than forbid it, the business page repeats the claim under that heading. Worked out when the
page opens; nothing is stored, and no flag is raised.
"""
from __future__ import annotations

import re

from app.models.business import BusinessProfile
from app.services.moderation_rules import business_text
from app.services.text_normalize import clean

_OK = r"(?:approved|certified|certificate|certification|licen[cs]ed|registered|verified)"
_NOT = r"(?<!not )(?<!non )(?<!non-)"


def _body(*names: str) -> str:
    """An authority's name, then "approved", "certified" and the like."""
    return rf"\b{_NOT}(?:{'|'.join(names)})[\s-]+{_OK}\b"


_CLAIMS: list[tuple[str, re.Pattern]] = [(label, re.compile(clean(p), re.IGNORECASE))
                                         for label, p in (
    ("Halal certified", _body("halal") + r"|حلال\s+(?:سرٹیفا?ی?ی?ڈ|سند\s+یافتہ)"),
    ("Food authority approved",
     _body("pfa", "sfa", "kpfa", "ifa", r"(?:\w+\s+)?food\s+authority")),
    ("PTA approved", _body("pta")),
    ("PSQCA approved", _body("psqca")),
    ("DRAP approved", _body("drap")),
    ("ISO certified", rf"\b{_NOT}iso[\s-]*(?:\d+\S*\s+)?{_OK}\b"),
    ("Government approved", _body("govt?", "government", "hec", "pmdc", "pmc", "secp")),
    ("Doctor approved", rf"\b{_NOT}(?:doctors?|dermatologists?)[\s-]+(?:approved|recommended)\b"),
    ("100% original", r"\b100\s?(?:%|percent)\s+(?:original|genuine|authentic|pure|organic)\b"
                      r"|سو\s+فیصد\s+(?:اصلی|خالص)"),
)]


def find(b: BusinessProfile) -> list[str]:
    """What this listing claims about itself, as short labels."""
    text = clean(business_text(b))
    return [label for label, pattern in _CLAIMS if pattern.search(text)]
