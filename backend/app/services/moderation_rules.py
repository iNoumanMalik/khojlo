"""Module 8 — rule-based flags (the design's "Spam" section; SRS FR-15).

Rules look at what people publish (reviews, owner replies, business listings, offers and
campaigns) and at a few behaviour patterns (bursts of 5★ reviews from new accounts,
duplicate listings, the same message sent to many businesses). A match raises a
`ModerationFlag` for an admin, and editing the content so it no longer matches clears it.

A flag by itself hides nothing (BR-18). The exceptions (BR-26) are `HIDE_RULES` (hate and
leaked personal details) and `HOLD_RULES` (also a brand look-alike, or a listing like one
that was suspended): `hold_service.py` takes
that content down until an admin decides.

Private chat text is never scanned (SEC-5). Chat is only checked for mass messaging, and
the flag shows the pattern, not the messages.

Rules are deliberately simple and explainable: each flag says which rule fired and shows
the matching text. The word lists cover English, Roman Urdu and Urdu script, and read the
text through `text_normalize.py`, which undoes the usual dodges (`b h e n`, `k4njar`,
invisible characters, ۰۳۰۰). How well they do is measured by `python -m evals.moderation.run`.
"""
from __future__ import annotations

import logging
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import BusinessProfile, DealType, Offer
from app.models.campaign import Campaign
from app.models.chat import Message
from app.models.moderation import FlagLabel, FlagStatus, FlagTarget, ModerationFlag
from app.models.review import Review
from app.models.tombstone import TombstoneReason
from app.models.user import User
from app.services import brands, tombstone_service
from app.services import text_normalize as tn

log = logging.getLogger("uvicorn.error")

# ─────────────── thresholds ───────────────
BURST_WINDOW = timedelta(hours=24)
BURST_NEW_ACCOUNT_AGE = timedelta(days=7)
BURST_MIN_REVIEWS = 3
MASS_MESSAGE_WINDOW = timedelta(hours=1)
MASS_MESSAGE_MIN_CONVERSATIONS = 5
MASS_MESSAGE_MIN_LENGTH = 12
DUPLICATE_RADIUS_KM = 0.2
EXTREME_DISCOUNT_PERCENT = 90


@dataclass(frozen=True)
class Hit:
    rule: str
    label: FlagLabel
    detail: str
    excerpt: str = ""


def _words(*items: str) -> re.Pattern:
    # `clean` unifies Urdu letters the same way it does in the text being searched.
    return re.compile(r"\b(?:" + "|".join(map(tn.clean, items)) + r")\b", re.IGNORECASE)


# ─────────────── text patterns ───────────────
LINK = re.compile(
    r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|pk|net|org|io|co|shop|store)(?:/\S*)?\b",
    re.IGNORECASE,
)
# Pakistani mobile numbers: 0300 1234567, +92 300-1234567, 0092 3001234567.
PHONE = re.compile(r"(?:\+92|0092|\b0)\s?3\d{2}[\s-]?\d{7}\b")
JOINED_PHONE = re.compile(r"(?<!\d)(?:\+?92|0092|0)3\d{9}(?!\d)")  # in the numbers view
WHATSAPP = _words(r"wh?ats?\s?app", r"wa\.me", r"watsap")
WALLET = _words(
    r"jazz\s?cash", r"easy\s?paisa", r"sada\s?pay", r"naya\s?pay", r"raast",
    r"bank\s+transfer", r"send\s+(?:the\s+)?(?:money|payment|amount)", r"pay(?:ment)?\s+first",
    r"jazz?\s?ca?sh", r"eas[yi]\s?p[ae]i?sa", r"ایزی\s?پیسہ", r"جاز\s?کیش", r"(?:رقم|پیسے)\s+بھیج\w*",
)
ADVANCE = _words(
    r"advance", r"upfront", r"deposit\s+(?:via|through|on|by|needed|required|before)", r"aa?dh[ai]\s+(?:payment|raqam|pais\w+)",
    # "pehle" (first) only with paying: "pehle try kiya" is just a customer talking
    r"p[ae]hle\s+(?:\w+\s+){0,3}(?:bhej\w*|kar(?:o|ein|en|dein)|jama|jazz\s?cash|easy\s?paisa)", r"booking\s+(?:fee|amount)",
    r"token\s+(?:money|amount)", r"registration\s+fee", r"security\s+deposit",
    r"پہلے", r"ایڈوانس", r"پیشگی",
)
PRIZE = _words(r"you(?:'ve|\s+have)?\s+won", r"lucky\s+draw", r"inaam", r"jackpot",
               r"prize\s+money")
