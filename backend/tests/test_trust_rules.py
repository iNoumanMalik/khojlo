"""Module 8 at 100% — the word rules: Urdu script, dodged spellings, the new rule packs, and
brand look-alikes. `python -m evals.moderation.run` measures them on a bigger set."""
import pytest

from app.services import brands
from app.services import text_normalize as tn
from app.services.moderation_rules import scan_text
from evals.moderation import run as red_team


def rules_of(text: str, **kwargs) -> set[str]:
    return {h.rule for h in scan_text(text, **kwargs)}


@pytest.mark.parametrize("text, rule", [
    # dodged spellings
    ("Bilkul k4njar log hain", "vulgar_language"),
    ("Yeh log c h u t i y a hain", "vulgar_language"),
    ("Total ch​u​tiya", "vulgar_language"),  # invisible characters
    # both scripts
    ("ایڈوانس ایزی پیسہ پر بھیج دیں", "advance_payment"),
    ("Dam darood wale peer sahab, kala jadu ka tor", "black_magic"),
    ("کالا جادو کا توڑ", "black_magic"),
    ("Sugar ka 100% guaranteed ilaj", "false_cure"),
    ("Official Khojlo team: share your OTP to stay listed", "posing_as_khojlo"),
])
def test_new_listing_rules(text, rule):
    assert rule in rules_of(text)


@pytest.mark.parametrize("text", [
    "Yeh qadiani hai, boycott karo", "Shia log kafir hain, mat jao",
])
def test_hate_in_reviews(text):
    assert "hate_speech" in rules_of(text, review=True)


@pytest.mark.parametrize("text", [
    "Owner's CNIC is 61101-1234567-1", "Call the waitress on her number 0301 2345678",
])
def test_personal_details_in_reviews(text):
    assert "doxxing" in rules_of(text, review=True)


def test_the_business_s_own_number_is_not_doxxing():
    own = {"03001112233"}
    assert "doxxing" not in rules_of("Call the owner on 0300 1112233", review=True,
                                     own_numbers=own)


def test_owners_bribing_reviewers():
    assert "paid_reviews" in rules_of("Give us 5 stars and get a free coffee", reply=True)


@pytest.mark.parametrize("text", [
    "Best halal sunni biryani ever? No idea, but the raita was great",
    "The shia community hall is next door, easy to find",
    "We boycotted fast food for a month and this place got us back",
    "Nice place, the staff shared their menu on request",
    "بہت اچھی چائے اور صاف جگہ",
    "Kanjoos portions but tasty",
    "Harman's shop is lovely",
])
def test_honest_reviews_are_left_alone(text):
    assert rules_of(text, review=True) == set()


# ─────────────── the normalizer ───────────────
def test_normalizer_views():
    assert "0300" in tn.numbers("۰۳۰۰ ۱۱۱ ۲۲۳۳").replace(" ", "")
    assert tn.clean("ch​ai") == "chai"
    assert tn.skeleton("kanjar") == tn.skeleton("kaanjar") != tn.skeleton("kanjoos")


@pytest.mark.parametrize("word", ["kanjoos", "banda", "bandook", "madras", "hazaar", "hamara",
                                  "bachay", "modern", "Harman", "kingdom"])
def test_everyday_words_do_not_collide_with_abuse(word):
    from app.services.moderation_rules import VULGAR_SKELETONS
    assert tn.skeleton(word) not in VULGAR_SKELETONS


# ─────────────── brands (R1 feature 1) ───────────────
@pytest.mark.parametrize("name", ["Kababjees Express", "KababJeez", "Khaadi Official Outlet",
                                  "J. Junaid Jamshed"])
def test_brand_look_alikes(name):
    assert brands.match(name) is not None


@pytest.mark.parametrize("name", ["Brew & Bloom", "Zilli Tailors", "Al-Rehman Cloth House",
                                  "Kabab Corner", "Savour Spice Kitchen", "Karachi Broast"])
def test_ordinary_names_are_not_brands(name):
    assert brands.match(name) is None


def test_red_team_bars_hold():
    """The bars the presentation quotes. The fresh set has no bar: it's reported as it is."""
    r = red_team.evaluate()
    assert all(r["checks"].values()), r["checks"]
    assert r["fresh"]["false_alarms"] == 0
    assert r["fresh"]["caught"] > r["fresh"]["then_caught"]
