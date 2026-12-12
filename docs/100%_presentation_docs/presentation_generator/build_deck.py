import copy, json, re, sys
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from lxml import etree
from PIL import Image

SRC = sys.argv[1]; OUT = sys.argv[2]
DIAG = "D:/COMSATS/FYP/khojlo/docs/requirements/diagrams/"
THES = "D:/COMSATS/FYP/khojlo/docs/100%_presentation_docs/thesis_generator/thesis/"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
ns = {"a": A}
PT = 12700

prs = Presentation(SRC)
orig = list(prs.slides)          # 0-based originals
S = lambda n: orig[n - 1]

# ------------------------------------------------------------------ helpers
def dup(src):
    new = prs.slides.add_slide(src.slide_layout)
    for shp in list(new.shapes):
        shp._element.getparent().remove(shp._element)
    for el in src.shapes._spTree:
        if el.tag.endswith("}nvGrpSpPr") or el.tag.endswith("}grpSpPr"):
            continue
        new.shapes._spTree.append(copy.deepcopy(el))
    return new

def shp(slide, name=None, text_start=None):
    for s in slide.shapes:
        if name and s.name == name: return s
        if text_start and s.has_text_frame and s.text_frame.text.startswith(text_start): return s
    raise KeyError((name, text_start))

def remove(slide, *names, starts=()):
    for s in list(slide.shapes):
        if s.name in names or (s.has_text_frame and any(s.text_frame.text.startswith(t) for t in starts)):
            s._element.getparent().remove(s._element)

def set_text(shape, text, para=0):
    p = shape.text_frame.paragraphs[para]
    runs = p.runs
    runs[0].text = text
    for r in runs[1:]: r._r.getparent().remove(r._r)

def set_paras(shape, items):
    """Replace the paragraphs of a text box with items, cloning the first paragraph's formatting."""
    txb = shape.text_frame._txBody
    ps = txb.findall("a:p", ns)
    proto = ps[0]
    for p in ps[1:]: txb.remove(p)
    for i, t in enumerate(items):
        p = proto if i == 0 else copy.deepcopy(proto)
        if i > 0: txb.append(p)
        rs = p.findall("a:r", ns)
        rs[0].find("a:t", ns).text = t
        for r in rs[1:]: p.remove(r)

def label(slide, text):
    set_text(shp(slide, "Slide label"), text)

def fit(slide, path, x, y, w, h, name, alt, crop=None):
    im = Image.open(path).convert("RGB")
    if crop: im = im.crop(crop)
    from PIL import ImageChops
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bb = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    if bb:
        m = 14
        im = im.crop((max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m)))
    tmp = "C:/Users/sayya/AppData/Local/Temp/claude/s/874077340348/scratchpad/ppt/img_" + re.sub(r"\W", "_", name + alt)[:40] + ".png"
    im.save(tmp); path = tmp
    iw, ih = im.size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    pic = slide.shapes.add_picture(path, Emu(int((x + (w - pw) / 2) * PT)), Emu(int((y + (h - ph) / 2) * PT)), Emu(int(pw * PT)), Emu(int(ph * PT)))
    pic.name = name
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic

def diagram_slide(slide, png, cat, alt, crop=None, title=None, area=(30, 94, 900, 404), side=None):
    if side:
        area = (30, 94, 610, 404)
        card(slide, 656, 100, 268, 392, side[0], side[1], hsz=15, bsz=13)
    remove(slide, "Diagram area", starts=("Insert your", "Guideline"))
    for s in list(slide.shapes):
        if s.name.startswith("Text 3") or s.name == "Text 3": pass
    if title: set_text(shp(slide, "Text 0"), title)
    if cat: set_text(shp(slide, "Model category"), cat)
    fit(slide, DIAG + png if not png.startswith("C:") else png, *area, name="Diagram", alt=alt, crop=crop)

# ---- tables
def cell_runs(tc, text, sz, bold=False, color="tx1", italic=False):
    tx = tc.find("a:txBody", ns)
    for p in tx.findall("a:p", ns): tx.remove(p)
    for line in str(text).split("\n"):
        p = etree.SubElement(tx, "{%s}p" % A)
        ppr = etree.SubElement(p, "{%s}pPr" % A, indent="0", marL="0"); etree.SubElement(ppr, "{%s}buNone" % A)
        r = etree.SubElement(p, "{%s}r" % A)
        rpr = etree.SubElement(r, "{%s}rPr" % A, lang="en-US", sz=str(sz), dirty="0")
        if bold: rpr.set("b", "1")
        if italic: rpr.set("i", "1")
        sf = etree.SubElement(rpr, "{%s}solidFill" % A); etree.SubElement(sf, "{%s}schemeClr" % A, val=color)
        for tag, cs in (("latin", "0"), ("ea", "-122"), ("cs", "-120")):
            etree.SubElement(rpr, "{%s}%s" % (A, tag), typeface="Times New Roman")
        t = etree.SubElement(r, "{%s}t" % A); t.text = line

