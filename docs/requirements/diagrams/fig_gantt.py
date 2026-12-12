"""Figure: Gantt chart of Khojlo in the format of the FYP presentation template (task table, filled sprint cells).
Agile Scrum: modules overlap because the team worked on several of them in the same sprints, and testing, documentation
and the sprint ceremonies run through the whole project. This is the only figure that uses colour (template navy / blue)."""
import os, sys
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import Svg, INK, GREY

HERE = os.path.dirname(__file__)
NAVY, BLUE, GRID, GROUP = "#1F3864", "#2F5597", "#7F7F7F", "#E7E6E6"
ARROW = "#222222"
LIGHT = "#9DB7E0"
SERIF = "'Times New Roman', Times, serif"

START = date(2026, 5, 6)
END = date(2026, 12, 14)
NSP = 16
SP = lambda i: START + timedelta(days=14 * i)

X_TASK, TASK_W, CW, RH, TOP = 24, 400, 88, 44, 96
W = X_TASK + TASK_W + NSP * CW + 40
X0 = X_TASK + TASK_W
colx = lambda i: X0 + i * CW
INSET, BH = 12, 18          # gap between a bar and its sprint column line; bar height

# (kind, key, label, first sprint, last sprint); bars of different rows overlap where the work ran in parallel
ROWS = [
    ("grp", "g0", "Increment 0 · Requirements (10%)", 0, 1),
    ("task", "req", "Requirement analysis", 0, 0),
    ("task", "srs", "Software Requirements Specification (SRS)", 0, 1),
    ("ms", "ms0", "10% evaluation", 2),
    ("grp", "g1", "Increment 1 · Core MVP (30%)", 2, 5),
    ("task", "sdd", "System Design (SDD)", 2, 3),
    ("task", "m1", "M1 · Authentication and profile", 2, 3),
    ("task", "m2", "M2 · Business registration", 3, 4),
    ("task", "m3", "M3 · Discovery feed", 4, 5),
    ("ms", "ms1", "30% evaluation", 6),
    ("grp", "g2", "Increment 2 · Core features (60%)", 6, 10),
    ("task", "m4", "M4 · Search, filter and compare", 6, 7),
    ("task", "m5", "M5 · Reviews and ratings", 6, 7),
    ("task", "m6", "M6 · Maps and location", 7, 8),
    ("task", "m9", "M9 · Chat and messaging", 8, 9),
    ("task", "m8", "M8 · Admin and moderation", 9, 10),
    ("ms", "ms2", "60% evaluation", 11),
    ("grp", "g3", "Increment 3 · AI and release (100%)", 11, 15),
    ("task", "m7", "M7 · AI chatbot (RAG)", 11, 13),
    ("task", "m10", "M10 · AI personalisation", 12, 14),
    ("task", "uat", "Performance, security, system testing, UAT", 13, 14),
    ("task", "rel", "Deployment and final documentation", 14, 15),
    ("ms", "ms3", "100% evaluation · 14 Dec 2026", 16),
    ("grp", "g4", "Throughout the project (parallel)", 0, 15),
    ("cont", "tests", "Backend and Flutter automated tests in every sprint", 2, 14),
    ("cont", "docs", "Documentation: SRS, SDD and the report", 0, 15),
    ("cont", "scrum", "Sprint planning, review and retrospective", 0, 15),
]


# forward chain of dependent tasks; every forward arrow has a dashed backward arrow (feedback and rework)
FLOW = [("req", "srs"), ("srs", "ms0"), ("ms0", "sdd"), ("sdd", "m1"), ("m1", "m2"), ("m2", "m3"), ("m3", "ms1"), ("ms1", "m4"),
        ("m4", "m5"), ("m5", "m6"), ("m6", "m9"), ("m9", "m8"), ("m8", "ms2"), ("ms2", "m7"),
        ("m7", "m10"), ("m10", "uat"), ("uat", "rel"), ("rel", "ms3")]


