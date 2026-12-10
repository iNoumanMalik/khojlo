"""Module 8 — the brand registry: well-known Pakistani chains a fake listing would copy.

A new listing whose name looks like one of these is held for an admin before anyone sees
it (moderation_rules.check_business). Hand-built and public; extend `BRANDS` freely.

`phones` lists a chain's official public numbers, when someone on the team has checked
them on the chain's own website; a listing with one of them isn't held. Most are empty, so
a real branch is held too and an admin lets it through: slower for a few, safe for all.

`strict` is for names that are everyday words ("Outfitters", "Sapphire"): they only match
when nothing else is left in the name, so "Layers Hair Salon" is fine.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.services.text_normalize import words

MIN_SIMILARITY = 0.86


@dataclass(frozen=True)
class Brand:
    name: str
    aliases: tuple[str, ...] = ()
    phones: tuple[str, ...] = ()
    strict: bool = False


def _brands(text: str, *, strict: bool = False) -> list[Brand]:
    out = []
    for item in text.replace("\n", ",").split(","):
        if item := item.strip():
            name, *aliases = (part.strip() for part in item.split("|"))
            out.append(Brand(name, tuple(aliases), strict=strict))
    return out


BRANDS: list[Brand] = [
    # Food
    *_brands("""
        Kababjees|کباب جیز, Savour Foods|سیور فوڈز, Cheezious|چیزیئس, Howdy Burgers,
        Johnny & Jugnu|Johnny Jugnu, OPTP, Broadway Pizza, Dominos Pizza|Domino's,
        Pizza Hut, KFC|کے ایف سی, McDonalds|McDonald's|میکڈونلڈز, Hardees|Hardee's,
        Burger Lab, Bundu Khan|بندو خان, Student Biryani|سٹوڈنٹ بریانی, Fri Chicks|Frichicks,
        Daily Deli, Salt n Pepper|Salt'n Pepper, Bar B Q Tonight|BBQ Tonight, Lal Qila Restaurant,
        Kolachi Restaurant, The Monal|Monal Islamabad, Des Pardes, Chaaye Khana, Gloria Jeans|Gloria Jean's,
        Dunkin Donuts, Cinnabon, Tim Hortons, Second Cup, Butlers Chocolate Cafe, Layers Bakeshop,
        Tehzeeb Bakers|تہذیب بیکرز, Rahat Bakers|راحت بیکرز, Gourmet Bakers|گورمے بیکرز, Cakes and Bakes|Cakes & Bakes,
        Hobnob Bakery, Delizia, Loafology, Ranchers Cafe, Arcadian Cafe, Xanders, Kaybees, Nandos|Nando's,
        Texas Chicken, Burger King, Papa Johns, California Pizza, Pizza Max, 14th Street Pizza, Hot n Spicy,
        Yasir Broast, Butt Karahi, Waris Nihari, Haleem Ghar
    """),
    # Clothes and shoes
    *_brands("""
        Khaadi|کھاڈی, Gul Ahmed|گل احمد, Ideas by Gul Ahmed, Bonanza Satrangi, Nishat Linen|نشاط لینن,
        Alkaram Studio, Junaid Jamshed|جنید جمشید, Maria B|ماریہ بی, Sana Safinaz, Edenrobe,
        Beechtree, Bareeze, ChenOne|Chen One, Zellbury, Kayseria, Asim Jofa, So Kamal, Levis|Levi's,
        Borjan, Hush Puppies, Ndure, Unze London, Metro Shoes, Stylo Shoes, Servis Shoes, Bata Shoes
    """),
    # Shops, pharmacies and labs
    *_brands("""
        Imtiaz Super Market|امتیاز سپر مارکیٹ, Al Fatah Store|Al-Fatah, Metro Cash and Carry, Carrefour, Chase Up,
        Naheed Super Market, Utility Stores, Servaid, Fazal Din Pharma Plus|Fazal Din, D Watson, Dvago,
        Shaheen Chemist, Chughtai Lab, Shaukat Khanum|شوکت خانم, Aga Khan Hospital|Aga Khan Lab, Essa Laboratory,
        Islamabad Diagnostic Centre, Liberty Books, Saeed Book Bank, Daraz|دراز, PriceOye, Telemart, Dawlance, Haier
    """),
    # Services
    *_brands("""
        Careem, Foodpanda, Bykea, InDrive, Leopards Courier, TCS Courier, Depilex, Toni and Guy|Toni & Guy,
        Beaconhouse, The City School, Roots Millennium, KIPS Academy, Lahore Grammar School, Punjab College,
        Serena Hotel, Pearl Continental, Marriott, Movenpick, Avari, Easypaisa, JazzCash, Nadra, Khojlo|کھوج لو
    """),
    # Everyday words: the whole name has to be the brand
    *_brands("""
        Sapphire, Limelight, Outfitters, Breakout, Cambridge, Charcoal, Generation, Engine, Insignia,
        Subway, Imtiaz, Howdy, Bata, Stylo, Servis, Ego, Ethnic, Cougar, Readings, Ideas, Layers, Jazz,
        Zong, Ufone, Telenor, TCS
    """, strict=True),
]

# Words that say where or what kind of branch, not which business.
_FILLER = set("""
    the official branch outlet express store shop center centre sale original online pk pakistan
    islamabad rawalpindi pindi lahore karachi faisalabad multan peshawar isb dha bahria blue area
    saddar gulberg markaz mall town road
""".split())


def _tokens(name: str) -> list[str]:
    name = re.sub(r"[’'.]", "", words(name).lower())
    return [t for t in re.split(r"[\W_]+", name.replace("&", " ")) if t and t not in ("and", "n")]


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    if min(len(a), len(b)) < 6:
        return False
    return a[0] == b[0] and SequenceMatcher(None, a, b).ratio() >= MIN_SIMILARITY


def _looks_like(name: list[str], brand: list[str], strict: bool) -> bool:
    target = "".join(brand)
    if not target:
        return False
    if strict:
        return _same("".join(t for t in name if t not in _FILLER), target)
    # Any run of words in the name that reads as the brand, however it's spaced.
    for size in {len(brand) - 1, len(brand), len(brand) + 1} - {0}:
        for i in range(len(name) - size + 1):
            if _same("".join(name[i:i + size]), target):
                return True
    return False


def match(name: str) -> Brand | None:
    """The brand this business name looks like, if any."""
    tokens = _tokens(name)
    for brand in BRANDS:
        if any(_looks_like(tokens, _tokens(n), brand.strict) for n in (brand.name, *brand.aliases)):
            return brand
    return None


def _digits(phone: str | None) -> str:
    return re.sub(r"\D", "", phone or "")[-10:]


def is_official(brand: Brand, phone: str | None) -> bool:
    digits = _digits(phone)
    return bool(digits) and digits in {_digits(p) for p in brand.phones}