def set_table(slide, widths, header, rows, body_sz=1100, hdr_sz=1200, min_h=28, name="Table"):
    gf = [s for s in slide.shapes if s.shape_type == 19][0]
    tbl = gf.table._tbl
    trs = tbl.findall("a:tr", ns)
    hdr, proto = trs[0], copy.deepcopy(trs[2])
    for tr in trs[1:]: tbl.remove(tr)
    grid = tbl.find("a:tblGrid", ns)
    for g in list(grid): grid.remove(g)
    for w in widths: etree.SubElement(grid, "{%s}gridCol" % A, w=str(int(w * PT)))
    # header: rebuild cells from first header cell
    hcells = hdr.findall("a:tc", ns)
    hproto = copy.deepcopy(hcells[0])
    for c in hcells: hdr.remove(c)
    for h in header:
        c = copy.deepcopy(hproto); cell_runs(c, h, hdr_sz, bold=True, color="bg1"); hdr.append(c)
    hdr.set("h", str(int(30 * PT)))
    cproto = proto.findall("a:tc", ns)[1]
    for r in rows:
        tr = copy.deepcopy(proto)
        for c in tr.findall("a:tc", ns): tr.remove(c)
        for t in r:
            c = copy.deepcopy(cproto); cell_runs(c, t, body_sz); tr.append(c)
        tr.set("h", str(int(min_h * PT)))
        tbl.append(tr)
    gf.name = name
    gf.width = Emu(int(sum(widths) * PT))
    gf.height = Emu(int((30 + min_h * len(rows)) * PT))
    return gf

def strip(t): return re.sub(r"\*\*", "", t)

# ------------------------------------------------------------------ data from the thesis sources
def js_rows(fn, pattern):
    out = []
    for line in open(THES + fn, encoding="utf-8"):
        s = line.strip()
        if re.match(pattern, s):
            out.append(json.loads(s.rstrip(",")))
    return out
FR = {r[0]: r for r in js_rows("ch2.js", r'^\["FR-\d+"')}
NFR = js_rows("ch2.js", r'^\["(USE|PER|REL|SEC|SCA)-\d+"')
TC = js_rows("ch5.js", r'^\["F\d+b?",')

# ------------------------------------------------------------------ slides
cl_b_base = dup(S(15)); pk2_base = dup(S(20)); ts_base = dup(S(4))
# 1 title
s1 = S(1)
set_text(shp(s1, text_start="Project Title"), "Khojlo: Local Business Discovery Platform")
names = shp(s1, text_start="Student Name 1")
tx = names.text_frame._txBody
ps = tx.findall("a:p", ns)
students = ["Kazim Shaukat (CIIT/SP23-BSE-024/ATD)", "Sayyam Tahir (CIIT/SP23-BSE-014/ATD)", "Nouman Khan (CIIT/SP23-BSE-012/ATD)"]
for p, t in zip(ps[:3], students): p.findall("a:r", ns)[0].find("a:t", ns).text = t
sup = ps[3].findall("a:r", ns); sup[1].find("a:t", ns).text = "Muhammad Tariq Baloch"
tx.remove(ps[4])

# 2 agenda: card 04
a4 = shp(S(2), "TextBox 40")
set_text(a4, "Class  •  Data Model (Relational)  •  Component  •  Deployment  •  Package", para=1)

# 4 introduction
intro = S(4)
set_paras(shp(intro, "Text 3"), ["New and small local businesses stay hidden because search ranks by popularity and review count.", "Fake reviews, scams and unverified listings are hard for customers to spot."])
set_paras(shp(intro, "Text 6"), ["Khojlo shows new businesses first, with search, filters, comparison, maps, real-time chat and automatic verification.", "Customers, business owners and administrators use a Flutter app on a FastAPI and PostgreSQL backend."])
set_paras(shp(intro, "Text 9"), ["Give new and value-driven local businesses a fair chance to be found, and give customers a trustworthy way to choose."])
remove(intro, "Guideline")