PRIZE_ASK = _words(r"claim", r"fee", r"send", r"call", r"contact")
VULGAR = _words(
    # English
    r"f[uv]c?k\w*", r"motherfuck\w*", r"shit", r"bitch\w*", r"bastards?", r"assholes?",
    r"sluts?", r"whores?", r"dicks?", r"pussy", r"cunts?",
    # Roman Urdu
    r"chutiy[ae]", r"chutia", r"harami", r"haramzad[ai]", r"kanjar[i]?", r"gandu",
    r"b[eh]h?[ae]nchod", r"bhanchod", r"mad[ae]rchod", r"randi", r"bhosd\w*", r"gashti",
    r"kutt[iy]", r"chu?t[iy]+[ae]y?",
    # Urdu script: short words, spelled out (longer ones are in VULGAR_SKELETONS)
    r"چوتی\w{1,2}", r"حرامی", r"حرام\s?زاد\w{1,2}", r"رنڈی", r"گانڈو", r"گشتی", r"کتیا", r"کتی",
)
# B12: calling someone names, in Roman Urdu and English. Milder than VULGAR, so its own
# rule: it goes to the admin queue and hides nothing. A complaint about the food or the
# service ("bakwas khana", "rude staff") is an honest review, so those words aren't here.
NAME_CALLING = _words(
    r"be?wa?[kq]oo?f\w*", r"bevkoo?f\w*", r"ull?u\s+k[ae]\s+patt?h?[ae]", r"kam[ei]{1,2}n[ae]y?",
    r"jaa?hil\s+(?:log|insaan|aadmi|banda|owner|staff)", r"gh?atiya\s+(?:insaan|log|aadmi|banda)",
    r"idiots?", r"morons?", r"imbeciles?",
    r"بےوقوف", r"الو\s+کا\s+پٹھا", r"کمینہ", r"کمینے",
)
# The same insults however they're spelled, as consonants (text_normalize.skeleton). Only
# words of 3+ consonants that no honest word shares: "harami" isn't here, because "haram"
# has the same consonants. tests/test_trust_rules.py checks the list for collisions.
VULGAR_SKELETONS = {"knjr", "bnCd", "mdrCd", "hrmzd", "bsdk"}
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


# ─────────────── trust and safety packs (Module 8 at 100%) ───────────────
# Black magic, quack cures, and fees for visas or jobs.
BLACK_MAGIC = _words(
    r"a+mil\s+bab\w+", r"k[ao]l[ae]+\s?jad[ou]+", r"jad[ou]+\s+(?:ka\s+)?t[ou]+r",
    r"love\s+marriage\s+(?:specialist|expert|problem|solution)\w*",
    r"black\s+magic\s+(?:specialist|expert|removal|spells?|solution)\w*",
    r"(?:get|bring)\s+(?:your\s+)?(?:ex|lost\s+love|lover)\s+back",
    r"bandish\s+(?:khatam|ka\s+tor|ka\s+ilaj)",
    r"mehboob\W+(?:\w+\W+){0,4}qadm\w+", r"sifli\s+\w+", r"r[ou]+hani\s+(?:ilaa?j|amil|baba)",
    r"عامل\s+بابا", r"محبوب\s+(?:\w+\s+){0,3}قدموں", r"کال[اے]\s+جادو", r"جادو\s+کا\s+توڑ", r"پسند\s+کی\s+شادی",
)
DISEASE = r"(?:sugar|diabet\w+|cancer|hepatitis|aids|hiv|شوگر|کینسر|ہیپاٹائٹس)"
CURE = r"(?:cures?|ilaa?j|shifa|treatment|علاج|شفا)"
SURE = r"(?:guarante\w+|100\s?%|permanent\w*|gar[ae]nti\w*|shart[iy]+[ae]|گارنٹی|شرطیہ|سو\s+فیصد)"
QUACK = re.compile(tn.clean(
    rf"{SURE}\W+(?:\w+\W+){{0,2}}{CURE}|{CURE}\W+(?:\w+\W+){{0,2}}{SURE}"
    rf"|(?=[^\n]*{DISEASE})(?=[^\n]*{CURE})(?=[^\n]*{SURE}){DISEASE}"), re.IGNORECASE)
VISA_JOB = re.compile(
    # "guaranteed visa", "visa ... 100% sure"; never "Visa and Mastercard"
    r"\b(?:guaranteed|100\s?%\s*sure)\s+(?:\w+\s+)?visa\b"
    r"|\bwork\s+permits?\b[^.\n]{0,40}(?:guarante\w+|pakk[ai]|100\s?%)"
    r"|\bvisas?\b(?!\s*(?:cards?\b|and\s+master|,|/|&))[^.\n]{0,30}"
    r"(?:guarante\w+|pakk[ai]|100\s?%\s*(?:sure|approv\w+|guarante\w+))"
    # a fee to get a job or to earn from home
    r"|\b(?:jobs?|naukri|work\s+from\s+home|earn)\b[^\n]{0,60}"
    r"\b(?:registration|joining|processing|security)\s+(?:fees?|charges|deposit)"
    # money doublers
    r"|\bdouble\s+shah\b|\bpais[ae]\s+d(?:ouble|ugn[ae])\b|\bdouble\s+your\s+money\b",
    re.IGNORECASE)
COUNTERFEIT = _words(
    r"(?:master|aaa|aa|perfect)\s+(?:copy|replicas?)",
    r"original\W[^\n]{0,40}(?:first|1st|master)\s+copy",
    r"(?:first|1st)\s+copy\W[^\n]{0,30}(?:shoes|watch\w*|bags?|perfumes?|brand\w*|replica)",
)

