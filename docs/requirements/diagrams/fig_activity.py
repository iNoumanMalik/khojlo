"""Figure: UML activity diagram with swimlanes - Verify a business listing (UC-12, Module 8)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


def action(s, cx, cy, w, h, lines, fill="#fff"):
    s.rect(cx - w / 2, cy - h / 2, w, h, fill=fill, rx=18, sw=1.5)
    n = len(lines)
    for i, t in enumerate(lines):
        s.text(cx, cy + (i - (n - 1) / 2) * 15 + 4.5, t, size=12.5)


def decision(s, cx, cy, w, h, lines):
    s.poly([(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy), (cx, cy - h / 2)], fill="#fff", sw=1.5)
    n = len(lines)
    for i, t in enumerate(lines):
        s.text(cx, cy + (i - (n - 1) / 2) * 14 + 4, t, size=11.5)


def merge(s, cx, cy, r=14):
    s.poly([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy), (cx, cy - r)], fill="#fff", sw=1.5)


def initial(s, x, y):
    s.add(f'<circle cx="{x}" cy="{y}" r="10" fill="{INK}"/>')


def final(s, x, y):
    s.add(f'<circle cx="{x}" cy="{y}" r="14" fill="#fff" stroke="{INK}" stroke-width="1.6"/><circle cx="{x}" cy="{y}" r="8" fill="{INK}"/>')


def bar(s, x1, x2, y):
    s.rect(x1, y - 4, x2 - x1, 8, fill=INK, rx=2, sw=1)


def arrow(s, pts, label=None, lx=None, ly=None, anchor="middle"):
    s.poly(pts, end="filled")
    if label:
        s.label(lx, ly, label, size=11.5, anchor=anchor, italic=False, fill=INK)


def build():
    W, H = 1800, 1330
    s = Svg(W, H, "Activity diagram: Verify a business listing (UC-12)",
            "Swimlanes: Business owner · Khojlo system · Administrator. Automatic checks decide most cases; an admin only sees referred ones")
    lanes = [("Business owner", 40, 470, BLUE), ("Khojlo system", 470, 1090, GREEN), ("Administrator", 1090, 1770, AMBER)]
    for name, x1, x2, f in lanes:
        s.rect(x1, 100, x2 - x1, 1210, fill=TIER, sw=1.5, rx=0)
        s.rect(x1, 100, x2 - x1, 40, fill=f, sw=1.5, rx=0)
        s.text((x1 + x2) / 2, 127, name, size=15, weight="bold")

    OWN, SYS, ADM = 255, 780, 1405

    # owner lane
    initial(s, OWN, 180)
    merge(s, OWN, 230)
    action(s, OWN, 305, 300, 74, ["Complete the listing", "category · description · address", "map pin · phone · photo · hours"])
    action(s, OWN, 405, 300, 54, ["Take a storefront photo in the app"])
    arrow(s, [(OWN, 190), (OWN, 216)])
    arrow(s, [(OWN, 244), (OWN, 268)])
    arrow(s, [(OWN, 342), (OWN, 378)])

    # system lane
    action(s, SYS, 480, 300, 70, ["Re-run the four checks", "email · profile · storefront · record"])
    arrow(s, [(OWN, 432), (OWN, 480), (630, 480)])
    decision(s, SYS, 600, 240, 92, ["All four checks", "pass?"])
    arrow(s, [(SYS, 515), (SYS, 554)])
    action(s, 1005, 600, 140, 60, ["Mark Verified,", "notify owner"], fill=GREEN)
    arrow(s, [(900, 600), (935, 600)], "[yes]", 917, 588)
    final(s, 1005, 680)
    arrow(s, [(1005, 630), (1005, 666)])
    decision(s, SYS, 760, 270, 104, ["First three pass and", "a report or flag", "is open?"])
    arrow(s, [(SYS, 646), (SYS, 708)], "[no]", 792, 680, anchor="start")
    action(s, 1005, 760, 140, 84, ["Refer to admin:", "Pending review,", "notify owner"], fill=AMBER)
    arrow(s, [(915, 760), (935, 760)], "[yes]", 925, 748)
    action(s, SYS, 890, 260, 54, ["Show what is still missing"])
    arrow(s, [(SYS, 812), (SYS, 863)], "[no]", 792, 840, anchor="start")

    # owner: fix missing, loop back
    action(s, OWN, 890, 220, 54, ["Fix the missing items"])
    arrow(s, [(650, 890), (365, 890)])
    arrow(s, [(145, 890), (90, 890), (90, 230), (241, 230)])

    # admin lane
    merge(s, ADM, 760)
    arrow(s, [(1075, 760), (1391, 760)])
    action(s, ADM, 830, 290, 54, ["Review the listing, reports and flags"])
    arrow(s, [(ADM, 774), (ADM, 803)])
    decision(s, ADM, 920, 170, 76, ["Admin's", "decision"])
    arrow(s, [(ADM, 857), (ADM, 882)])
    # branches
    arrow(s, [(1320, 920), (1210, 920), (1210, 980)], "[request more info]", 1265, 908)
    arrow(s, [(ADM, 958), (ADM, 980)], "[approve]", 1415, 972, anchor="start")
    arrow(s, [(1490, 920), (1600, 920), (1600, 980)], "[reject]", 1545, 908)

    action(s, 1210, 1010, 150, 60, ["Mark Needs info,", "notify owner"], fill=AMBER)
    action(s, ADM, 1010, 150, 60, ["Mark Verified"], fill=GREEN)
    action(s, 1600, 1010, 150, 60, ["Mark Rejected,", "notify owner"], fill=ROSE)
    arrow(s, [(1600, 1040), (1600, 1090)])
    final(s, 1600, 1104)
    s.label(1600, 1140, "owner may ask again", size=11.5, italic=False, fill=GREY)

    # fork / join for the two independent follow-ups of an approval
    arrow(s, [(ADM, 1040), (ADM, 1086)])
    bar(s, 1330, 1480, 1090)
    action(s, 1350, 1150, 110, 50, ["Write audit", "log"])
    action(s, 1465, 1150, 110, 50, ["Notify owner", "(push + in-app)"])
    arrow(s, [(1350, 1094), (1350, 1125)])
    arrow(s, [(1465, 1094), (1465, 1125)])
    bar(s, 1330, 1480, 1210)
    arrow(s, [(1350, 1175), (1350, 1206)])
    arrow(s, [(1465, 1175), (1465, 1206)])
    arrow(s, [(ADM, 1214), (ADM, 1238)])
    final(s, ADM, 1252)

    # needs-info: owner answers, then back to the admin merge
    action(s, OWN, 1010, 220, 80, ["Owner answers: retakes the", "storefront photo and asks", "for a new review"], fill="#fff")
    arrow(s, [(1135, 1010), (365, 1010)])
    arrow(s, [(OWN, 1050), (OWN, 1278), (1740, 1278), (1740, 760), (1419, 760)])
    s.text(40, 1322, "Decision outcomes follow verification_service.refresh() and decide(); every outcome also writes an audit-log entry.", size=12, fill=GREY, anchor="start")
    return s


if __name__ == "__main__":
    build().save(os.path.join(HERE, "activity_diagram.svg"))
    print("ok")
