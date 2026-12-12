import copy, json, re, sys
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from lxml import etree
from PIL import Image, ImageChops

SRC, OUT = sys.argv[1], sys.argv[2]
DIAG = "D:/COMSATS/FYP/khojlo/docs/requirements/diagrams/"
THES = "D:/COMSATS/FYP/khojlo/docs/100%_presentation_docs/thesis_generator/thesis/"
TMP = "C:/Users/sayya/AppData/Local/Temp/claude/s/874077340348/scratchpad/ext/"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"; ns = {"a": A}
PT = 12700
NAVY = RGBColor(0x1F, 0x38, 0x64); INK = RGBColor(0x26, 0x26, 0x26)
FONT = "Times New Roman"

prs = Presentation(SRC)
orig = list(prs.slides)
S = lambda n: orig[n - 1]

def dup(src):
    new = prs.slides.add_slide(src.slide_layout)
    for sh in list(new.shapes): sh._element.getparent().remove(sh._element)
    for el in src.shapes._spTree:
        if el.tag.endswith("}nvGrpSpPr") or el.tag.endswith("}grpSpPr"): continue
        new.shapes._spTree.append(copy.deepcopy(el))
    return new

def title(slide): return [s for s in slide.shapes if s.is_placeholder and s.placeholder_format.type in (1, 3)][0]
def body(slide): return [s for s in slide.shapes if s.is_placeholder and s.placeholder_format.type in (2, 7)][0]
def set_title(slide, text):
    tf = title(slide).text_frame
    p = tf.paragraphs[0]
    for r in p.runs[1:]: r._r.getparent().remove(r._r)
    # drop line breaks inside the paragraph
    for br in p._p.findall("a:br", ns): p._p.remove(br)
    p.runs[0].text = text
    for extra in tf.paragraphs[1:]: extra._p.getparent().remove(extra._p)
def drop_body(slide):
    for s in list(slide.shapes):
        if s.is_placeholder and s.placeholder_format.type in (2, 7): s._element.getparent().remove(s._element)

def add_text(slide, x, y, w, h, paras, size=16, bold_first=False, font=FONT, color=INK, name="Text"):
    tb = slide.shapes.add_textbox(Emu(x * PT), Emu(y * PT), Emu(w * PT), Emu(h * PT)); tb.name = name
    tf = tb.text_frame; tf.word_wrap = True
    for i, t in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.alignment = PP_ALIGN.LEFT
        r = p.add_run(); r.text = t; r.font.size = Pt(size); r.font.name = font; r.font.color.rgb = color
        if bold_first and i == 0: r.font.bold = True
    return tb

def set_bullets(slide, items, size=20, space=8):
    """items: str (bullet) or ('h', str) for a bold non-bullet heading."""
    ph = body(slide); tf = ph.text_frame
    txb = tf._txBody
    ps = txb.findall("a:p", ns)
    for p in ps[1:]: txb.remove(p)
    first = ps[0]
    for r in first.findall("a:r", ns): first.remove(r)
    for e in first.findall("a:endParaRPr", ns): first.remove(e)
    proto = copy.deepcopy(first)
    txb.remove(first)
    for it in items:
        p = copy.deepcopy(proto)
        head = isinstance(it, tuple)
        text = it[1] if head else it
        ppr = p.find("a:pPr", ns)
        if ppr is None: ppr = etree.SubElement(p, "{%s}pPr" % A); p.insert(0, ppr)
        if head:
            ppr.set("marL", "0"); ppr.set("indent", "0")
            for c in list(ppr): ppr.remove(c)
            etree.SubElement(ppr, "{%s}buNone" % A)
        sb = etree.SubElement(ppr, "{%s}spcBef" % A); etree.SubElement(sb, "{%s}spcPts" % A, val=str(space * 100))
        ppr.insert(0, sb) if not head else None
        r = etree.SubElement(p, "{%s}r" % A)
        rpr = etree.SubElement(r, "{%s}rPr" % A, lang="en-US", sz=str(size * 100), dirty="0")
        if head: rpr.set("b", "1")
        t = etree.SubElement(r, "{%s}t" % A); t.text = text
        txb.append(p)
    ph.left = Emu(36 * PT); ph.width = Emu(648 * PT); ph.top = Emu(116 * PT); ph.height = Emu(370 * PT)

