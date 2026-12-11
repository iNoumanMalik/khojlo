"""System sequence diagrams (analysis level): one actor and the whole system as one lifeline.
Drawn in the same style as the combined diagram sequence_ssd.png: python fig_ssd.py, then python render_svg.py ssd_customer ssd_owner ssd_admin."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import Svg, INK, GREY

HERE = os.path.dirname(__file__)
W = 1240
AX, SX = 230, 930          # x of the actor lifeline and of the system lifeline
GAP = 58                    # vertical distance between two messages


def build(frame, actor, items):
    s = Svg(W, 3000, None, None)
    T = s.text
    # ---- first pass: lay out
    y, rows, frags = 232, [], []
    stack = []
    bars, open_bar = [], None
    for it in items:
        k = it[0]
        if k == "msg":
            rows.append(("msg", y, it[1])); open_bar = len(bars); bars.append([y, None]); y += GAP
        elif k == "ret":
            rows.append(("ret", y, it[1]))
            if not stack and open_bar is not None:
                bars[open_bar][1] = y; open_bar = None
            y += GAP
        elif k == "alt":
            stack.append([y - 20, it[1], []]); y += 38
        elif k == "else":
            stack[-1][2].append((y - 16, it[1])); y += 36
        elif k == "end":
            top, cond, elses = stack.pop()
            frags.append((top, y - 10, cond, elses))
            if not stack and open_bar is not None:
                bars[open_bar][1] = y - 10; open_bar = None
            y += 22
        elif k == "gap":
            y += it[1]
    bottom = y + 20
    H = bottom + 50
    s.h = H
    # ---- frame and label
    s.rect(18, 18, W - 36, H - 36, fill="#fff", stroke=INK, sw=2, rx=0)
    tw = 9.2 * len(frame) + 40
    s.poly([(18, 18), (18 + tw, 18), (18 + tw, 44), (18 + tw - 14, 58), (18, 58), (18, 18)], fill="#fff", stroke=INK, sw=2)
    T(34, 44, frame, size=17, anchor="start", weight="bold")
    # ---- actor and system head
    s.actor(AX, 112, actor, scale=1.4)
    s.rect(SX - 105, 84, 210, 52, fill="#fff", stroke=INK, sw=1.8, rx=14)
    T(SX, 117, ":Khojlo System", size=18)
    # ---- lifelines
    s.path(f"M{AX} 188 V{bottom}", sw=1.2, dash="7 6")
    s.path(f"M{SX} 136 V{bottom}", sw=1.2, dash="7 6")
    # ---- fragments
    for top, bot, cond, elses in frags:
        s.rect(60, top, W - 120, bot - top, fill="none", stroke=INK, sw=1.5, rx=0)
        s.poly([(60, top), (118, top), (118, top + 16), (106, top + 28), (60, top + 28), (60, top)], fill="#fff", stroke=INK, sw=1.5)
        T(72, top + 20, "alt", size=15, anchor="start", weight="bold")
        T(132, top + 22, f"[{cond}]", size=15, anchor="start", italic=True)
        for ey, ec in elses:
            s.path(f"M60 {ey} H{W - 60}", sw=1.3, dash="8 6")
            T(72, ey + 20, f"[{ec}]", size=15, anchor="start", italic=True)
    # ---- activation bars: from the call to the last reply that belongs to it
    for b0, b1 in bars:
        s.rect(SX - 7, b0 - 8, 14, (b1 or b0 + 30) - b0 + 16, fill="#fff", stroke=INK, sw=1.4, rx=0)
    n = 0
    for k, yy, text in rows:
        if k == "msg":
            n += 1
            s.path(f"M{AX} {yy} H{SX - 7}", sw=1.6, end="filled")
            T((AX + SX) / 2, yy - 9, f"{n}: {text}", size=16)
        else:
            n += 1
            s.path(f"M{SX - 7} {yy} H{AX}", sw=1.4, dash="7 5", end="open")
            T((AX + SX) / 2, yy - 9, f"{n}: {text}", size=16)
    return s


DIAGRAMS = {
    "ssd_customer": ("sd Customer: search, compare and review a business", "Customer", [
        ("msg", "login(email, password)"), ("ret", "session token"),
        ("msg", "searchBusinesses(keyword, filters)"), ("ret", "ranked results, new businesses first"),
        ("msg", "compareBusinesses(businessIds)"), ("ret", "side-by-side comparison"),
        ("msg", "viewBusiness(businessId)"), ("ret", "business details, offers and reviews"),
        ("msg", "submitReview(businessId, rating, comment, photos)"),
        ("alt", "rating or text invalid"), ("ret", "validation error"),
        ("else", "customer owns the business or already reviewed it"), ("ret", "review refused"),
        ("else", "valid review"), ("ret", "review published with the new average rating"),
        ("end",),
    ]),
    "ssd_owner": ("sd Business Owner: register, verify and promote a business", "Business Owner", [
        ("msg", "registerBusiness(details, location, photos)"),
        ("alt", "required field missing or map pin invalid"), ("ret", "validation error"),
        ("else", "valid details"), ("ret", "business listed with its verification status"),
        ("end",),
        ("msg", "submitStorefrontPhoto(businessId, photo)"), ("ret", "checks run: passed, or what is still missing"),
        ("msg", "createOffer(businessId, title, deal, startDate, endDate)"),
        ("alt", "end date before start date"), ("ret", "invalid dates"),
        ("else", "valid dates"), ("ret", "offer saved"),
        ("end",),
        ("msg", "replyToMessage(conversationId, text)"), ("ret", "message delivered"),
    ]),
    "ssd_admin": ("sd Admin: resolve a report and decide a verification", "Admin", [
        ("msg", "openReports()"), ("ret", "queue of open reports and flags"),
        ("msg", "resolveReport(reportId, action)"),
        ("alt", "action = remove or suspend"), ("ret", "content removed or account suspended, report resolved"),
        ("else", "action = dismiss"), ("ret", "report dismissed"),
        ("end",),
        ("msg", "reviewBusiness(businessId)"), ("ret", "listing with open reports and flags"),
        ("msg", "decideVerification(businessId, decision, note)"),
        ("alt", "decision = approve"), ("ret", "status Verified, owner notified"),
        ("else", "decision = reject or needs info"), ("ret", "status Rejected or Needs info, note saved, owner notified"),
        ("end",),
        ("msg", "viewAuditLog()"), ("ret", "decisions with time and administrator"),
    ]),
}

if __name__ == "__main__":
    for name, (frame, actor, items) in DIAGRAMS.items():
        build(frame, actor, items).save(os.path.join(HERE, name + ".svg"))
        print(name)
