"""Module 8 — normalizer v2: undo the usual tricks for slipping words past the rules.

Any text becomes views that the rules in moderation_rules.py search:

- `clean(text)`: Unicode tidied up. Invisible characters, tatweel and Urdu vowel marks go,
  Arabic and Urdu spellings of a letter become one letter, and ۰-۹ become 0-9.
- `numbers(text)`: digits joined across spaces and dashes, and numbers spelled out in
  words turned into digits ("zero three double zero..."). For phone numbers. Letter tricks
  aren't undone here, or 0300 would become o3oo.
- `words(text)`: letter tricks undone (`k4njar`, `b h e n`, `f.u.c.k`, `kanjarrrr`).
- `skeletons(text)`: each whole word as its consonants. Urdu leaves short vowels out and
  Roman Urdu spells them every which way, so "kanjar", "kunjar" and "کنجر" all become
  `knjr`.

Every view keeps line breaks, since the rules treat each line as a separate field.
"""
from __future__ import annotations

import re
import unicodedata

# Zero-width and direction marks, soft hyphen, tatweel.
_INVISIBLE = re.compile("[­ـ​-‏‪-‮⁠-⁤﻿]")
_URDU_MARKS = re.compile("[ً-ٰٟۖ-ۭ]")
_LETTERS = str.maketrans({
    "ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "ه": "ہ", "ة": "ہ", "ۀ": "ہ", "ۃ": "ہ", "ھ": "ھ",
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و",
    **{c: str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")},
    **{c: str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")},
    # Cyrillic and Greek letters that look like Latin ones.
    **dict(zip("асеорхуіАВСЕНКМОРТХοαν", "aceopxyiABCEHKMOPTXoav")),
})


def clean(text: str | None) -> str:
    text = unicodedata.normalize("NFC", text or "")
    # NFKC would fold "½" and "…" too; full-width and styled letters are what we're after.
    text = "".join(unicodedata.normalize("NFKC", c) if ord(c) > 0x2100 else c for c in text)
    return _URDU_MARKS.sub("", _INVISIBLE.sub("", text)).translate(_LETTERS)


# ─────────────── numbers ───────────────
_DIGIT_WORDS = {w: str(d) for d, ws in enumerate((
    "zero oh sifar", "one aik ek", "two do", "three teen", "four char chaar",
    "five panch paanch", "six chay chhay", "seven saat sat", "eight aath ath", "nine nau")
) for w in ws.split()}
_REPEATS = {"double": 2, "triple": 3, "dabal": 2}
_NUMBER_TOKEN = r"(?:\d+|" + "|".join(sorted([*_DIGIT_WORDS, *_REPEATS], key=len, reverse=True)) + ")"
# 7+ in a row, so "5 star do" and "ek do teen" stay words.
_NUMBER_RUN = re.compile(rf"\b{_NUMBER_TOKEN}(?:[ \t,.\-]+{_NUMBER_TOKEN}){{6,}}\b", re.IGNORECASE)
_DIGIT_GAP = re.compile(r"(?<=\d)[ \t.\-()]+(?=\d)")


def _run_to_digits(m: re.Match) -> str:
    out, repeat = "", 1
    for token in re.findall(_NUMBER_TOKEN, m.group(0).lower()):
        if token in _REPEATS:
            repeat = _REPEATS[token]
            continue
        out += _DIGIT_WORDS.get(token, token) * repeat
        repeat = 1
    return out


def numbers(text: str | None) -> str:
    return _DIGIT_GAP.sub("", _NUMBER_RUN.sub(_run_to_digits, clean(text)))


# ─────────────── words ───────────────
_SPACED = re.compile(r"(?<!\w)(?:[^\W\d_][ .\-_*]){2,}[^\W\d_](?!\w)")  # b h e n, f.u.c.k
_LEET = str.maketrans("01345@$", "oieasas")
_REPEAT_LETTER = re.compile(r"([^\W\d_])\1{2,}")


def _unleet(m: re.Match) -> str:
    token = m.group(0)
    if not re.search(r"[A-Za-z]", token):
        return token  # a plain number or price
    token = re.sub(r"(?<=[A-Za-z])!(?=[A-Za-z])", "i", token)
    return re.sub(r"(?<=\w)\*+(?=\w)", "", token).translate(_LEET)


def words(text: str | None) -> str:
    text = re.sub(r"\S+", _unleet, clean(text))
    text = _SPACED.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group(0)), text)
    return _REPEAT_LETTER.sub(r"\1", text)


# ─────────────── skeletons ───────────────
# kh/gh keep their own letter, or "khanjar" (a dagger) would read as an insult.
_URDU_SOUNDS = {
    "ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ط": "t", "ث": "s", "س": "s", "ص": "s",
    "ج": "j", "چ": "C", "خ": "K", "غ": "G", "د": "d", "ڈ": "d", "ذ": "z", "ز": "z",
    "ض": "z", "ظ": "z", "ژ": "z", "ر": "r", "ڑ": "r", "ش": "S", "ف": "f", "ق": "k",
    "ک": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ں": "n",
}
_WORD = re.compile(r"[^\W\d_]+")


def skeleton(word: str) -> str:
    """The consonants of one word, the same for Urdu script and Roman Urdu."""
    word = clean(word).lower()
    word = word.replace("کھ", "خ").replace("گھ", "غ")
    for latin, sound in (("ch", "C"), ("sh", "S"), ("kh", "K"), ("gh", "G"), ("ph", "f"),
                         ("ck", "k"), ("x", "ks")):
        word = word.replace(latin, sound)
    out = []
    for c in word:
        if c in _URDU_SOUNDS:
            s = _URDU_SOUNDS[c]
        elif c in "CSKG":
            s = c
        elif c in "bdfgjklmnprstz":
            s = c
        elif c in "cq":
            s = "k"
        else:  # vowels, h, w, v, y and anything else: spelled too loosely to count
            continue
        if not out or out[-1] != s:
            out.append(s)
    return "".join(out)


def skeletons(text: str | None) -> list[tuple[str, re.Match]]:
    """(skeleton, where) for each word of the word view with 3 or more consonants."""
    found = []
    for m in _WORD.finditer(words(text)):
        s = skeleton(m.group(0))
        if len(s) >= 3:
            found.append((s, m))
    return found