def fit(slide, path, x, y, w, h, name, alt, crop=None):
    im = Image.open(path).convert("RGB")
    if crop: im = im.crop(crop)
    bb = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    if bb:
        m = 14; im = im.crop((max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m)))
    tmp = TMP + "img_" + re.sub(r"\W", "_", name + alt)[:40] + ".png"; im.save(tmp)
    iw, ih = im.size; s = min(w / iw, h / ih); pw, ph = iw * s, ih * s
    pic = slide.shapes.add_picture(tmp, Emu(int((x + (w - pw) / 2) * PT)), Emu(int((y + (h - ph) / 2) * PT)), Emu(int(pw * PT)), Emu(int(ph * PT)))
    pic.name = name; pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic

def diagram(slide, png, ttl, alt, area=(30, 112, 660, 388), caption=None):
    drop_body(slide)
    if ttl: set_title(slide, ttl)
    a = list(area)
    if caption: a[3] -= 40
    fit(slide, DIAG + png, *a, name="Diagram", alt=alt)
    if caption: add_text(slide, 36, a[1] + a[3] + 4, 648, 38, [caption], size=13, name="Caption")

def card(slide, x, y, w, h, head, body_, hsz=16, bsz=14):
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x * PT), Emu(y * PT), Emu(w * PT), Emu(h * PT))
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xF2, 0xF2, 0xF2); box.line.fill.background(); box.shadow.inherit = False; box.name = "Card " + head
    tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Emu(9 * PT); tf.margin_top = Emu(6 * PT); tf.margin_bottom = Emu(4 * PT)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
    r = p.add_run(); r.text = head; r.font.size = Pt(hsz); r.font.bold = True; r.font.name = FONT; r.font.color.rgb = NAVY
    for b_ in ([body_] if isinstance(body_, str) else body_):
        p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.LEFT; p2.space_before = Pt(4)
        r2 = p2.add_run(); r2.text = b_; r2.font.size = Pt(bsz); r2.font.name = FONT; r2.font.color.rgb = INK
    return box

def table(slide, x, y, widths, header, rows, size=14, hsize=14, first_bold=False, center_cols=()):
    h = 28 + 26 * len(rows)
    gf = slide.shapes.add_table(len(rows) + 1, len(widths), Emu(x * PT), Emu(y * PT), Emu(sum(widths) * PT), Emu(h * PT)); gf.name = "Table"
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    for k in ("firstRow", "bandRow"): tblPr.attrib.pop(k, None)
    sid = tblPr.find("a:tableStyleId", ns)
    if sid is None: sid = etree.SubElement(tblPr, "{%s}tableStyleId" % A)
    sid.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"
    for i, w in enumerate(widths): tbl.columns[i].width = Emu(int(w * PT))
    def fill(cell, text, sz, bold=False, color=INK, bg=None, align=None):
        tf = cell.text_frame; tf.word_wrap = True
        lines = str(text).split("\n")
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            if align: p.alignment = align
            r = p.add_run(); r.text = line; r.font.size = Pt(sz); r.font.name = FONT; r.font.bold = bold; r.font.color.rgb = color
        cell.margin_left = cell.margin_right = Emu(5 * PT); cell.margin_top = cell.margin_bottom = Emu(3 * PT)
        cell.vertical_anchor = MSO_ANCHOR.TOP
        if bg is not None: cell.fill.solid(); cell.fill.fore_color.rgb = bg
    for j, t in enumerate(header): fill(tbl.cell(0, j), t, hsize, True, RGBColor(255, 255, 255), NAVY)
    for i, r in enumerate(rows, 1):
        for j, t in enumerate(r):
            fill(tbl.cell(i, j), t, size, bold=(first_bold and j == 0), bg=RGBColor(0xF7, 0xF7, 0xF7) if i % 2 == 0 else RGBColor(255, 255, 255),
                 align=PP_ALIGN.CENTER if j in center_cols else None)
    for i in range(len(rows) + 1): tbl.rows[i].height = Emu(26 * PT)
    return gf

def kv_pairs(fn, key):
    s = open(THES + fn, encoding="utf-8").read()
    i = s.index(f'b.kv("{key}"'); j = s.index("  ]);", i)
    return [(m.group(1), json.loads(m.group(2))) for m in re.finditer(r'\["([^"]+)", ("(?:[^"\\]|\\.)*")\]', s[i:j])]