# 5 scope
sc = S(5)
set_paras(shp(sc, "Text 3"), ["Authentication, profiles and favourites", "Business registration, offers and analytics", "Discovery feed, search, filters and comparison", "Reviews and ratings", "Maps and location (OpenStreetMap)", "Real-time chat and push notifications", "Admin, verification and moderation", "AI chatbot (RAG) and recommendations"])
set_paras(shp(sc, "Text 6"), ["Online ordering, payments and delivery", "iOS push notifications", "Offline mode", "Chatbot answers outside the stored platform data", "Limits: free OpenStreetMap-based services have usage limits; automatic flags are rule-based and an administrator decides each one"])
remove(sc, "Guideline")

# 14 section list
sec4 = shp(S(14), "Section contents")
set_paras(sec4, ["Class Diagram", "Data Model Diagram (Relational)", "Component Diagram", "Deployment Diagram", "Package Diagram"])

# ---------------- functional requirements
fr_groups = [
    ("Module 1: Authentication and Profile (1/2)", ["FR-1", "FR-2", "FR-16", "FR-17"]),
    ("Module 1: Authentication and Profile (2/2)", ["FR-7", "FR-31", "FR-32"]),
    ("Module 2: Business Registration and Management", ["FR-8", "FR-9", "FR-10", "FR-20"]),
    ("Module 3: Discovery Feed", ["FR-11", "FR-21"]),
    ("Module 4: Search, Filtering and Comparison", ["FR-3", "FR-4", "FR-18"]),
    ("Modules 5 and 6: Reviews, Ratings and Maps", ["FR-5", "FR-6", "FR-19", "FR-12"]),
    ("Module 9: Chat and Messaging", ["FR-23", "FR-24", "FR-25", "FR-28"]),
    ("Modules 7 and 10: AI Chatbot and Recommendations", ["FR-13", "FR-22"]),
    ("Module 8: Admin and Moderation (1/2)", ["FR-14", "FR-15", "FR-26"]),
    ("Module 8: Admin and Moderation (2/2)", ["FR-27", "FR-29", "FR-30"]),
]
def fr_row(k):
    r = FR[k]
    return [k.replace("FR-", "FR-"), strip(r[1]), r[2], r[3]]
fr_slides = []
for i, (lab, ids) in enumerate(fr_groups):
    sl = S(7) if i == 0 else dup(S(7))
    fr_slides.append(sl)
for sl, (lab, ids) in zip(fr_slides, fr_groups):
    set_table(sl, [54, 520, 90, 224], ["ID", "Functional requirement", "Use case", "Business rule"], [fr_row(k) for k in ids], body_sz=1400, min_h=56)
    label(sl, lab); remove(sl, "Guideline")

# ---------------- non-functional requirements
cats = [("USE", "Usability", None), ("PER", "Performance", None), ("REL", "Reliability", None), ("SEC", "Security (1/2)", slice(0, 5)), ("SEC", "Security (2/2)", slice(5, None)), ("SCA", "Scalability", None)]
nfr_slides = []
for i, (pref, lab, sl_) in enumerate(cats):
    sl = S(8) if i == 0 else dup(S(8))
    rows = [r for r in NFR if r[0].startswith(pref)]
    if sl_: rows = rows[sl_]
    set_table(sl, [70, 110, 708], ["ID", "Category", "Measurable requirement"], [[r[0].replace("-", "-"), r[1], strip(r[2])] for r in rows], body_sz=1500, min_h=46)
    label(sl, lab); remove(sl, "Guideline")
    nfr_slides.append(sl)

# ---------------- behavioural diagrams
uc = S(10)
remove(uc, "Diagram area", starts=("Insert your", "Guideline"))
uc_img = fit(uc, DIAG + "use_case.png", 36, 98, 250, 398, "Use case diagram", "Use case diagram of Khojlo", crop=(0, 120, 2750, 4400))
def card(slide, x, y, w, h, head, body, hsz=14, bsz=12):
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(x * PT), Emu(y * PT), Emu(w * PT), Emu(h * PT))
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xF2, 0xF2, 0xF2); box.line.fill.background(); box.shadow.inherit = False
    box.name = "Card " + head
    tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Emu(10 * PT); tf.margin_top = Emu(6 * PT); tf.margin_bottom = Emu(4 * PT)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
    r = p.add_run(); r.text = head; r.font.size = Pt(hsz); r.font.bold = True; r.font.name = "Times New Roman"; r.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
    for b_ in ([body] if isinstance(body, str) else body):
        p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.LEFT; p2.space_before = Pt(5)
        r2 = p2.add_run(); r2.text = b_; r2.font.size = Pt(bsz); r2.font.name = "Times New Roman"; r2.font.color.rgb = RGBColor(0x26, 0x26, 0x26)
    return box