def build():
    s = Svg(W, 1200, "Khojlo: Agile Scrum development plan (Gantt chart)",
            f"{NSP} two-week sprints · {START.day} {START:%b} – {END.day} {END:%b %Y}")
    T = s.text

    pos, rows, y = {}, [], TOP + 58
    for r in ROWS:
        rows.append((r, y))
        y += RH
    bottom = y
    for r, ry in rows:
        cy = ry + RH / 2
        if r[0] in ("task", "cont"):
            _, k, lab, a, b = r
            pos[k] = dict(x1=colx(a) + INSET, x2=colx(b + 1) - INSET, y1=cy - BH / 2, y2=cy + BH / 2, cy=cy, kind="task")
        elif r[0] == "ms":
            _, k, lab, c = r
            pos[k] = dict(cx=colx(c), x1=colx(c) - 10, x2=colx(c) + 10, y1=cy - 10, y2=cy + 10, cy=cy, kind="ms")

    # ---- table
    for r, ry in rows:
        s.rect(X_TASK, ry, TASK_W + NSP * CW, RH, fill=GROUP if r[0] == "grp" else "#fff", stroke=GRID, sw=1, rx=0)
    s.rect(X_TASK, TOP, TASK_W, 58, fill=NAVY, stroke=GRID, sw=1, rx=0)
    T(X_TASK + 10, TOP + 36, "Task", size=18, weight="bold", fill="#fff", anchor="start")
    for i in range(NSP):
        s.rect(colx(i), TOP, CW, 58, fill=NAVY, stroke=GRID, sw=1, rx=0)
        T(colx(i) + CW / 2, TOP + 26, f"S{i}", size=18, weight="bold", fill="#fff")
        d = SP(i)
        T(colx(i) + CW / 2, TOP + 47, f"{d.day} {d:%b}", size=12.5, fill="#DCE4F2")
    for i in range(NSP + 1):
        s.line(colx(i), TOP + 58, colx(i), bottom, stroke=GRID, sw=1)

    for r, ry in rows:
        cy = ry + RH / 2
        if r[0] == "grp":
            _, k, lab, a, b = r
            T(X_TASK + 10, cy + 5.5, lab, size=16, weight="bold", anchor="start")
            s.rect(colx(a) + INSET, cy - 4, colx(b + 1) - colx(a) - 2 * INSET, 8, fill=NAVY, stroke=NAVY, sw=1, rx=2)
        elif r[0] in ("task", "cont"):
            p = pos[r[1]]
            T(X_TASK + 24, cy + 5.5, r[2], size=15.5, anchor="start")
            fillc = BLUE if r[0] == "task" else LIGHT
            s.rect(p["x1"], p["y1"], p["x2"] - p["x1"], BH, fill=fillc, stroke=BLUE, sw=1, rx=0)
        else:
            p = pos[r[1]]
            T(X_TASK + 24, cy + 5.5, r[2], size=15.5, anchor="start", weight="bold")
            s.poly([(p["cx"], p["y1"]), (p["cx"] + 10, cy), (p["cx"], p["y2"]), (p["cx"] - 10, cy), (p["cx"], p["y1"])],
                   fill=NAVY, stroke=NAVY, sw=1.5)

    # ---- forward arrows (solid) and backward arrows (dashed)
    for a_k, b_k in FLOW:
        a, b = pos[a_k], pos[b_k]
        if a["kind"] == "ms":
            s.poly([(a["cx"], a["y2"]), (a["cx"], b["cy"]), (b["x1"] - 1, b["cy"])], stroke=ARROW, sw=1.5, end="filled")
        elif b["kind"] == "ms":
            xv = a["x2"] - 8
            s.poly([(xv, a["y2"]), (xv, b["cy"]), (b["x1"] - 1, b["cy"])], stroke=ARROW, sw=1.5, end="filled")
        elif a["x2"] - 30 > b["x1"]:
            # the two tasks overlap in time: the arrows run straight down from the running task to the one that starts inside it
            xf, xb = b["x1"] + 10, b["x1"] + 28
            s.poly([(xf, a["y2"]), (xf, b["y1"] - 1)], stroke=ARROW, sw=1.5, end="filled")
            s.poly([(xb, b["y1"]), (xb, a["y2"] + 1)], stroke=ARROW, sw=1.5, dash="5 3", end="filled")
        else:
            xv = a["x2"] - 8
            s.poly([(xv, a["y2"]), (xv, b["cy"]), (b["x1"] - 1, b["cy"])], stroke=ARROW, sw=1.5, end="filled")
            xb = b["x1"] + 8
            s.poly([(xb, b["y1"]), (xb, a["cy"]), (a["x2"] + 1, a["cy"])], stroke=ARROW, sw=1.5, dash="5 3", end="filled")

    # ---- legend
    ly = bottom + 40
    s.line(X_TASK, ly - 20, X_TASK + TASK_W + NSP * CW, ly - 20, stroke=GRID, sw=1)
    lx = X_TASK

    def item(draw, text, w):
        nonlocal lx
        draw(lx, ly)
        T(lx + 46, ly + 5, text, size=15, anchor="start")
        lx += 46 + w

    item(lambda x, y: s.rect(x, y - 9, 32, 18, fill=BLUE, stroke=BLUE, sw=1, rx=0), "Module or task worked on in a sprint", 300)
    item(lambda x, y: s.rect(x, y - 9, 32, 18, fill=LIGHT, stroke=BLUE, sw=1, rx=0), "Activity through many sprints", 300)
    item(lambda x, y: s.poly([(x, y - 6), (x, y + 5), (x + 34, y + 5)], stroke=ARROW, sw=1.5, end="filled"), "Forward flow to the next task", 270)
    item(lambda x, y: s.poly([(x, y + 5), (x, y - 6), (x + 34, y - 6)], stroke=ARROW, sw=1.5, dash="5 3", end="filled"), "Backward flow: feedback and rework", 310)
    item(lambda x, y: s.poly([(x + 16, y - 10), (x + 26, y), (x + 16, y + 10), (x + 6, y), (x + 16, y - 10)], fill=NAVY, stroke=NAVY, sw=1.5), "Evaluation milestone", 200)
    T(X_TASK, ly + 40, "Two-week sprints. Bars that share a sprint column show work done in parallel by the team, and every forward arrow has a matching backward arrow for feedback. Each sprint ends with a review. The 10%, 30%, 60% and 100% evaluations are marked; the last is on 14 Dec 2026.",
      size=14, fill=GREY, anchor="start")
    s.h = ly + 62
    s.parts = [p.replace("Arial, 'Segoe UI', sans-serif", SERIF) for p in s.parts]
    return s


if __name__ == "__main__":
    build().save(os.path.join(HERE, "gantt_chart.svg"))
    print("ok")