def js_rows(fn, pattern):
    out = []
    for line in open(THES + fn, encoding="utf-8"):
        t = line.strip()
        if re.match(pattern, t): out.append(json.loads(t.rstrip(",")))
    return out
strip = lambda t: re.sub(r"\*\*", "", t)

# ------------------------------------------------------------------ create duplicates before editing
fr2 = dup(S(4)); uc2 = dup(S(6)); cls2 = dup(S(9)); tc2 = dup(S(12))
arch = dup(S(14)); state = dup(S(14)); pk2 = dup(S(15)); dt2 = dup(S(17)); ps1 = dup(S(17)); ps2 = dup(S(17))

# ------------------------------------------------------------------ 1 title
s1 = S(1)
tt = [s for s in s1.shapes if s.name == "Title 1"][0]
tt.text_frame.paragraphs[0].runs[0].text = "Khojlo: Local Business Discovery Platform"
for r in tt.text_frame.paragraphs[0].runs[1:]: r._r.getparent().remove(r._r)
tt.top = Emu(90 * PT); tt.height = Emu(130 * PT)
sub = [s for s in s1.shapes if s.name == "Subtitle 2" and s.is_placeholder][0]
sub.top = Emu(240 * PT); sub.height = Emu(170 * PT); sub.left = Emu(60 * PT); sub.width = Emu(600 * PT)
tf = sub.text_frame
base = tf.paragraphs[0]
lines = ["Kazim Shaukat (CIIT/SP23-BSE-024/ATD)", "Sayyam Tahir (CIIT/SP23-BSE-014/ATD)", "Nouman Khan (CIIT/SP23-BSE-012/ATD)", "Supervisor: Muhammad Tariq Baloch"]
for p in tf.paragraphs[1:]: p._p.getparent().remove(p._p)
for r in base.runs[1:]: r._r.getparent().remove(r._r)
base.runs[0].text = lines[0]; base.runs[0].font.size = Pt(18)
for t in lines[1:]:
    np_ = copy.deepcopy(base._p); tf._txBody.append(np_)
    from pptx.text.text import _Paragraph
    pp = _Paragraph(np_, tf); pp.runs[0].text = t; pp.runs[0].font.size = Pt(18)
for s in s1.shapes:
    if s.has_text_frame and s.text_frame.text.startswith("External Presentation"): s.text_frame.paragraphs[0].runs[0].text = "Final Year Project: External Presentation"
    if s.has_text_frame and s.text_frame.text.startswith("COMSATS Institute"): pass
for s in s1.shapes:
    if s.has_text_frame and "COMSATS Institute of IT" in s.text_frame.text:
        for p in s.text_frame.paragraphs:
            for r in p.runs:
                if "COMSATS Institute of IT" in r.text: r.text = r.text.replace("COMSATS Institute of IT, Abbottabad", "COMSATS University Islamabad, Abbottabad Campus")

# ------------------------------------------------------------------ 2 introduction
set_bullets(S(2), [
    "Khojlo is a mobile and web platform for discovering local businesses, built with Flutter, FastAPI and PostgreSQL.",
    "Problem: search results favour popular businesses, so new and small businesses stay hidden, and fake reviews and unverified listings are hard to spot.",
    "Solution: new businesses are shown first, customers search, filter and compare, and a business is verified automatically when it passes four checks.",
    "Users: customers, business owners and administrators.",
    "Ten modules, including real-time chat, maps, an AI chatbot (RAG) and AI recommendations.",
    "Method: object-oriented analysis and design, Agile Scrum in 16 sprints.",
], size=19, space=9)

# ------------------------------------------------------------------ 3 scope
set_bullets(S(3), [
    ("h", "In scope"),
    "Authentication, profiles and favourites",
    "Business registration, offers and analytics",
    "Discovery feed, search, filters and comparison",
    "Reviews and ratings; maps and location (OpenStreetMap)",
    "Real-time chat and push notifications",
    "Admin, verification and moderation",
    "AI chatbot (RAG) and recommendations",
    ("h", "Out of scope"),
    "Online ordering, payments and delivery; iOS push notifications; offline mode; chatbot answers outside the platform's data",
], size=17, space=5)