cx = 310
card(uc, cx, 100, 614, 78, "Customer", "Browses the feed, searches, filters and compares businesses, reads and writes reviews, saves favourites, messages a business, uses the AI chatbot, views the map and gets notifications.")
card(uc, cx, 186, 614, 78, "Business Owner", "Registers a business and sets its map location, manages the profile, offers and campaigns, replies to reviews and messages, and views analytics.")
card(uc, cx, 272, 614, 62, "Administrator", "Verifies businesses, manages content and users, and monitors the system.")
card(uc, cx, 342, 614, 78, "Supporting systems", "AI model API (Claude), OpenStreetMap, Firebase Cloud Messaging, email service (SMTP) and Google Sign-In. Dashed arrows show the include and extend relationships.")
card(uc, cx, 428, 614, 60, "31 use cases", "The full-size diagram and the detailed descriptions are in Chapter 2 of the thesis.", bsz=12)

seq = S(11); diagram_slide(seq, "sequence_write_review.png", "Behavioural model: Submit Review and Rating (UC-9)", "Sequence diagram of Submit Review and Rating", side=("Submit Review and Rating", ["The customer submits a 1 to 5 star rating with an optional comment and photos.", "The server checks the owner rule, the one-review-per-business rule and the rating range.", "The review is stored, the average rating is recalculated and the owner is notified."]))
act = S(12); diagram_slide(act, "activity_diagram.png", "Functional model: business verification", "Activity diagram of the business verification workflow", side=("Business verification", ["Four checks: owner email, complete profile, storefront photo taken in the app, and a clean record.", "All four pass: the business is Verified automatically and the owner is notified.", "Only the record check fails: the business goes to an administrator as Pending review."]))
sta = S(13); diagram_slide(sta, "state_machine.png", "Behavioural model: a business", "State machine diagram of a business", side=("Two regions", ["Verification: Unverified, Pending review, Needs info, Verified and Rejected.", "Visibility: Published and Suspended; suspension is separate from verification.", "Changing the business name removes the storefront photo and clears the badge."]))

# ---------------- structural diagrams
cl_a = S(15); diagram_slide(cl_a, "class_diagram_a.png", "Class-based model (part A)", "Class diagram part A", title="Class Diagram (1/2)", side=("Domain classes", ["An abstract User class with Customer, BusinessOwner and Administrator.", "A business profile is composed of services, opening hours, offers, campaigns and media.", "Customers write reviews and keep saved lists; categories classify businesses."]))
cl_b = cl_b_base; diagram_slide(cl_b, "class_diagram_b.png", "Class-based model (part B)", "Class diagram part B", title="Class Diagram (2/2)", side=("Supporting classes", ["Chat, notifications, moderation, activity and the AI classes.", "A conversation is composed of messages, each with a sender and a receiver.", "Grey boxes repeat a class from part A; dashed boxes are the AI classes (Modules 7 and 10)."]))
erd = S(16); diagram_slide(erd, "erd_core.png", "Relational data model: 13 core tables of 28", "Entity relationship diagram", title="Data Model Diagram (Relational)", side=("PostgreSQL schema", ["28 tables in total; the 13 core tables are shown.", "USER owns BUSINESS; reviews, offers, services, opening hours and saved lists belong to a business or a user.", "A CONVERSATION holds MESSAGEs; the receiver is the other participant of the conversation."]))
comp = S(18); diagram_slide(comp, "component_diagram.png", "Architecture model", "Component diagram")
dep = S(19); diagram_slide(dep, "deployment_diagram.png", "Architecture model", "Deployment diagram")
pk1 = S(20); diagram_slide(pk1, "package_backend.png", "Architecture model: backend", "Package diagram of the backend", title="Package Diagram (Backend)", side=("Backend packages", ["api: FastAPI routers. services: business rules such as verification, moderation, search, reviews and chat.", "models, schemas and core support them; jobs and db sit at the bottom.", "Dependencies run downwards, with no cycles between packages."]))
pk2 = pk2_base; diagram_slide(pk2, "package_flutter.png", "Architecture model: Flutter app", "Package diagram of the Flutter application", title="Package Diagram (Flutter App)", side=("Flutter packages", ["An app shell, one package per feature, and shared core packages.", "Features depend on the core packages and on a few other features.", "The only upward dependency is from notifications to the router, which opens the right screen when a push is tapped."]))

# ---------------- test cases
precond = {"F1": "Email not registered", "F2": "Account with this email exists", "F3": "None", "F4": "None", "F5": "Account exists", "F6": "Account exists", "F7": "No account with this email",
           "F8": "Account exists; 5 wrong sign-ins made", "F9": "Signed in as a customer", "F10": "Signed in as a business owner", "F11": "Owner has a published business",
           "F12": "Customer signed in; business published", "F13": "Customer signed in; business published", "F14": "Customer has already reviewed the business",
           "F15": "Not signed in", "F16": "Published businesses exist", "F17": "Published businesses exist", "F18": "Customer signed in; business published",
           "F18b": "Conversation is open", "F19": "Owner signed in", "F20": "Customer signed in"}
