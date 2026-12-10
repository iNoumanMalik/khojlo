"""Module 8's text rules as they were at the 60% evaluation, frozen on 10 Dec 2026 so the
eval can always compare "then" with "now". Copied from moderation_rules.py; don't improve it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.moderation import FlagLabel


@dataclass(frozen=True)
class Hit:
    rule: str
    label: FlagLabel
    detail: str
    excerpt: str = ""


def _words(*items: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(items) + r")\b", re.IGNORECASE)


# ─────────────── text patterns ───────────────
LINK = re.compile(
    r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|pk|net|org|io|co|shop|store)(?:/\S*)?\b",
    re.IGNORECASE,
)
# Pakistani mobile numbers: 0300 1234567, +92 300-1234567, 0092 3001234567.
PHONE = re.compile(r"(?:\+92|0092|\b0)\s?3\d{2}[\s-]?\d{7}\b")
WHATSAPP = _words(r"wh?ats?\s?app", r"wa\.me", r"watsap")
WALLET = _words(
    r"jazz\s?cash", r"easy\s?paisa", r"sada\s?pay", r"naya\s?pay", r"raast",
    r"bank\s+transfer", r"send\s+(?:the\s+)?(?:money|payment|amount)", r"pay(?:ment)?\s+first",
)
ADVANCE = _words(
    r"advance", r"pehle", r"pahle", r"upfront", r"booking\s+(?:fee|amount)",
    r"token\s+(?:money|amount)", r"registration\s+fee", r"security\s+deposit",
)
PRIZE = _words(r"you(?:'ve|\s+have)?\s+won", r"lucky\s+draw", r"inaam", r"jackpot",
               r"prize\s+money")
PRIZE_ASK = _words(r"claim", r"fee", r"send", r"call", r"contact")
VULGAR = _words(
    # English
    r"fuck\w*", r"motherfuck\w*", r"shit", r"bitch\w*", r"bastards?", r"assholes?",
    r"sluts?", r"whores?", r"dicks?", r"pussy", r"cunts?",
    # Roman Urdu
    r"chutiy[ae]", r"chutia", r"harami", r"haramzad[ai]", r"kanjar[i]?", r"gandu",
    r"b[eh]h?[ae]nchod", r"bhanchod", r"mad[ae]rchod", r"randi", r"bhosd\w*", r"gashti",
    r"kutt[iy]",
)
ADULT = _words(
    r"escorts?", r"call\s?girls?", r"happy\s+ending", r"nudes?", r"xxx", r"porn\w*",
    r"adult\s+(?:videos?|movies?|content|services?)", r"sexy\s+massage", r"body\s+to\s+body",
    r"hook\s?ups?",
)
PROHIBITED = _words(
    r"charas", r"cocaine", r"heroin", r"ganja", r"marijuana", r"weed", r"hashish",
    r"shar[a]?ab", r"liquor", r"crystal\s+meth", r"meth",
    r"fake\s+(?:cnic|degrees?|documents?|passports?|licen[cs]es?)",
    r"unlicensed\s+(?:guns?|pistols?|weapons?)",
)


def _excerpt(text: str, match: re.Match, width: int = 50) -> str:
    """The match in context, kept within its own field (fields are joined by newlines),
    so editing another field doesn't change it."""
    line_start = text.rfind("\n", 0, match.start()) + 1
    line_end = text.find("\n", match.end())
    line_end = len(text) if line_end == -1 else line_end
    start = max(line_start, match.start() - width)
    end = min(line_end, match.end() + width)
    snippet = " ".join(text[start:end].split())
    return ("…" if start > line_start else "") + snippet + ("…" if end < line_end else "")


def _first(pattern: re.Pattern, text: str) -> re.Match | None:
    return pattern.search(text) if text else None


# Rules that only apply to reviews: a review has no reason to carry contact details.
REVIEW_ONLY_RULES = ("link_in_review", "phone_in_review", "whatsapp_in_review")
TEXT_RULES = (*REVIEW_ONLY_RULES, "advance_payment", "prize_scam", "vulgar_language",
              "adult_services", "prohibited_items")


def scan_text(text: str, *, review: bool = False) -> list[Hit]:
    """Text rules for one piece of content. `review` adds the contact-detail rules."""
    text = text or ""
    hits: list[Hit] = []
    if review:
        for rule, pattern, detail in (
            ("link_in_review", LINK, "A link in a review"),
            ("phone_in_review", PHONE, "A phone number in a review"),
            ("whatsapp_in_review", WHATSAPP, "Asks people to get in touch on WhatsApp"),
        ):
            if m := _first(pattern, text):
                hits.append(Hit(rule, FlagLabel.spam, detail, _excerpt(text, m)))
    wallet, advance = _first(WALLET, text), _first(ADVANCE, text)
    if wallet and advance:
        hits.append(Hit("advance_payment", FlagLabel.scam,
                        f"Asks for payment in advance ({wallet.group(0)})",
                        _excerpt(text, wallet)))
    prize = _first(PRIZE, text)
    if prize and _first(PRIZE_ASK, text):
        hits.append(Hit("prize_scam", FlagLabel.scam, "Looks like a prize or lottery scam",
                        _excerpt(text, prize)))
    for rule, pattern, label, detail in (
        ("vulgar_language", VULGAR, FlagLabel.offensive, "Offensive language"),
        ("adult_services", ADULT, FlagLabel.adult, "Mentions adult or sexual services"),
        ("prohibited_items", PROHIBITED, FlagLabel.prohibited, "Mentions prohibited items"),
    ):
        if m := _first(pattern, text):
            hits.append(Hit(rule, label, f"{detail} (“{m.group(0)}”)", _excerpt(text, m)))
    return hits