# ------------------------------------------------------------------ 4-5 functional requirements
mods = [
    ("Module 1\nAuthentication and profile", "Register, log in with email or Google, manage the profile, verify email and reset password, save favourites, privacy consent, delete account (FR-1, 2, 7, 16, 17, 31, 32)"),
    ("Module 2\nBusiness management", "Register and manage a business, offers and campaigns, owner analytics (FR-8, 9, 10, 20)"),
    ("Module 3\nDiscovery feed", "New, trending and nearby businesses; push notifications (FR-11, 21)"),
    ("Module 4\nSearch and comparison", "Keyword search, filters and sorting, side-by-side comparison of 2 to 3 businesses (FR-3, 4, 18)"),
    ("Module 5\nReviews and ratings", "View business details, submit 1 to 5 star reviews with photos, report content (FR-5, 6, 19)"),
    ("Module 6\nMaps and location", "Interactive map, map pin for owners, route preview (FR-12)"),
    ("Module 7\nAI chatbot (RAG)", "Answers business questions only from stored platform data (FR-13)"),
    ("Module 8\nAdmin and moderation", "Automatic verification, content and account moderation, automatic flagging, guidelines and notices, audit log (FR-14, 15, 26, 27, 29, 30)"),
    ("Module 9\nChat and messaging", "Message a business, reply in real time, manage conversations, block (FR-23, 24, 25, 28)"),
    ("Module 10\nRecommendations", "Recommend businesses from interests and activity (FR-22)"),
]
for sl, part, lab in ((S(4), mods[:5], "(1/2)"), (fr2, mods[5:], "(2/2)")):
    drop_body(sl); set_title(sl, f"Functional Requirements {lab}")
    table(sl, 36, 116, [190, 458], ["Module", "Functional requirements (32 in total)"], [list(m) for m in part], size=16, hsize=16, first_bold=True)

# ------------------------------------------------------------------ 6 use case diagram
uc = S(5); drop_body(uc); set_title(uc, "Use Case Diagram")
fit(uc, DIAG + "use_case.png", 30, 108, 270, 398, "Use case diagram", "Use case diagram of Khojlo", crop=(0, 120, 2750, 4400))
card(uc, 312, 112, 378, 112, "Customer", "Searches, filters and compares businesses, writes reviews, saves favourites, messages a business, uses the AI chatbot and the map.", bsz=13)
card(uc, 312, 232, 378, 92, "Business Owner", "Registers a business, manages offers, replies to reviews and messages, views analytics.", bsz=13)
card(uc, 312, 332, 378, 62, "Administrator", "Verifies businesses, manages content and users.", bsz=13)
card(uc, 312, 402, 378, 96, "Supporting systems", "Claude API, OpenStreetMap, Firebase Cloud Messaging, email (SMTP) and Google Sign-In. 31 use cases in total.", bsz=13)

# ------------------------------------------------------------------ 7-8 fully dressed use case
rows = dict(kv_pairs("ch2.js", "uc9"))
a_rows = [[k, rows[k]] for k in ["Use case ID", "Use case name", "Actors", "Description", "Trigger", "Preconditions", "Postconditions"]]
b_rows = [[k, rows[k]] for k in ["Normal flow", "Alternative flows", "Exceptions", "Business rules"]]
for sl, part, lab in ((S(6), a_rows, "(1/2)"), (uc2, b_rows, "(2/2)")):
    drop_body(sl); set_title(sl, f"Fully Dressed Use Case: UC-9 Submit Review {lab}")
    table(sl, 36, 112, [140, 508], ["Field", "Description"], part, size=13 if lab == "(2/2)" else 15, first_bold=True)

# ------------------------------------------------------------------ 9-10 sequence diagrams
diagram(S(7), "ssd_write_review.png", "System Sequence Diagram", "System sequence diagram of Submit Review and Rating", caption="UC-9 Submit Review and Rating: the customer and the system.")
diagram(S(8), "sequence_write_review.png", "Sequence Diagram", "Design sequence diagram of Submit Review and Rating", caption="UC-9 Submit Review and Rating: every message is an operation of the receiving class.")

# ------------------------------------------------------------------ 11-12 class diagrams
diagram(S(9), "class_diagram_a.png", "Class Diagram (1/2)", "Class diagram part A", caption="Users, businesses, offers, reviews and saved lists.")
diagram(cls2, "class_diagram_b.png", "Class Diagram (2/2)", "Class diagram part B", caption="Chat, notifications, moderation, activity and AI classes.")

