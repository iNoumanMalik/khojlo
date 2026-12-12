"""Figures: UML package diagrams for the Khojlo backend (FastAPI) and the Flutter app."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


def dep(s, pts, label=None, lx=None, ly=None):
    s.poly(pts, dash="6 4", end="open")
    if label:
        s.label(lx, ly, label)


def sub(s, x, y, w, h, name, note=None, fill="#fff"):
    s.package(x, y, w, h, name, fill=fill, size=13, tabw=min(w - 20, len(name) * 8 + 26))
    if note:
        s.text(x + w / 2, y + 42, note, size=11, fill=GREY)


# ----------------------------------------------------------------------------------------------------------
def backend():
    s = Svg(1240, 980, "Package diagram: Khojlo backend (app/)",
            "Dependencies run downwards; no package-level cycles. Arrows are UML «import»/«use» dependencies taken from the source imports")

    s.package(60, 110, 1120, 790, "app", fill=TIER, tabw=90, size=15)

    s.package(480, 160, 280, 70, "main", fill=BLUE)
    s.text(620, 212, "FastAPI app · CORS · router registration · startup", size=11, fill=GREY)

    s.package(480, 290, 280, 90, "api", fill=BLUE, stereo="routers")
    s.text(620, 360, "auth · businesses · feed · search · reviews · chat …", size=11, fill=GREY)

    s.package(110, 440, 250, 120, "schemas", fill=GREEN, stereo="DTOs")
    s.text(235, 522, "Pydantic request/response", size=11, fill=GREY)
    s.text(235, 538, "models", size=11, fill=GREY)

    # services with nested search
    s.package(420, 440, 400, 230, "services", fill=GREEN, stereo="business logic")
    for i, (t, x) in enumerate([("business", 440), ("verification", 560), ("moderation", 680)]):
        pass
    s.text(620, 512, "business · verification · moderation · review · chat", size=11, fill=GREY)
    s.text(620, 528, "notification · promotion · account · media · otp", size=11, fill=GREY)
    s.text(620, 544, "geocoding · routing · push · email · realtime", size=11, fill=GREY)
    s.package(450, 566, 340, 86, "search", fill="#fff", tabw=70, stereo="engine · strategies · ranking")
    s.text(620, 626, "criteria · history · suggestions · text", size=11, fill=GREY)

    s.package(450, 730, 150, 70, "jobs", fill=AMBER)
    s.text(525, 788, "promotions · trending digest", size=11, fill=GREY)
    s.package(650, 730, 150, 70, "db", fill=AMBER)
    s.text(725, 788, "seed · schema_check", size=11, fill=GREY)

    s.package(110, 730, 250, 140, "foundation", fill=ROSE, tabw=120)
    s.package(125, 775, 105, 70, "models", fill="#fff", tabw=70)
    s.text(177, 835, "28 ORM tables", size=10.5, fill=GREY)
    s.package(240, 775, 105, 70, "core", fill="#fff", tabw=50)
    s.text(292, 835, "config · security", size=10.5, fill=GREY)

    # dependencies
    dep(s, [(620, 230), (620, 290)])                       # main -> api
    dep(s, [(760, 195), (1120, 195), (1120, 765), (800, 765)])    # main -> db
    dep(s, [(540, 380), (540, 440)])                       # api -> services
    dep(s, [(480, 335), (235, 335), (235, 440)])           # api -> schemas
    dep(s, [(420, 500), (360, 500)])                       # services -> schemas
    dep(s, [(525, 730), (525, 670)])                       # jobs -> services (search/ services bottom)
    dep(s, [(725, 730), (725, 670)])                       # db -> services
    # to foundation
    dep(s, [(420, 640), (390, 640), (390, 800), (360, 800)])   # services -> foundation
    dep(s, [(450, 790), (360, 790)])  # jobs -> foundation
    s.text(235, 520 + 0, "", size=1)
    dep(s, [(235, 560), (235, 730)])                       # schemas -> foundation (models)
    dep(s, [(480, 310), (85, 310), (85, 800), (110, 800)])      # api -> foundation
    s.label(150, 925, "", size=1)
    s.text(60, 945, "Dependencies from api, services, jobs and db on models/core are drawn once to the «foundation» package; schemas → models and models → core follow the same direction.", size=12, fill=GREY, anchor="start")
    return s


# ----------------------------------------------------------------------------------------------------------
def flutter():
    s = Svg(1560, 1250, "Package diagram: Khojlo mobile app (lib/)",
            "Feature packages depend on core; the app shell (main + router) composes the features. Third-party libraries shown as «external» packages")

    s.package(50, 100, 1460, 1090, "lib", fill=TIER, tabw=70, size=15)

    # app shell
    s.package(520, 150, 520, 100, "app shell", fill=BLUE, tabw=110)
    s.text(780, 205, "main.dart  ·  core/router (go_router, role-based redirects)", size=12, fill=INK)
    s.text(780, 225, "composition root: registers every feature's routes", size=11, fill=GREY)

    # features
    s.package(90, 310, 1380, 420, "features", fill=GREEN, tabw=110, size=15)
    groups = [
        ("Identity", ["auth", "account", "legal"], 130),
        ("Business side", ["business", "promotions", "admin"], 390),
        ("Discovery", ["discovery", "search", "maps"], 650),
        ("Social", ["reviews", "chat", "notifications"], 910),
        ("Design", ["prototype"], 1170),
    ]
    notes = {"auth": "login · register · OTP · Google", "account": "profile · saved · privacy", "legal": "terms · privacy policy",
             "business": "register · manage · verify", "promotions": "offers · campaigns", "admin": "review queue · moderation",
             "discovery": "feed · detail · compare", "search": "search · filters · history", "maps": "map · pins · routes",
             "reviews": "write · list · reply", "chat": "inbox · thread · WS", "notifications": "inbox · push taps",
             "prototype": "mock-up screens"}
    for g, names, x in groups:
        s.text(x + 110, 362, g, size=13, weight="bold", fill=GREY)
        for i, n in enumerate(names):
            sub(s, x, 380 + i * 105, 220, 88, n, notes[n], fill="#fff")

    # core
    s.package(90, 800, 1380, 250, "core", fill=AMBER, tabw=80, size=15)
    cores = [("network", "dio · JWT · refresh", 120, 850), ("storage", "secure token store", 120, 940),
             ("realtime", "WebSocket client", 340, 850), ("models", "shared DTOs", 340, 940),
             ("location", "geolocator", 560, 850), ("maps", "MapLibre · OSM tiles", 560, 940),
             ("media", "image picker/upload", 780, 850), ("push", "FCM · local notices", 780, 940),
             ("theme", "colours · type", 1000, 850), ("ui", "messenger · toasts", 1000, 940),
             ("widgets", "shared widgets", 1220, 850)]
    for n, d, x, y in cores:
        sub(s, x, y, 200, 76, n, d, fill="#fff")

    # libraries
    s.package(90, 1090, 1380, 80, "third-party (pub.dev)", fill=LIGHT, tabw=170, stereo=None)
    s.text(780, 1148, "flutter_riverpod · go_router · dio · flutter_secure_storage · web_socket_channel · maplibre_gl · geolocator · firebase_messaging · google_sign_in",
           size=12, fill=INK)

    # dependencies
    dep(s, [(780, 250), (780, 310)])                         # shell -> features
    s.label(850, 282, "«import»", size=11)
    dep(s, [(520, 200), (70, 200), (70, 925), (90, 925)])   # shell -> core
    dep(s, [(780, 730), (780, 800)])                         # features -> core
    s.label(850, 772, "«import»", size=11)
    dep(s, [(780, 1050), (780, 1090)])                       # core -> libs
    # upward exception
    dep(s, [(1470, 650), (1490, 650), (1490, 200), (1040, 200)])
    s.text(1478, 430, "deep-link from a push tap (notifications → router)", size=11, fill=GREY, rotate=-90)
    # internal core arrows
    s.text(780, 1215, "Inside core: realtime → network → storage (token), maps → location, widgets and ui → theme; features may also import each other's public providers (e.g. discovery → search, chat, reviews).",
           size=12, fill=GREY)
    return s


if __name__ == "__main__":
    backend().save(os.path.join(HERE, "package_backend.svg"))
    flutter().save(os.path.join(HERE, "package_flutter.svg"))
    print("ok")