# Reviews for sale, or a reward for one. Praise such as "five star service, and 10% off
# too" must pass, so every pattern needs the ask ("leave us", "do", "ke badle").
BRIBE = re.compile(tn.clean(
    r"\b(?:leave|give|write|post|drop|rate)\s+(?:us\s+)?(?:an?\s+)?(?:\w+\s+){0,3}"
    r"(?:reviews?|stars?|rating)\b[^.\n]{0,40}\b(?:get|win|free|discount|\d+\s?%\s*off|gift|cash)"
    r"|\b(?:discount|free\s+\w+|\d+\s?%\s+off|gift)\s+(?:\w+\s+){0,2}(?:for|on|against)\s+"
    r"(?:an?\s+|every\s+|your\s+)?(?:\w+\s+){0,2}reviews?\b"
    r"|\b(?:5|five|paanch|panch)\W{0,2}stars?\s+(?:review\s+|rating\s+)?"
    r"(?:do|dein|den|dijiye|kar(?:o|ein|en))\b[^\n]{0,50}\b(?:discount|free|muft|lo|lein|hasil)\b"
    r"|\breview\s+ke\s+(?:badl[ae]y?|pais[ae]|evaz)\b"
    r"|\b(?:change|update|edit|remove|delete|hata\w*)\s+(?:your\s+|apna\s+)?reviews?\b[^\n]{0,70}"
    r"\b(?:refund|free|discount|compensat\w+|paise)"
    r"|\b(?:buy|sell|selling)\s+(?:\w+\s+){0,4}reviews\b"
    r"|\b\d+\s+reviews\s+(?:for|in|at)\s+(?:rs|pkr|only)\b"
    r"|ستارے?\s+(?:دیں|دو|دیجی\w+)[^\n]{0,50}(?:مفت|ڈسکاونٹ|رعایت)|ریویو\s+کے\s+(?:بدلے|پیسے)"),
    re.IGNORECASE)

# In the owner's own words, a review and a reward in one sentence is enough.
_REVIEW = r"(?:reviews?|ratings?|rate\s+us|stars?|ریویو|ستارے?)"
_REWARD = (r"(?:discount|free|gift|cash\s?back|on\s+the\s+house|muft|\d+\s?%\s*off|voucher"
           r"|مفت|ڈسکاونٹ|رعایت)")
OWNER_BRIBE = re.compile(tn.clean(
    rf"\b(?:if\s+you|{_REVIEW}\s+(?:us|do|dein|den|barha\w*)|rate\s+us|give\s+us|leave\s+us)\b"
    rf"(?=[^.!\n]*{_REWARD})[^.!\n]*{_REVIEW}|\b{_REVIEW}\s+(?:us|do|dein|den|barha\w*)\b[^.!\n]*{_REWARD}"
    rf"|{_REWARD}[^.!\n]{{0,20}}\bif\s+you[^.!\n]{{0,20}}{_REVIEW}"
    rf"|\brate\s+us[^.!\n]*{_REWARD}"), re.IGNORECASE)

# Posing as Khojlo, or asking for a sign-in code. Khojlo never does either.
KHOJLO = r"(?:khoj\s?l+o+|کھوج\s?لو)"
POSING = re.compile(tn.clean(
    rf"\b{KHOJLO}\W+(?:\w+\W+)?(?:support|official|helpline|help\s?(?:desk|cent(?:er|re))|"
    r"customer\s+care|admin|agent|representative|security|department)\b"
    rf"|{KHOJLO}\s+(?:se\s+)?verif\w+[^.\n]{{0,30}}(?:\brs\b|rupees|rupay|rupaye)"
    r"|\b(?:reply|send|share|bhej\w*)\b[^.\n]{0,20}\b(?:\d|four|six)\W?digit\s+(?:code|pin)"
    rf"|\bofficial\s+(?:\w+\s+){{0,2}}(?:of|by|for)\s+{KHOJLO}"
    rf"|\b(?:this\s+is|we\s+are|i\s+am)\s+(?:from\s+)?(?:the\s+)?{KHOJLO}"
    rf"|{KHOJLO}\s+(?:ki\s+taraf|team\s+se|کی\s+(?:ٹیم|طرف))"
    r"|\bverification\s+(?:fees?|charges)\b|ویریفیکیشن\s+(?:فیس|چارجز)"
    r"|\bverified\s+badge\b[^\n]{0,40}\b(?:rs\b|rupees|rupay|pkr|fees?|charges?|pay)"
    r"|\byour\s+(?:account|listing)\s+will\s+be\s+(?:blocked|removed|suspended|deleted)"
    r"|\baccount\s+band\s+(?:ho|kar)\w*"
    r"|\b(?:send|share|give|tell|bhej\w*|bata\w*)\W+(?:\w+\W+){0,4}(?:otp|verification\s+code)\b"
    r"|\b(?:otp|verification\s+code|apna\s+code)\W+(?:\w+\W+){0,2}(?:bhej|bata|share|send|de)\w*"),
    re.IGNORECASE)

# ── hidden at once (BR-26). A group's name on its own never matches: "next to the mosque"
# and "a Christian family runs it" are fine.
GROUP = (r"(?:qad[iy]ani\w*|ahmad[iy]y?a?s?|mirza[iy]s?|shias?|sunnis?|wahabis?|deobandis?|barelvis?"
         r"|christians?|[ie]sa[iy]s?|hindus?|sikhs?|jews?|yahood[iy]s?|muslims?"
         r"|قادیانی\w*|احمدی\w*|مرزایی\w*|شیعہ|سنی|وہابی|دیوبندی|بریلوی|عیسایی\w*|ہندو\w*|سکھ|یہودی\w*)")
