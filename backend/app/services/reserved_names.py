"""Module 8 R2: names nobody may take, because they'd pass for Khojlo itself or for its
Verified badge (BR-26). Read through `text_normalize`, so "Kh0jlo" and "v e r i f i e d"
count too, and so do accents, look-alike letters and tick emoji. Admin accounts are exempt.

A name that already exists isn't checked again until someone changes it.
"""
from __future__ import annotations

import re
import unicodedata

from app.services.text_normalize import clean, words

_KHOJLO = re.compile(clean(r"kh+o+j+[li]+o+|کھوجلو"))
# As they read once the letter tricks are undone. Found inside a word too ("KhaadiOfficial").
_OFFICIAL = re.compile(clean(r"off?ici?al|آفیشل"))
_VERIFIED = re.compile(clean(r"ver[iy]f[iy]*ed|verfied|تصدیق\s*شدہ"))
# Whole words only: "Saad Minhas" has "admin" in it.
_STAFF = re.compile(r"(?:the|real|team)?(admin|administrator|support|moderator|helpdesk)s?"
                    r"(?:team|staff|desk|help|care|official)?[\di]*")  # "Admin1" reads as "admini"
_STAFF_PHRASE = re.compile(r"\b(customer (?:care|service))\b")
# The Verified badge, as an emoji.
_TICKS = frozenset("✓✔☑✅🗸🗹🛡⛨")
# Badges and labels the app itself shows. Not a kind of business.
_BADGES = frozenset("""new newbranch newonkhojlo approved trusted certified toprated trending
    visited opennow closed""".split())
# Letters that only look like Latin ones, beyond those `clean` knows.
_LOOKALIKES = str.maketrans({
    **dict(zip("ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘʀꜱᴛᴜᴠᴡʏᴢ", "abcdefghijklmnoprstuvwyz")),
    **dict(zip("кјһӏԁѕκιıłɑøđƒ", "kjhldskiilaodf")),
    **{chr(start + i): chr(ord("a") + i)  # 🅚, 🅺 and 🇰
       for start in (0x1F150, 0x1F170, 0x1F1E6) for i in range(26)},
})

FALLBACK_NAME = "Khojlo user"


def _plain(name: str) -> str:
    """`words`, with accents off as well: "Khójlo" and "ᴋʜᴏᴊʟᴏ" are both "khojlo"."""
    bare = "".join(c for c in unicodedata.normalize("NFKD", name.translate(_LOOKALIKES))
                   if not unicodedata.combining(c))
    return words(bare.lower()).lower()


def _reserved(name: str) -> str | None:
    text = _plain(name)
    if _KHOJLO.search(re.sub(r"[\W_]+", "", text)):
        return "Khojlo"
    if tick := next((c for c in name if c in _TICKS), None):
        return tick
    return ("official" if _OFFICIAL.search(text) else
            "verified" if _VERIFIED.search(text) else None)


def business_name_problem(name: str) -> str | None:
    """Why a business can't have this name, or None if it can."""
    word = _reserved(name)
    if word is None:
        return None
    if word == "Khojlo":
        return "“Khojlo” can’t be part of a business’s name."
    return f"Leave “{word}” out of the name. The Verified badge shows that instead."


def category_problem(text: str) -> str | None:
    """Why an owner can't call their kind of business this, or None. Its page shows it in a
    label like the Verified badge."""
    if word := _reserved(text):
        return f"Leave “{word}” out of the category. Say what kind of business it is."
    if re.sub(r"[\W_]+", "", _plain(text)) in _BADGES:
        return "Say what kind of business it is, e.g. “Calligraphy studio”."
    return None


def person_name_problem(name: str) -> str | None:
    """Why a person can't have this name, or None if they can."""
    text = _plain(name)
    staff = next((m for w in re.split(r"[\W_]+", text) if (m := _STAFF.fullmatch(w))),
                 _STAFF_PHRASE.search(text))
    word = _reserved(name) or (staff[1] if staff else None)
    return None if word is None else f"“{word}” can’t be part of your name. Please use your own."


def safe_person_name(name: str) -> str:
    """For Google sign-ups, where there's no form to show an error on."""
    return FALLBACK_NAME if person_name_problem(name) else name