# ------------------------------------------------------------------ 13 ER diagram
diagram(S(10), "erd_core.png", "ER-Diagram", "Entity relationship diagram", caption="13 core tables of 28. Primary and foreign keys on every table; one active review per user per business; the receiver of a message is the other participant of the conversation.")

# ------------------------------------------------------------------ 14 test plan
set_bullets(S(11), [
    "Levels: unit tests, functional tests through the API, decision tables for business rules, integration tests and device tests.",
    "Tools: pytest with the FastAPI test client for the backend and flutter test for the application.",
    "Environment: Windows 11, Python 3.10.11 and an in-memory database; the tests create their own data.",
    "Approach: positive and negative cases linked to FR and NFR identifiers, with Pass or Fail recorded.",
    "Latest run (5 December 2026): 341 backend tests and 148 application tests passed.",
    "Manual cases: 12 unit tests and 20 functional cases all passed.",
], size=18, space=9)

# ------------------------------------------------------------------ 15-16 test cases
TC = js_rows("ch5.js", r'^\["F\d+b?",')
precond = {"F1": "Email not registered", "F2": "Account exists", "F3": "None", "F6": "Account exists", "F8": "5 wrong sign-ins made", "F9": "Customer signed in", "F11": "Owner has a business",
           "F12": "Customer signed in", "F14": "Already reviewed", "F20": "Customer signed in"}
def tcrow(idx, fid):
    r = TC[idx]
    m = re.match(r"^((?:(?:FR|BR|SEC)-\d+,? ?)+)(.*)$", r[1])
    rid, scen = (m.group(1).strip().rstrip(","), m.group(2).strip()) if m else ("", r[1])
    return [f"TC-{idx + 1:02d}", rid, f"{scen}: {r[2]}", r[3], r[4], r[5]]
pick1 = [0, 1, 2, 5, 7]; pick2 = [8, 10, 11, 13, 20]
for sl, pick, lab in ((S(12), pick1, "(1/2)"), (tc2, pick2, "(2/2)")):
    drop_body(sl); set_title(sl, f"Test Cases {lab}")
    table(sl, 24, 112, [52, 64, 190, 88, 200, 54], ["ID", "Req ID", "Scenario and input", "Expected", "Actual result", "Result"], [tcrow(i, None) for i in pick], size=15, hsize=15)

# ------------------------------------------------------------------ extra slides
diagram(arch, "architecture_conceptual.png", "System Architecture", "Conceptual architecture")
diagram(S(14), "activity_diagram.png", "Activity Diagram", "Activity diagram of the business verification workflow", caption="Business verification: four checks decide Verified, Pending review or Unverified.")
diagram(state, "state_machine.png", "State Machine Diagram", "State machine diagram of a business", caption="A business has a verification status and a visibility state, which are separate.")
diagram(S(15), "package_backend.png", "Package Diagram (Backend)", "Package diagram of the backend")
diagram(pk2, "package_flutter.png", "Package Diagram (Flutter App)", "Package diagram of the Flutter application")
diagram(S(16), "deployment_diagram.png", "Deployment Diagram", "Deployment diagram")

# decision tables
dec_v = [["Owner's email is verified", "Y", "Y", "N", "Y", "Y"], ["Profile is complete", "Y", "Y", "-", "N", "Y"], ["Storefront photo taken in the app", "Y", "Y", "-", "-", "N"], ["Record is clean (no open flag or report)", "Y", "N", "-", "-", "-"],
         ["Status becomes Verified", "X", "", "", "", ""], ["Status becomes Pending review", "", "X", "", "", ""], ["Stays Unverified; checklist lists what is missing", "", "", "X", "X", "X"]]
drop_body(S(17)); set_title(S(17), "Decision Table: Business Verification")
table(S(17), 36, 120, [288, 72, 72, 72, 72, 72], ["Condition or action", "R1", "R2", "R3", "R4", "R5"], dec_v, size=15, hsize=15, center_cols=(1, 2, 3, 4, 5))
add_text(S(17), 36, 440, 648, 50, ["Y: the condition holds; -: it does not matter; X: the action is taken."], size=13)
dec_r = [["User is signed in", "Y", "N", "Y", "Y", "Y", "Y"], ["Business is published", "Y", "-", "N", "Y", "Y", "Y"], ["User is not the owner", "Y", "-", "-", "N", "Y", "Y"], ["No earlier review of it by the user", "Y", "-", "-", "-", "N", "Y"],
         ["Rating is from 1 to 5", "Y", "-", "-", "-", "-", "N"], ["Review is stored, rating updated", "X", "", "", "", "", ""], ["Request is refused (401, 404, 403, 409 or 422)", "", "X", "X", "X", "X", "X"]]