tcs = []
for i, r in enumerate(TC):
    fid, reqs, inp, exp, act_, res = r
    m = re.match(r"^((?:(?:FR|BR|SEC)-\d+,? ?)+)(.*)$", reqs)
    rid, scen = (m.group(1).strip().rstrip(","), m.group(2).strip()) if m else ("", reqs)
    tcs.append([f"TC-{i + 1:02d}", rid, scen, precond[fid], inp, exp, act_, res])
chunks = [tcs[0:6], tcs[6:11], tcs[11:16], tcs[16:]]
tc_slides = []
for i, ch in enumerate(chunks):
    sl = S(22) if i == 0 else dup(S(22))
    set_table(sl, [52, 64, 100, 118, 160, 110, 220, 64], ["Test Case ID", "Req ID", "Test Scenario", "Preconditions", "Test Steps & Input Data", "Expected Result", "Actual Result", "Status"], ch, body_sz=1100, hdr_sz=1000, min_h=52)
    label(sl, f"Test cases ({i + 1}/{len(chunks)})"); remove(sl, "Guideline")
    tc_slides.append(sl)

# test summary (3 cards, from the introduction slide layout)
ts = ts_base
set_text(shp(ts, "Text 0"), "Testing Summary")
for nm, t in (("Text 2", "Automated Tests"), ("Text 5", "Functional Tests"), ("Text 8", "Rules and Integration")):
    set_text(shp(ts, nm), t)
set_paras(shp(ts, "Text 3"), ["Backend (pytest): 341 tests passed", "Flutter app (flutter test): 148 tests passed", "Run on 5 December 2026"])
set_paras(shp(ts, "Text 6"), ["12 unit tests (ranking score, moderation rules, bcrypt): all passed", "20 functional cases (accounts, roles, reviews, search, chat): all passed"])
set_paras(shp(ts, "Text 9"), ["2 decision tables (verification, review submission) mapped to automated tests", "7 integration scenarios, for example review, rating and notification"])
remove(ts, "Guideline")

# ---------------- appendices
gantt = S(24)
for s in list(gantt.shapes):
    if s.shape_type == 19: s._element.getparent().remove(s._element)
remove(gantt, "Guideline")
fit(gantt, DIAG + "gantt_chart.png", 30, 94, 610, 404, "Gantt chart", "Agile Scrum development plan (Gantt chart)")
card(gantt, 656, 100, 268, 392, "Agile Scrum plan", ["16 sprints, S0 to S15, from 6 May to 14 December 2026.", "Increment 0: requirements and SRS (10%). Increment 1: design and core MVP (30%).", "Increment 2: core features (60%). Increment 3: AI modules, testing and release (100%)."], hsz=15, bsz=13)
archs = S(25); diagram_slide(archs, "architecture_conceptual.png", "Architecture", "Conceptual system architecture", side=("Three tiers", ["Flutter mobile app, FastAPI backend (REST and WebSocket) and PostgreSQL on Supabase.", "External services: Claude API, Photon, Nominatim, OpenRouteService, Firebase Cloud Messaging, Google Sign-In and SMTP.", "Map tiles come from OpenFreeMap straight to the phone."]))

# ------------------------------------------------------------------ order, delete, renumber
order = [S(1), S(2), S(3), intro, sc, S(6), *fr_slides, *nfr_slides, S(9), uc, seq, act, sta, S(14), cl_a, cl_b, erd, comp, dep, pk1, pk2, S(21), ts, *tc_slides, S(23), gantt, archs, S(26)]
lst = prs.slides._sldIdLst
ids = {sl.slide_id: el for el, sl in zip(list(lst), prs.slides)}
all_els = list(lst)
by_slide = {}
for el in all_els:
    by_slide[prs.slides.get(int(el.get("id"))).slide_id] = el
keep = [by_slide[sl.slide_id] for sl in order]
drop = [el for el in all_els if el not in keep]
for el in all_els: lst.remove(el)
for el in keep: lst.append(el)
for el in drop:
    prs.part.drop_rel(el.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"))
for n, sl in enumerate(prs.slides, 1):
    for fld in sl._element.iter("{%s}fld" % A):
        if fld.get("type") == "slidenum":
            t = fld.find("a:t", ns)
            if t is not None: t.text = str(n)
prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