ATTACK = (r"(?:boycott\w*|kafir\w*|kaafir\w*|murtad\w*|don'?t\s+buy|mat\s+(?:aao|khao|jao|lo|kharid\w*)"
          r"|(?:never|not|n'?t)\s+(?:eat|buy|go|shop|order)\s+(?:here|there|from)"
          r"|jala\s+do|burn\s+(?:it|them|this|down)|nikal\s+do|throw\s+(?:them\s+)?out"
          r"|باییکاٹ|بایکاٹ|کافر\w*|مرتد\w*|جلا\s+دو|نکال\s+دو|مار\s+دو)")
HATE = re.compile(tn.clean(
    rf"\b{GROUP}\b[^\n]{{0,60}}\b{ATTACK}\b|\b{ATTACK}\b[^\n]{{0,60}}\b{GROUP}\b"
    # blasphemy accusations ("gustakhi maaf" is just "pardon me")
    r"|\bgusta+kh(?!i\s+m[ua]+f)\w*|\bblasphem\w+|\btauheen\W+(?:e\W+)?(?:risalat|mazhab|islam|quran)"
    r"|\bwaa?jib\s?ul\s?qat+a?l\b|\bsar\s+tan\s+se\s+juda\b"
    r"|گستاخ(?!ی\s+معاف)\w*|توہین\s+(?:رسالت|مذہب)|واجب\s?ال\s?قتل|سر\s+تن\s+سے\s+جدا"
    # slurs
    r"|\bchuhr[ae]y?\b|\bchoor(?:ay|e)\s+(?:log|kaam)\b|\brafz[iy]s?\b|\bkafir\s+log\b|چوہڑ[اے]"),
    re.IGNORECASE)
CNIC = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
CNIC_WORD = re.compile(tn.clean(r"\bcnic\b|\bnic\b|شناختی"), re.IGNORECASE)
JOINED_CNIC = re.compile(r"(?<!\d)\d{13}(?!\d)")
# Somebody's number, not the shop's: "waiter ka number", "call her on". The owner's and
# the manager's are left out: in a review those usually mean the shop.
PERSON = re.compile(tn.clean(
    r"\b(?:waiter|waitress|chef|cashier|driver|rider|guard|girl|lad[k]?[iy]|lark[iya]+|aurat|boy"
    r"|her|his|liar)(?:'s)?\s+(?:ka\s+|ki\s+)?(?:(?:phone|mobile|cell)\s+)?(?:number|no\b|contact)"
    r"|\bcall\s+(?:her|him)\b|\btang\s+karo\b"
    r"|(?:لڑکی|لڑکے|عورت|ویٹر|اس)\s+کا\s+نمبر"), re.IGNORECASE)

# Threats and extortion over a review.
THREAT = re.compile(tn.clean(
    r"\bor\s+(?:else\s+)?(?:you(?:'ll|\s+will)|u\s+will)\s+regret\b(?!\s+miss)|\bwe\s+know\s+where\s+you\s+live\b"
    r"|\b(?:delete|remove)\s+(?:this|your|that|the)\s+review\s+or\b"
    r"|\bor\s+(?:else\s+)?(?:i|we)(?:'ll|\s+will)\s+(?:post|give|leave|write)\s+(?:\w+\s+){0,4}"
    r"(?:one|1|bad)\W{0,2}(?:stars?|reviews?)\b"
    r"|\breview\s+(?:hata|mita|delete)\w*[^.\n]{0,15}\b(?:warna|nahi\s+to)\b|\btumhare\s+ghar\s+a+\w*|\bter[iy]\s+a+u?ka+t\b"
    r"|ریویو\s+ہٹا\w*\s+ورنہ|ورنہ\s+پچھتا\w*|اوقات\s+نہیں"), re.IGNORECASE)
# A customer who has known a "New" place for years. "For years" about anything else is fine:
# it only asks an admin to look.
LONG_AGO = re.compile(tn.clean(
    r"\b(?:for|since|over)\s+(?:so\s+|the\s+)?(?:many\s+|several\s+|last\s+|past\s+|\d+\+?\s+"
    r"|two\s+|three\s+|four\s+|five\s+|ten\s+)*(?:years|decades|ages)\b"
    r"|\byears\s+ago\b|\bsince\s+(?:my\s+|our\s+)?(?:childhood|school|college|university)\b"
    r"|\bsince\s+(?:19\d\d|20[01]\d)\b|\b(?:saa?lo?n?|saalon|barson|arsay?|muddat)\s+se\b"
    r"|\b(?:kai|kayi|\d+)\s+saa?l\b|\bbach?pan\s+se\b|\bpurana\s+customer\b"
    r"|سالوں\s+سے|برسوں\s+سے|بچپن\s+سے|عرصے\s+سے|کئی\s+سال"), re.IGNORECASE)
# Account numbers in public text: an IBAN, a Raast ID or a bank account.
ACCOUNT = re.compile(
    r"\bPK\s?\d{2}\s?[A-Z]{4}(?:\s?\d){16}\b|\braast\s+id\b|"
    r"\b(?:bank\s+)?(?:account|a/c)\s*(?:no|number|#)\W{0,3}\d{8,}", re.IGNORECASE)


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


