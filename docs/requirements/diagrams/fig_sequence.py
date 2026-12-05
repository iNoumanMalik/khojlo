"""Figures: system sequence diagram (SSD) and class-level design sequence diagram for UC-7 'Write a review'."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


class Seq:
    def __init__(self, w, h, title, subtitle, xs, top=110):
        self.s = Svg(w, h, title, subtitle)
        self.xs = xs
        self.top = top
        self.y = top + 90
        self.bottom = h - 60
        self.acts = []

    def head(self, key, label, kind="class", fill="#fff", sub=None):
        s, x = self.s, self.xs[key]
        if kind == "actor":
            s.actor(x, self.top + 30, label)
            return
        w = max(110, len(label) * 8.2 + 26)
        s.rect(x - w / 2, self.top, w, 46 if not sub else 60, fill=fill, rx=4, sw=1.5)
        s.text(x, self.top + 28, label, size=13, weight="bold")
        if sub:
            s.text(x, self.top + 50, sub, size=10.5, fill=GREY)

    def lifelines(self):
        pass

    def finish(self, path):
        bottom = self.y + 10
        lines = [f'<path d="M{x} {self.top + 62} V{bottom}" fill="none" stroke="#7A828A" stroke-width="1.2" stroke-dasharray="7 5"/>' for x in self.xs.values()]
        self.s.parts[0:0] = lines
        self.s.h = bottom + 40
        self.s.save(path)

    def msg(self, a, b, label, ret=False, dy=38, num=None):
        s, xa, xb, y = self.s, self.xs[a], self.xs[b], self.y
        if a == b:
            s.poly([(xa, y), (xa + 54, y), (xa + 54, y + 24), (xa + 2, y + 24)], end="filled" if not ret else "open", dash="6 4" if ret else None)
            s.text(xa + 62, y + 10, label, size=12, anchor="start", halo=True)
            self.y += 46
            return y
        d = 1 if xb > xa else -1
        s.line(xa + 5 * d, y, xb - 5 * d, y, dash="6 4" if ret else None, end="open" if ret else "filled", sw=1.4)
        s.text((xa + xb) / 2, y - 7, label, size=12, halo=True, weight="normal")
        self.y += dy
        return y

    def frag(self, kind, guard, y1, y2, xa, xb, divider=None, guards2=None):
        s = self.s
        s.rect(xa, y1, xb - xa, y2 - y1, fill="none", sw=1.4, rx=0)
        s.add(f'<path d="M{xa} {y1} H{xa + 62} V{y1 + 14} L{xa + 52} {y1 + 24} H{xa} Z" fill="#fff" stroke="{INK}" stroke-width="1.3"/>')
        s.text(xa + 28, y1 + 17, kind, size=12, weight="bold")
        s.text(xa + 72, y1 + 17, guard, size=12, anchor="start")
        if divider:
            for d, g in zip(divider, guards2 or []):
                s.line(xa, d, xb, d, dash="8 5", sw=1.2)
                s.text(xa + 10, d + 16, g, size=12, anchor="start")

    def act(self, key, y1, y2):
        x = self.xs[key]
        self.s.rect(x - 6, y1, 12, y2 - y1, fill="#fff", sw=1.3, rx=0)


# ----------------------------------------------------------------------------------------------------------
def ssd():
    xs = {"c": 170, "sys": 640, "fcm": 1100}
    q = Seq(1300, 800, "System sequence diagram: Write a review (UC-7)",
            "Main use case: a customer reviews a business. Secondary actor on the right: Firebase Cloud Messaging", xs)
    q.head("c", "Customer", "actor")
    q.head("sys", ":Khojlo", "class", fill=BLUE)
    q.head("fcm", "Firebase Cloud Messaging", "class", fill=AMBER, sub="«secondary actor»")
    q.lifelines()
    s = q.s
    # loop photos
    q.y += 40
    y0 = q.y - 20
    q.y += 30
    q.msg("c", "sys", "uploadPhoto(image)")
    q.msg("sys", "c", "photoKey", ret=True)
    y1 = q.y - 20
    q.frag("loop", "[for each photo, at most 3]", y0, y1, 70, 800)
    q.y += 10
    q.msg("c", "sys", "submitReview(businessId, rating, comment, photoKeys)")
    ya = q.y - 10
    q.y += 40
    q.msg("sys", "c", "validationError(rating must be 1–5 / text too long)", ret=True)
    d1 = q.y - 8
    q.y += 40
    q.msg("sys", "c", "forbidden(\"You can't review your own business\")", ret=True)
    d2 = q.y - 8
    q.y += 40
    q.msg("sys", "c", "conflict(\"You've already reviewed this business\")", ret=True)
    d3 = q.y - 8
    q.y += 40
    q.msg("sys", "c", "reviewPublished(review, new average rating)", ret=True)
    q.msg("sys", "fcm", "sendPush(ownerDevices, title, body)")
    yb = q.y - 10
    q.frag("alt", "[rating or text invalid]", ya, yb, 70, 1240, divider=[d1, d2, d3],
           guards2=["[customer owns the business]", "[customer already has an active review]", "[otherwise: review is valid]"])
    q.finish(os.path.join(HERE, "ssd_write_review.svg"))
    return q


def design_sequence():
    xs = {"app": 110, "rt": 330, "ss": 560, "rs": 780, "mr": 1010, "ns": 1250, "pj": 1470, "fs": 1680}
    q = Seq(1800, 1120, "Design sequence diagram: Write a review (UC-7)",
            "Every message is an operation of the class that receives it; lifelines are the backend classes that take part", xs)
    q.head("app", ":MobileApp", fill=BLUE)
    q.head("rt", ":ReviewsRouter", fill=GREEN)
    q.head("ss", ":Session", fill=AMBER, sub="SQLAlchemy")
    q.head("rs", ":ReviewService", fill=GREEN)
    q.head("mr", ":ModerationRules", fill=GREEN)
    q.head("ns", ":NotificationService", fill=GREEN)
    q.head("pj", ":PushJob", fill=GREEN)
    q.head("fs", ":FcmSender", fill=AMBER)
    q.lifelines()
    s = q.s
    y_start = q.y
    q.msg("app", "rt", "createReview(businessId, payload)")
    q.msg("rt", "rt", "getBusiness(businessId)")
    ya = q.y - 6
    q.y += 46
    q.msg("rt", "app", "403 Forbidden", ret=True)
    d1 = q.y - 8
    q.y += 46
    q.msg("rt", "app", "409 Conflict", ret=True)
    d2 = q.y - 8
    q.y += 40
    q.msg("rt", "rt", "resolvePhotos(keys, user)")
    q.msg("rt", "ss", "add(review)")
    q.msg("rt", "ss", "flush()")
    q.msg("rt", "rs", "refreshRating(business)")
    q.msg("rs", "ss", "execute(avg(rating), count)")
    q.msg("ss", "rs", "(average, count)", ret=True)
    q.msg("rt", "mr", "checkReview(review)")
    q.msg("mr", "mr", "scanText(comment)")
    yo = q.y - 6
    q.y += 30
    q.msg("mr", "mr", "checkReviewBurst(business)")
    yo2 = q.y - 12
    q.frag("opt", "[rating == 5]", yo, yo2, 930, 1360)
    q.y += 8
    q.msg("rt", "ns", "notify(owner, kind=review, title, body, route)")
    q.msg("ns", "ss", "add(notification)")
    q.msg("ns", "rt", "PushJob", ret=True)
    q.msg("rt", "ss", "commit()")
    q.msg("rt", "app", "201 ReviewOut", ret=True)
    yp = q.y - 8
    q.y += 28
    q.msg("rt", "pj", "run()   «background task after the response»")
    q.msg("pj", "fs", "send(tokens, message)")
    q.msg("fs", "pj", "SendResult", ret=True)
    yq = q.y - 8
    q.frag("opt", "[a push job was created]", yp, yq, 60, 1760)
    yend = q.y
    q.frag("alt", "[customer is the owner]", ya, yp - 8, 60, 1760,
           divider=[d1, d2], guards2=["[customer already reviewed]", "[otherwise]"])
    q.finish(os.path.join(HERE, "sequence_write_review.svg"))
    return q


if __name__ == "__main__":
    ssd()
    design_sequence()
    print("ok")
