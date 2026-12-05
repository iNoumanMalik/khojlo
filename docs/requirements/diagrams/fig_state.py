"""Figure: UML state machine of the Business listing (verification lifecycle + visibility region)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


def state(s, x, y, w, h, name, action=None, fill="#fff"):
    s.rect(x, y, w, h, fill=fill, rx=16, sw=1.6)
    s.text(x + w / 2, y + 28, name, size=15, weight="bold")
    if action:
        s.line(x, y + 40, x + w, y + 40, sw=1.0)
        s.text(x + w / 2, y + 62, action, size=11.5, fill=GREY)


def initial(s, x, y):
    s.add(f'<circle cx="{x}" cy="{y}" r="9" fill="{INK}"/>')


def final(s, x, y):
    s.add(f'<circle cx="{x}" cy="{y}" r="13" fill="#fff" stroke="{INK}" stroke-width="1.6"/><circle cx="{x}" cy="{y}" r="7" fill="{INK}"/>')


def tr(s, pts, label=None, lx=None, ly=None, anchor="middle", lines=None):
    s.poly(pts, end="filled")
    if lines:
        for i, t in enumerate(lines):
            s.label(lx, ly + i * 15, t, size=11.5, anchor=anchor, italic=False, fill=INK)
    elif label:
        s.label(lx, ly, label, size=11.5, anchor=anchor, italic=False, fill=INK)


def build():
    s = Svg(1640, 960, "State machine of a Business listing",
            "Two orthogonal regions: the verification lifecycle (automatic checks, admin review) and listing visibility (published / suspended)")

    s.rect(40, 100, 1560, 520, fill=TIER, sw=1.4, rx=10)
    s.text(60, 126, "Verification region", size=14, weight="bold", anchor="start", fill=GREY)
    s.rect(40, 640, 1560, 250, fill=TIER, sw=1.4, rx=10)
    s.text(60, 666, "Visibility region", size=14, weight="bold", anchor="start", fill=GREY)

    # ---- verification region
    initial(s, 90, 370)
    state(s, 150, 330, 190, 90, "Unverified", "entry / is_verified = false")
    state(s, 780, 170, 210, 90, "Verified", "entry / is_verified = true", fill=GREEN)
    state(s, 780, 330, 210, 90, "Pending review", "waiting for an admin", fill=AMBER)
    state(s, 1160, 330, 210, 90, "Needs info", "admin asked the owner", fill=AMBER)
    state(s, 780, 500, 210, 90, "Rejected", "entry / is_verified = false", fill=ROSE)
    final(s, 245, 570)

    tr(s, [(99, 370), (150, 370)], "business created", 100, 350)
    # Unverified -> Verified
    tr(s, [(210, 330), (210, 195), (780, 195)], lines=["checks [email ∧ profile ∧ storefront ∧ record all pass]", "/ auto-verify, notify owner"], lx=495, ly=170)
    # Verified -> Unverified
    tr(s, [(780, 235), (290, 235), (290, 330)], lines=["name or location changed", "/ remove badge, delete storefront photo, ask for a new one"], lx=535, ly=256, anchor="middle")
    # Unverified -> Pending
    tr(s, [(340, 375), (780, 375)], lines=["checks [email ∧ profile ∧ storefront pass ∧ open report or flag]", "/ refer to admin, notify owner"], lx=560, ly=345)
    # Pending -> Verified
    tr(s, [(885, 330), (885, 260)], "admin approves / badge on, notify owner", 900, 300, anchor="start")
    # Pending -> Rejected / Rejected -> Pending
    tr(s, [(840, 420), (840, 500)], None)
    s.label(835, 462, "admin rejects [note given]", size=11.5, anchor="end", italic=False, fill=INK)
    tr(s, [(930, 500), (930, 420)], None)
    s.label(940, 462, "owner asks again [storefront photo exists]", size=11.5, anchor="start", italic=False, fill=INK)
    # Pending <-> Needs info
    tr(s, [(990, 360), (1160, 360)], lines=["admin asks", "[note given]"], lx=1075, ly=330)
    tr(s, [(1160, 395), (990, 395)], lines=["owner answers", "[storefront photo exists]"], lx=1075, ly=416)
    # Verified -> Rejected (revoke)
    tr(s, [(990, 215), (1460, 215), (1460, 545), (990, 545)], lines=["admin revokes badge [note given]", "/ notify owner"], lx=1230, ly=190)
    # delete -> final
    tr(s, [(245, 420), (245, 557)], "owner deletes the business (from any state)", 262, 500, anchor="start")

    # ---- visibility region
    initial(s, 120, 800)
    state(s, 190, 765, 210, 70, "Published", None, fill=GREEN)
    state(s, 760, 765, 210, 70, "Suspended", None, fill=ROSE)
    tr(s, [(129, 800), (190, 800)])
    tr(s, [(400, 785), (760, 785)], lines=["admin suspends [reason]", "/ unpublish, notify owner"], lx=580, ly=752)
    tr(s, [(760, 820), (400, 820)], lines=["admin reinstates", "/ republish, notify owner"], lx=580, ly=852)
    s.text(1000, 800, "While a listing is suspended the automatic checks do not run,", size=12, fill=GREY, anchor="start")
    s.text(1000, 818, "and the verification status is kept unchanged.", size=12, fill=GREY, anchor="start")
    s.text(60, 925, "Event [guard] / action.  Checks = verification_service.refresh(): email, profile, storefront and record. Source: BusinessProfile.verification_status and suspended_at.",
           size=12, fill=GREY, anchor="start")
    return s


if __name__ == "__main__":
    build().save(os.path.join(HERE, "state_machine.svg"))
    print("ok")