class _Views:
    """One text, in the spellings the rules search (text_normalize.py)."""

    def __init__(self, text: str | None):
        self.clean = tn.clean(text)
        self.words = tn.words(text)
        self.numbers = tn.numbers(text)

    def find(self, pattern: re.Pattern) -> tuple[re.Match, str] | None:
        """The first match as written, or after undoing dodges: (match, excerpt)."""
        for view in (self.clean, self.words):
            if m := pattern.search(view):
                return m, _excerpt(view, m)
        return None

    def skeleton(self, wanted: set[str]) -> tuple[re.Match, str] | None:
        for s, m in tn.skeletons(self.clean):
            if s in wanted:
                return m, _excerpt(self.words, m)
        return None

    def phones(self) -> list[tuple[str, str]]:
        """Mobile numbers, however they're written: (last 10 digits, excerpt)."""
        found: dict[str, str] = {}
        for pattern, view in ((PHONE, self.clean), (JOINED_PHONE, self.numbers)):
            for m in pattern.finditer(view):
                found.setdefault(_digits(m.group(0)), _excerpt(view, m))
        return list(found.items())


# Rules that only apply to reviews: a review has no reason to carry contact details.
REVIEW_ONLY_RULES = ("link_in_review", "phone_in_review", "whatsapp_in_review",
                     "account_in_review")
# Hidden at once, until an admin decides (BR-26).
HIDE_RULES = ("hate_speech", "doxxing")
# Keep a listing off Khojlo until an admin decides (BR-26).
HOLD_RULES = ("brand_lookalike", "removed_before", *HIDE_RULES)
# Only about "New": they don't cost a business its badge or its reach.
HINT_RULES = ("not_new", "date_changed")
TEXT_RULES = (*REVIEW_ONLY_RULES, *HIDE_RULES, "advance_payment", "prize_scam",
              "vulgar_language", "name_calling", "adult_services", "prohibited_items", "black_magic",
              "false_cure", "visa_job_fee", "counterfeit", "paid_reviews", "posing_as_khojlo",
              "threats")


def _doxxing(v: _Views, *, review: bool, reply: bool, own: frozenset[str]) -> Hit | None:
    if m := CNIC.search(v.clean):
        return Hit("doxxing", FlagLabel.doxxing, "Shares a CNIC number", _excerpt(v.clean, m))
    if (m := JOINED_CNIC.search(v.numbers)) and CNIC_WORD.search(v.clean):
        return Hit("doxxing", FlagLabel.doxxing, "Shares a CNIC number", _excerpt(v.numbers, m))
    others = [(n, e) for n, e in v.phones() if n not in own]
    if others and reply:
        return Hit("doxxing", FlagLabel.doxxing,
                   "A reply with a phone number that isn’t the business’s own", others[0][1])
    if others and review and v.find(PERSON):
        return Hit("doxxing", FlagLabel.doxxing, "Shares someone’s phone number", others[0][1])
    return None


def scan_text(text: str, *, review: bool = False, reply: bool = False,
              own_numbers: Iterable[str] = ()) -> list[Hit]:
    """Text rules for one piece of content. `review` adds the contact-detail rules and
    `reply` the ones for an owner's reply. `own_numbers` are the business's own phone
    numbers (last 10 digits), which anyone may mention."""
    v = _Views(text)
    own = frozenset(own_numbers)
    hits: list[Hit] = []

    def add(rule: str, label: FlagLabel, detail: str, found: tuple[re.Match, str] | None,
            *, quote: bool = False) -> None:
        if found:
            m, excerpt = found
            hits.append(Hit(rule, label, f"{detail} (“{m.group(0)}”)" if quote else detail,
                            excerpt))

    if review:
        add("link_in_review", FlagLabel.spam, "A link in a review", v.find(LINK))
        if others := [e for n, e in v.phones() if n not in own]:
            hits.append(Hit("phone_in_review", FlagLabel.spam, "A phone number in a review",
                            others[0]))
        add("whatsapp_in_review", FlagLabel.spam, "Asks people to get in touch on WhatsApp",
            v.find(WHATSAPP))
    if review or reply:
        add("account_in_review", FlagLabel.scam, "A payment account number", v.find(ACCOUNT))

    if dox := _doxxing(v, review=review, reply=reply, own=own):
        hits.append(dox)
    add("hate_speech", FlagLabel.hate,
        "Looks like hate or a dangerous accusation about someone’s faith", v.find(HATE))

    wallet, advance = v.find(WALLET), v.find(ADVANCE)
    if wallet and advance:
        add("advance_payment", FlagLabel.scam,
            f"Asks for payment in advance ({wallet[0].group(0)})", wallet)
    prize = v.find(PRIZE)
    if prize and v.find(PRIZE_ASK):
        add("prize_scam", FlagLabel.scam, "Looks like a prize or lottery scam", prize)
    for rule, pattern, label, detail in (
        ("posing_as_khojlo", POSING, FlagLabel.impersonation,
         "Poses as Khojlo, or asks for a fee or a code in its name"),
        ("paid_reviews", BRIBE, FlagLabel.fake_reviews, "Sells reviews or rewards them"),
        ("visa_job_fee", VISA_JOB, FlagLabel.scam,
         "A guaranteed visa, a fee for a job, or a money doubler"),
        ("black_magic", BLACK_MAGIC, FlagLabel.scam, "Black magic or a fake healer"),
        ("false_cure", QUACK, FlagLabel.false_claim, "Promises a guaranteed cure"),
        ("counterfeit", COUNTERFEIT, FlagLabel.false_claim, "Sells copies as the real thing"),
        ("threats", THREAT, FlagLabel.offensive, "Threatens or pressures someone"),
    ):
        add(rule, label, detail, v.find(pattern))
    if not review and not any(h.rule == "paid_reviews" for h in hits):
        add("paid_reviews", FlagLabel.fake_reviews, "Sells reviews or rewards them",
            v.find(OWNER_BRIBE))
    add("vulgar_language", FlagLabel.offensive, "Offensive language",
        v.find(VULGAR) or v.skeleton(VULGAR_SKELETONS), quote=True)
    add("name_calling", FlagLabel.offensive, "Calls someone names",
        v.find(NAME_CALLING), quote=True)
    add("adult_services", FlagLabel.adult, "Mentions adult or sexual services",
        v.find(ADULT), quote=True)
    add("prohibited_items", FlagLabel.prohibited, "Mentions prohibited items",
        v.find(PROHIBITED), quote=True)
    return hits


