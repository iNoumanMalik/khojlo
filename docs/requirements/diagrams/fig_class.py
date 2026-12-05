"""Figures: UML class diagrams of Khojlo (part A: business core, part B: engagement, trust and AI)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)
LH = 16


class Cls:
    def __init__(self, s, x, y, w, name, attrs=(), ops=(), fill="#fff", stereo=None, dash=None, abstract=False):
        self.s, self.x, self.y, self.w = s, x, y, w
        self.h = 30 + (14 if stereo else 0) + (len(attrs) * LH + 10 if attrs else 8) + (len(ops) * LH + 10 if ops else 0)
        s.rect(x, y, w, self.h, fill=fill, rx=2, sw=1.5, dash=dash)
        ty = y + 21
        if stereo:
            s.text(x + w / 2, ty, f"«{stereo}»", size=10.5, fill=GREY)
            ty += 14
        s.text(x + w / 2, ty, name, size=13.5, weight="bold", italic=abstract)
        ly = ty + 9
        s.line(x, ly, x + w, ly, sw=1.2)
        yy = ly + 16
        for a in attrs:
            s.text(x + 8, yy, a, size=11.5, anchor="start")
            yy += LH
        if ops:
            ly2 = yy - 11
            s.line(x, ly2, x + w, ly2, sw=1.2)
            yy = ly2 + 15
            for o in ops:
                s.text(x + 8, yy, o, size=11.5, anchor="start")
                yy += LH

    # anchor points
    def L(self, f=0.5): return (self.x, self.y + self.h * f)
    def R(self, f=0.5): return (self.x + self.w, self.y + self.h * f)
    def T(self, f=0.5): return (self.x + self.w * f, self.y)
    def B(self, f=0.5): return (self.x + self.w * f, self.y + self.h)


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1
    return dx / d, dy / d


SHOW_MULT = False   # the supervisor asked for no cardinality labels; set True to restore them


def link(s, pts, m1=None, m2=None, name=None, kind="assoc", name_at=None, dash=None, m1_side=1, m2_side=1):
    """kind: assoc | comp (diamond at pts[0]) | aggr (hollow diamond at pts[0]) | gen (triangle at pts[-1]) | dep (dashed open arrow at end)"""
    start = end = None
    if kind == "comp":
        start = "dia"
    elif kind == "aggr":
        start = "hdia"
    elif kind == "gen":
        end = "tri"
    elif kind == "dep":
        end = "open"
        dash = "6 4"
    s.poly(pts, start=start, end=end, dash=dash)
    # multiplicity labels
    if m1 and SHOW_MULT:
        ux, uy = _unit(pts[0], pts[1])
        off = 24 if kind in ("comp", "aggr") else 14
        px, py = pts[0][0] + ux * off + (-uy) * 11 * m1_side, pts[0][1] + uy * off + ux * 11 * m1_side
        s.text(px, py + 4, m1, size=11.5, halo=True, fill=INK)
    if m2 and SHOW_MULT:
        ux, uy = _unit(pts[-1], pts[-2])
        px, py = pts[-1][0] + ux * 14 + (-uy) * 11 * m2_side, pts[-1][1] + uy * 14 + ux * 11 * m2_side
        s.text(px, py + 4, m2, size=11.5, halo=True, fill=INK)
    if name:
        if name_at is None:
            a, b = pts[len(pts) // 2 - 1], pts[len(pts) // 2]
            name_at = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 7)
        s.text(name_at[0], name_at[1], name, size=11.5, italic=True, halo=True, fill=GREY)


# ----------------------------------------------------------------------------------------------------------
def part_a():
    s = Svg(2150, 1340, "Class diagram (part A): users, businesses, offers, reviews and saved lists",
            "Visibility: − private attribute, + public operation. Association names are shown in italics")

    user = Cls(s, 880, 100, 330, "User", ["− id : int", "− email : string", "− fullName : string", "− role : UserRole", "− interests : string[]", "− isBanned : boolean"],
               ["+ register()", "+ login()", "+ updateProfile()", "+ deleteAccount()"], fill=BLUE, abstract=True)
    cust = Cls(s, 330, 470, 330, "Customer", [], ["+ discoverNearby(lat, lon) : Business[]", "+ search(query, filters) : Business[]", "+ saveBusiness(list, business)", "+ compare(businesses)", "+ writeReview(business, rating)"], fill=BLUE)
    owner = Cls(s, 880, 470, 330, "BusinessOwner", [], ["+ registerBusiness()", "+ publishOffer() / publishCampaign()", "+ replyToReview(review, text)", "+ takeStorefrontPhoto()"], fill=BLUE)
    admin = Cls(s, 1430, 470, 330, "Administrator", [], ["+ decideVerification(business, decision)", "+ suspendBusiness(reason)", "+ hideReview(review)"], fill=BLUE)
    # generalisation: one hollow triangle at User, plain lines to the three subclasses
    by = 400
    s.poly([(user.B()[0], by), (user.B()[0], user.B()[1])], end="tri")
    s.poly([(cust.T()[0], by), (admin.T()[0], by)])
    for c in (cust, owner, admin):
        s.poly([(c.T()[0], by), c.T()])

    biz = Cls(s, 770, 700, 550, "BusinessProfile",
              ["− id : int", "− name : string", "− tagline : string", "− description : string", "− address : string", "− latitude, longitude : float", "− priceLevel : string",
               "− rating : float", "− reviewCount : int", "− verificationStatus : VerificationStatus", "− isPublished : boolean", "− viewCount : int"],
              ["+ isOpenNow() : boolean", "+ distanceKm(lat, lon) : float", "+ recordView()", "+ refreshVerification()", "+ isSavedBy(user) : boolean"], fill=GREEN)
    cat = Cls(s, 1560, 760, 300, "Category", ["− id : int", "− slug : string", "− name : string", "− groupName : string"], [], fill=GREEN)
    review = Cls(s, 150, 760, 380, "Review", ["− rating : int  (1..5)", "− comment : string", "− ownerReply : string", "− helpfulCount : int", "− createdAt : datetime", "− isApproved : boolean"],
                 ["+ edit(rating, comment)", "+ delete()", "+ markHelpful(user)"], fill=GREEN)
    saved = Cls(s, 150, 1090, 300, "SavedList", ["− id : int", "− name : string"], ["+ add(business)", "+ remove(business)"], fill=GREEN)
    svc = Cls(s, 560, 1100, 250, "Service", ["− name : string", "− price : string"], [], fill=GREEN)
    hours = Cls(s, 860, 1100, 270, "OpeningHours", ["− dayOfWeek : int", "− opens, closes : time", "− isClosed : boolean"], ["+ isOpenAt(time) : boolean"], fill=GREEN)
    offer = Cls(s, 1180, 1100, 280, "Offer", ["− title : string", "− dealType : DealType", "− dealValue : float", "− startDate, endDate : date", "− isActive : boolean"], ["+ isLive() : boolean"], fill=GREEN)
    camp = Cls(s, 1560, 1100, 300, "Campaign", ["− name : string", "− message : string", "− startDate, endDate : date", "− isPublished : boolean"], ["+ isVisible() : boolean"], fill=GREEN)
    media = Cls(s, 1900, 700, 220, "Media", ["− key : string", "− contentType : string", "− width, height : int"], [], fill=AMBER)

    link(s, [owner.B(), (owner.B()[0], biz.T()[1])], "1", "0..*", "owns", name_at=(owner.B()[0] + 30, 640))
    link(s, [admin.B(0.5), (admin.B(0.5)[0], 660), (1180, 660), (1180, biz.T()[1])], "0..1", "0..*", "verifies", name_at=(1470, 650))
    link(s, [(cust.B(0.25)[0], cust.B()[1]), (cust.B(0.25)[0], review.T()[1])], "1", "0..*", "writes", name_at=(cust.B(0.25)[0] + 28, 700))
    link(s, [review.R(0.25), biz.L(0.18)], "0..*", "1", "about")
    link(s, [cust.L(0.6), (110, cust.L(0.6)[1]), (110, saved.T()[1] + 20), (150, saved.T()[1] + 20)], "1", "0..*", "keeps", name_at=(65, 800))
    link(s, [saved.T(0.9), (saved.T(0.9)[0], 985), biz.L(0.885)], "0..*", "0..*", None, kind="aggr")
    s.text(560, 975, "contains", size=11.5, italic=True, fill=GREY, halo=True)
    link(s, [cat.L(0.4), biz.R(0.38)], "0..1", "0..*", "classifies")
    by2 = 1060
    for part, bx in ((svc, 0.12), (hours, 0.50), (offer, 0.88)):
        x0 = biz.x + biz.w * bx
        px = part.x + part.w / 2
        link(s, [(x0, biz.B()[1]), (x0, by2), (px, by2), (px, part.T()[1])], None, "0..7" if part is hours else "0..*", kind="comp")
    link(s, [biz.R(0.8), (1500, biz.R(0.8)[1]), (1500, 1062), (1710, 1062), (1710, camp.T()[1])], None, "0..*", kind="comp")
    link(s, [camp.L(0.5), offer.R(0.5)], "0..*", "0..*", "features")
    link(s, [biz.R(0.1), media.L(0.2)], None, "0..*", "photos", kind="comp")
    s.text(30, 1320, "Customer, BusinessOwner and Administrator are the three values of User.role (single users table). A review may also carry up to 3 photos (Media). Derived from the SQLAlchemy models.", size=12, fill=GREY, anchor="start")
    return s


def frame(s, x, y, w, h, title):
    s.rect(x, y, w, h, fill=TIER, sw=1.2, rx=10, dash="7 5")
    s.text(x + 16, y + 24, title, size=13, weight="bold", fill=GREY, anchor="start")


def part_b():
    s = Svg(2000, 1345, "Class diagram (part B): chat, notifications, moderation, activity and AI classes",
            "Grey boxes only repeat a class from part A; dashed boxes are the AI classes (Modules 7 and 10) and add no new tables")
    STUB = "#E4E4E4"

    frame(s, 30, 90, 1000, 520, "Chat")
    cust = Cls(s, 60, 200, 200, "Customer", [], [], fill=STUB)
    conv = Cls(s, 400, 150, 300, "Conversation", ["− id : int", "− lastMessageAt : datetime", "− blockedBy : string", "− closedAt : datetime"], ["+ send(body, sender)", "+ markRead(user)", "+ block(side)"], fill=GREEN)
    biz1 = Cls(s, 800, 200, 200, "BusinessProfile", [], [], fill=STUB)
    msg = Cls(s, 400, 400, 300, "Message", ["− id : int", "− body : string", "− fromBusiness : boolean", "− createdAt : datetime", "− senderId : int", "− receiverId : int"], [], fill=GREEN)
    usr1 = Cls(s, 800, 435, 200, "User", [], [], fill=STUB)
    link(s, [(260, 219), (400, 219)], "1", "0..*", "starts")
    link(s, [(700, 219), (800, 219)], "0..*", "1", "about")
    link(s, [conv.B(0.5), msg.T(0.5)], "1", "0..*", "contains", kind="comp", name_at=(570, 365))
    link(s, [(700, 454), (800, 454)], "0..*", "1", "sent by")

    frame(s, 1070, 90, 900, 520, "Notifications")
    usr2 = Cls(s, 1110, 170, 200, "User", [], [], fill=STUB)
    notif = Cls(s, 1480, 150, 300, "Notification", ["− kind : NotificationKind", "− title, body : string", "− route : string", "− readAt : datetime"], ["+ markRead()"], fill=GREEN)
    dev = Cls(s, 1480, 360, 300, "DeviceToken", ["− token : string", "− platform : DevicePlatform", "− lastSeenAt : datetime"], [], fill=GREEN)
    link(s, [(1310, 189), (1480, 189)], "1", "0..*", "receives")
    link(s, [(1210, 208), (1210, 404), (1480, 404)], "1", "0..*", "registers", name_at=(1345, 396))

    frame(s, 30, 650, 1940, 340, "Moderation")
    cust2 = Cls(s, 60, 760, 200, "Customer", [], [], fill=STUB)
    rep = Cls(s, 380, 720, 320, "BusinessReport", ["− reason : BusinessReportReason", "− note : string", "− status : ReportStatus"], ["+ resolve(admin)"], fill=ROSE)
    biz2 = Cls(s, 800, 760, 220, "BusinessProfile", [], [], fill=STUB)
    flag = Cls(s, 1130, 720, 330, "ModerationFlag", ["− rule : string", "− label : FlagLabel", "− targetType, targetId", "− status : FlagStatus"], ["+ resolve(admin, status)"], fill=ROSE)
    adm = Cls(s, 1580, 760, 220, "Administrator", [], [], fill=STUB)
    act = Cls(s, 1580, 880, 330, "ModerationAction", ["− action : ActionKind", "− targetType, targetId", "− note : string"], [], fill=ROSE)
    link(s, [(260, 779), (380, 779)], "1", "0..*", "files")
    link(s, [(700, 779), (800, 779)], "0..*", "1", "about")
    link(s, [(1130, 779), (1020, 779)], "0..*", "0..1", "concerns", name_at=(1075, 768))
    link(s, [(1460, 779), (1580, 779)], "0..*", "0..1", "resolved by", name_at=(1520, 768))
    link(s, [(1690, adm.B()[1]), (1690, act.T()[1])], "0..1", "0..*", "performs", name_at=(1730, 855))

    frame(s, 30, 1030, 1940, 260, "Activity and AI classes")
    sq = Cls(s, 60, 1100, 300, "SearchQuery", ["− query : string", "− filters : map", "− resultCount : int"], [], fill=AMBER)
    view = Cls(s, 420, 1100, 300, "BusinessView", ["− businessId : int", "− viewerId : int  [0..1]"], [], fill=AMBER)
    rec = Cls(s, 800, 1100, 380, "Recommender", [], ["+ recommend(user, k) : BusinessProfile[]", "+ score(user, business) : float"], fill=PURPLE, stereo="Module 10", dash="6 4")
    rag = Cls(s, 1290, 1100, 340, "RagChatbot", [], ["+ answer(question, user) : Answer", "+ retrieve(question) : Snippet[]"], fill=PURPLE, stereo="Module 7", dash="6 4")
    biz3 = Cls(s, 1730, 1130, 220, "BusinessProfile", [], [], fill=STUB)
    link(s, [(800, 1150), (720, 1150)], None, None, "reads", kind="dep", name_at=(760, 1140))
    link(s, [(rec.B(0.12)[0], rec.B()[1]), (rec.B(0.12)[0], 1255), (210, 1255), (210, sq.B()[1])], None, None, "reads", kind="dep", name_at=(500, 1247))
    link(s, [(1630, 1149), (1730, 1149)], None, None, "retrieves", kind="dep", name_at=(1680, 1138))
    s.text(990, 1322, "Recommender also reads User.interests and saved businesses; RagChatbot retrieves published business data with full-text search.", size=12, fill=GREY)
    return s


if __name__ == "__main__":
    part_a().save(os.path.join(HERE, "class_diagram_a.svg"))
    part_b().save(os.path.join(HERE, "class_diagram_b.svg"))
    print("ok")
