"""Figure: UML deployment diagram of Khojlo."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


def conn(s, pts, label, lx, ly, both=True, rotate=None):
    s.poly(pts, end="open", start="open" if both else None)
    s.label(lx, ly, label, size=11.5)


def build():
    s = Svg(1800, 960, "Deployment diagram of Khojlo",
            "Nodes, deployed artifacts and the protocol on every communication path")

    # ---- phone
    s.node3d(60, 140, 420, 440, "device", "Android smartphone")
    s.artifact(90, 232, 340, 92, "khojlo.apk", sub=["Flutter app: screens · Riverpod state", "API client (dio) · WebSocket client"])
    s.artifact(90, 340, 340, 70, "MapLibre map view", stereo="library", sub=["renders OpenFreeMap vector tiles"])
    s.artifact(90, 426, 340, 70, "Secure token storage", stereo="library", sub=["JWT access + refresh tokens"])
    s.artifact(90, 512, 340, 52, "Firebase Messaging client", stereo="library")

    # ---- app server
    s.node3d(660, 140, 480, 560, "node", "Application server (Render / AWS EC2)")
    s.rect(690, 214, 420, 440, fill="#fff", sw=1.4, rx=4)
    s.text(900, 238, "«execution environment»", size=11.5, fill=GREY)
    s.text(900, 256, "Python 3 · Uvicorn (ASGI)", size=14, weight="bold")
    s.artifact(715, 280, 370, 92, "khojlo-backend", sub=["FastAPI app/ package: routers · services", "REST /api/… and WebSocket /ws"])
    s.artifact(715, 388, 370, 76, "alembic/ migrations", sub=["upgrade head on every release"])
    s.artifact(715, 480, 370, 76, "Background jobs", stereo="artifact", sub=["promotion expiry · trending digest"])
    s.artifact(715, 572, 370, 64, ".env configuration", stereo="artifact", sub=["secrets stay on the server only"])

    # ---- database
    s.node3d(1340, 140, 400, 250, "node", "Managed database (Supabase)")
    s.artifact(1370, 232, 330, 92, "khojlo database", stereo="schema", sub=["PostgreSQL · 28 tables", "full-text indexes · photo rows"])

    # ---- external nodes (right column)
    ext = [("Photon / Nominatim", "geocoding service", 430), ("OpenRouteService", "routing service", 526),
           ("SMTP mail server", "OTP e-mail", 622), ("Google identity", "ID-token verification", 718),
           ("Claude API (Anthropic)", "chatbot answers (Module 7)", 814)]
    for n, d, y in ext:
        s.node3d(1340, y, 400, 84, "external", n, fill="#fff", d=10)
        s.text(1340 + 195, y + 72, d, size=11, fill=GREY)

    # ---- bottom nodes
    s.node3d(60, 740, 300, 130, "external", "OpenFreeMap tile servers", fill="#fff")
    s.text(195, 835, "OpenStreetMap-based vector tiles", size=11, fill=GREY)
    s.node3d(660, 780, 480, 130, "external", "Firebase Cloud Messaging", fill="#fff")
    s.text(895, 875, "push delivery to the device", size=11, fill=GREY)

    # ---- communication paths
    conn(s, [(480, 330), (660, 330)], "HTTPS · REST / JSON", 570, 318)
    conn(s, [(480, 440), (660, 440)], "WSS · chat events", 570, 428)
    conn(s, [(1140, 260), (1340, 260)], "PostgreSQL protocol over TLS", 1240, 232)
    s.label(1240, 248, "(session pooler, port 5432)", size=11)
    # bus to externals
    s.line(1140, 650, 1240, 650, sw=1.4)
    s.line(1240, 472, 1240, 856, sw=1.4)
    for (n, d, y), lab in zip(ext, ["HTTPS", "HTTPS", "SMTP over TLS", "HTTPS", "HTTPS"]):
        s.line(1240, y + 42, 1338, y + 42, sw=1.4, end="open")
        s.label(1290, y + 33, lab, size=11)
    # phone -> tiles, phone <-> FCM, server -> FCM
    conn(s, [(200, 580), (200, 740)], "HTTPS · vector tiles", 280, 665, both=False)
    conn(s, [(410, 580), (410, 845), (660, 845)], "push delivery (FCM)", 535, 833, both=False)
    conn(s, [(900, 700), (900, 780)], "HTTPS · FCM HTTP API", 1000, 745, both=False)

    s.text(40, 940, "Hosting: the application server runs on one of two popular platforms, Render (web service) or AWS EC2 (Linux instance); the choice is made at release. Deployment steps are the same.",
           size=12, fill=GREY, anchor="start")
    return s


if __name__ == "__main__":
    build().save(os.path.join(HERE, "deployment_diagram.svg"))
    print("ok")