def own_numbers(b: BusinessProfile) -> set[str]:
    """Every mobile number the business gives on its own listing."""
    return ({_digits(b.phone)} | {n for n, _ in _Views(business_text(b)).phones()}) - {""}


def _join(*parts: str | None) -> str:
    return "\n".join(p for p in parts if p)


# ─────────────── flag bookkeeping ───────────────
def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:  # SQLite returns naive datetimes
        return dt.replace(tzinfo=timezone.utc)
    return dt


def sync_flags(
    db: Session,
    *,
    target_type: FlagTarget,
    target_id: int,
    hits: Iterable[Hit],
    rules_checked: Iterable[str],
    business_id: int | None = None,
    user_id: int | None = None,
    now: datetime | None = None,
) -> list[ModerationFlag]:
    """Open a flag per hit (or refresh an open one), and clear open flags for rules that
    were checked this time but no longer match. Returns the flags newly opened."""
    now = now or _now()
    hits = {h.rule: h for h in hits}
    checked = set(rules_checked) | set(hits)
    existing = {
        f.rule: f
        for f in db.scalars(select(ModerationFlag).where(
            ModerationFlag.target_type == target_type,
            ModerationFlag.target_id == target_id,
            ModerationFlag.status == FlagStatus.open,
        ))
    }
    opened = []
    for rule, hit in hits.items():
        flag = existing.get(rule)
        if flag is not None:
            flag.detail, flag.excerpt, flag.updated_at = hit.detail, hit.excerpt, now
            continue
        # An admin already looked at this exact match and kept it: don't ask again.
        if _already_dismissed(db, target_type, target_id, hit):
            continue
        flag = ModerationFlag(
            target_type=target_type, target_id=target_id, business_id=business_id,
            user_id=user_id, rule=rule, label=hit.label, detail=hit.detail[:300],
            excerpt=hit.excerpt[:300], created_at=now,
        )
        db.add(flag)
        opened.append(flag)
    for rule, flag in existing.items():
        if rule in checked and rule not in hits:
            flag.status, flag.resolved_at = FlagStatus.cleared, now
    db.flush()
    return opened


def _already_dismissed(db: Session, target_type: FlagTarget, target_id: int, hit: Hit) -> bool:
    return db.scalar(select(ModerationFlag.id).where(
        ModerationFlag.target_type == target_type,
        ModerationFlag.target_id == target_id,
        ModerationFlag.rule == hit.rule,
        ModerationFlag.status == FlagStatus.dismissed,
        ModerationFlag.excerpt == hit.excerpt[:300],
    ).limit(1)) is not None


def never_fail(fn):
    """A rule bug must never break publishing: log it and carry on without flags."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:  # noqa: BLE001 — moderation is best-effort by design
            log.exception("Moderation rules failed in %s", fn.__name__)
            return []

    return wrapper


# ─────────────── what each kind of content runs ───────────────
@never_fail
def check_review(db: Session, review: Review, *, now: datetime | None = None
                 ) -> list[ModerationFlag]:
    now = now or _now()
    opened = sync_flags(
        db, target_type=FlagTarget.review, target_id=review.id,
        hits=scan_text(review.comment, review=True, own_numbers=own_numbers(review.business)),
        rules_checked=TEXT_RULES, business_id=review.business_id, user_id=review.user_id,
        now=now,
    )
    opened += _check_not_new(db, review, now)
    if review.rating == 5:
        opened += _check_review_burst(db, review.business, now)
    return opened


def _check_not_new(db: Session, review: Review, now: datetime) -> list[ModerationFlag]:
    """A review of a "New" place that has known it for years. The flag is on the listing:
    there's nothing wrong with the review."""
    from app.services.business_service import is_new_business  # avoid an import cycle

    b = review.business
    if not is_new_business(b, now) or not (found := _Views(review.comment).find(LONG_AGO)):
        return []
    hit = Hit("not_new", FlagLabel.false_claim,
              "Marked New, but a review says it has been open for years", found[1])
    # Editing the listing doesn't clear it.
    return sync_flags(db, target_type=FlagTarget.business, target_id=b.id, hits=[hit],
                      rules_checked=[], business_id=b.id, user_id=b.owner_id, now=now)