drop_body(dt2); set_title(dt2, "Decision Table: Review Submission")
table(dt2, 36, 120, [258, 65, 65, 65, 65, 65, 65], ["Condition or action", "R1", "R2", "R3", "R4", "R5", "R6"], dec_r, size=15, hsize=15, center_cols=(1, 2, 3, 4, 5, 6))
add_text(dt2, 36, 440, 648, 50, ["Each rule is covered by an automated test that passed in the run of 5 December 2026."], size=13)

# pseudocode slides
def pseudo(slide, ttl, io, lines, size=14):
    drop_body(slide); set_title(slide, ttl)
    paras = [f"Input: {io[0]}", f"Output: {io[1]}"] + [f"{i + 1}:  " + "\u00A0" * 4 * lv + t for i, (lv, t) in enumerate(lines)]
    box = add_text(slide, 36, 116, 648, 372, paras, size=size, name="Pseudocode")
    box.line.color.rgb = RGBColor(0x59, 0x59, 0x59); box.line.width = Pt(1)
    box.text_frame.margin_left = box.text_frame.margin_right = Emu(10 * PT)
    for p in box.text_frame.paragraphs: p.space_after = Pt(2)
pseudo(ps1, "Pseudocode: Automatic Verification", ("business b with its owner", "verification status of b"), [
    (0, "if b is suspended or status(b) is not Unverified then return status(b)"),
    (0, "emailOK ← owner's email is verified"),
    (0, "profileOK ← category, description, address, map pin, phone, photo and hours present"),
    (0, "storefrontOK ← a storefront photo was taken in the app"),
    (0, "recordOK ← no open flag, open report or upheld report concerns b"),
    (0, "if emailOK and profileOK and storefrontOK and recordOK then"),
    (1, "status(b) ← Verified; write an audit-log entry; notify the owner"),
    (0, "else if emailOK and profileOK and storefrontOK then"),
    (1, "status(b) ← Pending review; write an audit-log entry; notify the owner"),
    (0, "return status(b)"),
], size=15)
pseudo(ps2, "Pseudocode: Search Ranking and Rating Score", ("query tokens T, filtered businesses B", "businesses ordered by relevance"), [
    (0, "for each business b in B do  score(b) ← 0"),
    (1, "if name(b) equals the query then score(b) ← score(b) + 100"),
    (1, "for each token t in T do"),
    (2, "name word starts with t: +60; else name contains t: +40"),
    (2, "category contains t: +30; service name: +20; tagline: +15"),
    (2, "address contains t: +10; description contains t: +8"),
    (0, "isNew(b) ← b is 30 days old or less"),
    (0, "sort B by (−score, not isNew, distance, −ratingScore, name)"),
    (0, "ratingScore: if n ≤ 0 then −1, else (3 × 3.5 + r × n) / (3 + n)"),
    (0, "example: 4.8 stars from 12 reviews gives (10.5 + 57.6) / 15 = 4.540"),
], size=15)

# thanks
th = S(18)

# ------------------------------------------------------------------ order, delete, renumber
order = [S(1), S(2), S(3), S(4), fr2, S(5), S(6), uc2, S(7), S(8), S(9), cls2, S(10), S(11), S(12), tc2, S(13), arch, S(14), state, S(15), pk2, S(16), S(17), dt2, ps1, ps2, th]
lst = prs.slides._sldIdLst
els = list(lst); by = {}
for el in els: by[prs.slides.get(int(el.get("id"))).slide_id] = el
keep = [by[sl.slide_id] for sl in order]
drop = [e for e in els if e not in keep]
for e in els: lst.remove(e)
for e in keep: lst.append(e)
for e in drop: prs.part.drop_rel(e.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"))
for n, sl in enumerate(prs.slides, 1):
    for fld in sl._element.iter("{%s}fld" % A):
        if fld.get("type") == "slidenum":
            t = fld.find("a:t", ns)
            if t is not None: t.text = str(n)
prs.save(OUT); print("saved", OUT, len(prs.slides))