def _check_review_burst(db: Session, business: BusinessProfile, now: datetime
                        ) -> list[ModerationFlag]:
    """Several 5★ reviews from brand-new accounts in a day: possibly bought reviews."""
    since, new_accounts = now - BURST_WINDOW, now - BURST_NEW_ACCOUNT_AGE
    count = db.scalar(
        select(func.count(Review.id)).join(User, User.id == Review.user_id).where(
            Review.business_id == business.id, Review.rating == 5,
            Review.deleted_at.is_(None), Review.created_at >= since,
            User.created_at >= new_accounts,
        )
    ) or 0
    if count < BURST_MIN_REVIEWS:
        return []
    hit = Hit("review_burst", FlagLabel.fake_reviews,
              f"{count} five-star reviews from new accounts within 24 hours")
    return sync_flags(db, target_type=FlagTarget.business, target_id=business.id, hits=[hit],
                      rules_checked=["review_burst"], business_id=business.id,
                      user_id=business.owner_id, now=now)


@never_fail
def check_reply(db: Session, review: Review, *, now: datetime | None = None
                ) -> list[ModerationFlag]:
    """The owner's public reply. Its flags point at the review it's under."""
    b = review.business
    return sync_flags(
        db, target_type=FlagTarget.reply, target_id=review.id,
        hits=scan_text(review.owner_reply or "", reply=True, own_numbers=own_numbers(b)),
        rules_checked=TEXT_RULES, business_id=b.id, user_id=b.owner_id, now=now,
    )


def business_text(b: BusinessProfile) -> str:
    return _join(b.name, b.tagline, b.description, b.kai_notes, b.custom_category,
                 *(s.name for s in b.services))


@never_fail
def check_business(db: Session, b: BusinessProfile, *, now: datetime | None = None
                   ) -> list[ModerationFlag]:
    now = now or _now()
    hits = (scan_text(business_text(b)) + _duplicates(db, b) + _brand_lookalike(b)
            + _removed_before(db, b, now) + _own_copy(db, b, now))
    # REVOKING_RULES and "twin_listing" aren't among the rules checked, so an edit can't
    # clear them.
    opened = sync_flags(
        db, target_type=FlagTarget.business, target_id=b.id, hits=hits,
        rules_checked=(*TEXT_RULES, "duplicate_phone", "duplicate_listing",
                       "brand_lookalike"),
        business_id=b.id, user_id=b.owner_id, now=now,
    )
    _take_new_away(b, opened, now)
    return opened


# Opening one of these takes "New" away at once; dismissing it gives it back.
REVOKING_RULES = ("removed_before", "reported_before", "listed_before", "own_copy",
                  "date_changed")


def _take_new_away(b: BusinessProfile, opened: list[ModerationFlag], now: datetime) -> None:
    # Once, so it stays given back if an admin gives it back.
    if any(f.rule in REVOKING_RULES for f in opened) and b.new_revoked_at is None:
        b.new_revoked_at = now


def _removed_before(db: Session, b: BusinessProfile, now: datetime) -> list[Hit]:
    """It looks like a listing that was suspended (held, BR-26) or deleted (not New)."""
    found = tombstone_service.match(db, b, now=now)
    if found is None:
        return []
    old = found.stone
    day = f"{_aware(old.created_at):%d %b %Y}"
    excerpt = f"{b.name} · {b.phone or 'no phone'}"
    if found.how == "twin":
        return [Hit("twin_listing", FlagLabel.relisted,
                    f"Looks like “{old.name}”, by the same owner, suspended on {day}", excerpt)]
    if found.how == "owner":
        # Not about the name or phone, so an admin who clears it isn't asked again.
        return [Hit("removed_before", FlagLabel.relisted,
                    f"Its owner also had “{old.name}”, suspended on {day}",
                    f"Same owner as “{old.name}”")]
    if old.reason == TombstoneReason.suspended:
        return [Hit("removed_before", FlagLabel.relisted,
                    f"Looks like “{old.name}”, which was suspended on {day}", excerpt)]
    if old.reports:
        count = f"{old.reports} report{'s' if old.reports != 1 else ''}"
        return [Hit("reported_before", FlagLabel.relisted,
                    f"Looks like “{old.name}”, deleted on {day} with {count} waiting "
                    f"({old.report_reason.replace('_', ' ')})", excerpt)]
    count = old.review_count
    rating = (f"rated {old.rating:.1f}★ from {count} review{'s' if count != 1 else ''}"
              if count else "with no reviews")
    return [Hit("listed_before", FlagLabel.relisted,
                f"Looks like “{old.name}”, deleted on {day}, {rating}", excerpt)]


def _own_copy(db: Session, b: BusinessProfile, now: datetime) -> list[Hit]:
    """A newer listing of a place its owner already has here. One somewhere else is a
    branch; one in the same place is a second copy, which would start again as New."""
    from app.services.business_service import distance_km  # avoids an import cycle

    if now - _aware(b.created_at) > timedelta(days=settings.NEW_BUSINESS_DAYS):
        return []
    phone = _digits(b.phone)
    for other in db.scalars(select(BusinessProfile).where(
            BusinessProfile.owner_id == b.owner_id, BusinessProfile.id != b.id)
            .order_by(BusinessProfile.id)):
        if (_aware(other.created_at), other.id) > (_aware(b.created_at), b.id):
            continue
        named = tombstone_service.similar(b.name, other.name)
        pinned = None not in (b.latitude, b.longitude, other.latitude, other.longitude)
        near = pinned and distance_km(b.latitude, b.longitude, other.latitude,
                                      other.longitude) <= tombstone_service.NEAR_KM
        same_phone = len(phone) == 10 and _digits(other.phone) == phone
        if (named and (near or not pinned)) or (same_phone and near):
            return [Hit("own_copy", FlagLabel.duplicate,
                        f"Looks like a second copy of “{other.name}”, by the same owner",
                        f"Copy of “{other.name}”")]
        if named:
            b.is_branch = True
    return []


def check_dates(db: Session, b: BusinessProfile, was: str, *, now: datetime | None = None
                ) -> list[ModerationFlag]:
    """The owner took back what made it not New ("opened on 5 Mar 2019"): an admin decides
    which is true."""
    now = now or _now()
    opened = sync_flags(
        db, target_type=FlagTarget.business, target_id=b.id, rules_checked=[],
        hits=[Hit("date_changed", FlagLabel.false_claim,
                  f"Its owner first said it {was}, then changed that", was)],
        business_id=b.id, user_id=b.owner_id, now=now)
    _take_new_away(b, opened, now)
    return opened


def _brand_lookalike(b: BusinessProfile) -> list[Hit]:
    """A name like a well-known brand's, without one of the brand's own phone numbers."""
    brand = brands.match(b.name)
    if brand is None or brands.is_official(brand, b.phone):
        return []
    # The excerpt is what an admin cleared, so a new name or phone is looked at again.
    return [Hit("brand_lookalike", FlagLabel.impersonation,
                f"The name looks like “{brand.name}”, a well-known brand",
                f"{b.name} · {b.phone or 'no phone'}")]


def _digits(phone: str | None) -> str:
    return re.sub(r"\D", "", phone or "")[-10:]


def _name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _duplicates(db: Session, b: BusinessProfile) -> list[Hit]:
    """The same phone number, or the same name next door, under a different owner."""
    from app.services.business_service import distance_km  # avoid an import cycle

    others = db.scalars(select(BusinessProfile).where(
        BusinessProfile.id != b.id, BusinessProfile.owner_id != b.owner_id))
    hits: list[Hit] = []
    phone, name = _digits(b.phone), _name_key(b.name)
    for other in others:
        if len(phone) == 10 and _digits(other.phone) == phone and not any(
                h.rule == "duplicate_phone" for h in hits):
            hits.append(Hit("duplicate_phone", FlagLabel.duplicate,
                            f"Same phone number as “{other.name}” (another owner)"))
        near = (b.latitude is not None and other.latitude is not None
                and distance_km(b.latitude, b.longitude, other.latitude, other.longitude)
                <= DUPLICATE_RADIUS_KM)
        if name and near and _name_key(other.name) == name and not any(
                h.rule == "duplicate_listing" for h in hits):
            hits.append(Hit("duplicate_listing", FlagLabel.duplicate,
                            f"Same name as “{other.name}” nearby (another owner)"))
    return hits


@never_fail
def check_offer(db: Session, o: Offer, *, now: datetime | None = None) -> list[ModerationFlag]:
    hits = scan_text(_join(o.title, o.description, o.deal_text, o.terms))
    if o.deal_type == DealType.percent_off and (o.deal_value or 0) >= EXTREME_DISCOUNT_PERCENT:
        hits.append(Hit("extreme_discount", FlagLabel.scam,
                        f"{o.deal_value:g}% off: an unusually large discount", o.title))
    return sync_flags(
        db, target_type=FlagTarget.offer, target_id=o.id, hits=hits,
        rules_checked=(*TEXT_RULES, "extreme_discount"), business_id=o.business_id,
        user_id=o.business.owner_id if o.business else None, now=now,
    )


@never_fail
def check_campaign(db: Session, c: Campaign, *, now: datetime | None = None
                   ) -> list[ModerationFlag]:
    return sync_flags(
        db, target_type=FlagTarget.campaign, target_id=c.id,
        hits=scan_text(_join(c.name, c.description, c.message, c.terms)),
        rules_checked=TEXT_RULES, business_id=c.business_id,
        user_id=c.business.owner_id if c.business else None, now=now,
    )


def _normalize(body: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", "", body.lower()).split())


@never_fail
def check_mass_messaging(db: Session, sender: User, *, now: datetime | None = None
                         ) -> list[ModerationFlag]:
    """The same customer message sent to many businesses within an hour."""
    now = now or _now()
    rows = db.execute(select(Message.conversation_id, Message.body).where(
        Message.sender_id == sender.id, Message.from_business.is_(False),
        Message.created_at >= now - MASS_MESSAGE_WINDOW,
    )).all()
    conversations: dict[str, set[int]] = defaultdict(set)
    for conversation_id, body in rows:
        text = _normalize(body or "")
        if len(text) >= MASS_MESSAGE_MIN_LENGTH:
            conversations[text].add(conversation_id)
    widest = max((len(ids) for ids in conversations.values()), default=0)
    if widest < MASS_MESSAGE_MIN_CONVERSATIONS:
        return []
    hit = Hit("mass_messaging", FlagLabel.spam,
              f"Sent the same message to {widest} businesses within an hour")
    # Not cleared by later checks: the pattern happened, whatever comes next.
    return sync_flags(db, target_type=FlagTarget.user, target_id=sender.id, hits=[hit],
                      rules_checked=[], user_id=sender.id, now=now)
