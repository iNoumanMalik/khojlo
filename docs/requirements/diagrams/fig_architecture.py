"""Figure: conceptual architecture + layered architecture of Khojlo (SVG)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


def arrow(s, pts, label=None, lx=None, ly=None, both=False, dash=None):
    s.poly(pts, end="open", start="open" if both else None, dash=dash)
    if label:
        s.label(lx, ly, label)


# ----------------------------------------------------------------------------------------------------------
def conceptual():
    s = Svg(1760, 1020, "Conceptual architecture of Khojlo",
            "Three-tier client–server system: Flutter client → FastAPI application server → PostgreSQL, with external services")

    # tier frames
    s.rect(150, 100, 440, 820, fill=TIER, sw=1.2, rx=12, dash="7 5")
    s.text(370, 128, "PRESENTATION TIER", size=13, weight="bold", fill=GREY)
    s.rect(650, 100, 560, 820, fill=TIER, sw=1.2, rx=12, dash="7 5")
    s.text(930, 128, "APPLICATION TIER", size=13, weight="bold", fill=GREY)
    s.rect(1270, 100, 440, 400, fill=TIER, sw=1.2, rx=12, dash="7 5")
    s.text(1490, 128, "DATA TIER", size=13, weight="bold", fill=GREY)
    s.rect(1270, 530, 440, 390, fill=TIER, sw=1.2, rx=12, dash="7 5")
    s.text(1490, 558, "EXTERNAL SERVICES", size=13, weight="bold", fill=GREY)

    # actors
    s.actor(70, 250, "Customer")
    s.actor(70, 450, "Business owner")
    s.actor(70, 650, "Administrator")

    # Mobile app
    s.rect(180, 160, 380, 730, fill="#fff", sw=1.6, rx=10)
    s.text(370, 188, "Khojlo Mobile App", size=16, weight="bold")
    s.text(370, 206, "Flutter 3 · Dart · Android / iOS", size=12, fill=GREY)
    comps = [
        ("UI screens & widgets", "role-based: customer · owner · admin", BLUE),
        ("State management", "Riverpod providers", BLUE),
        ("Navigation & role guard", "go_router", BLUE),
        ("API client", "dio · JWT interceptor · auto refresh", GREEN),
        ("Realtime client", "web_socket_channel (chat)", GREEN),
        ("Map & location", "MapLibre GL · geolocator", AMBER),
        ("Push receiver", "firebase_messaging", AMBER),
        ("Secure token store", "flutter_secure_storage", ROSE),
    ]
    y = 228
    for t, d, f in comps:
        s.box(205, y, 330, 70, [t], fill=f, sub=[d], size=14)
        y += 83

    # Backend
    s.rect(680, 160, 500, 730, fill="#fff", sw=1.6, rx=10)
    s.text(930, 188, "Khojlo Backend (REST + WebSocket API)", size=16, weight="bold")
    s.text(930, 206, "Python · FastAPI · Uvicorn · SQLAlchemy 2 · Alembic", size=12, fill=GREY)
    s.box(705, 228, 450, 78, ["Security & request layer"], fill=ROSE,
          sub=["JWT access/refresh · bcrypt · role checks · input validation (Pydantic)"], size=14)
    s.box(705, 322, 450, 130, ["API routers"], fill=BLUE,
          sub=["auth · users · businesses · categories · feed · search · compare",
               "reviews · promotions · chat · notifications · media · geo · admin"], size=14)
    s.box(705, 468, 450, 168, ["Domain services"], fill=GREEN,
          sub=["business & verification · moderation rules · reviews",
               "search engine (strategies + ranking) · discovery feed",
               "chat · notification · promotion · account · media (image processing)"], size=14)
    s.box(705, 652, 220, 96, ["AI services"], fill=PURPLE, dash="6 4",
          sub=["RAG chatbot (Module 7)", "Recommender (Module 10)"], size=14)
    s.box(935, 652, 220, 96, ["Background jobs"], fill=AMBER,
          sub=["promotion expiry", "trending digest"], size=14)
    s.box(705, 764, 450, 100, ["Integration adapters"], fill=LIGHT,
          sub=["geocoding · routing · push (FCM) · e-mail OTP · Google ID-token check · LLM client"], size=14)

    # Data tier
    s.cylinder(1310, 160, 360, 190, ["PostgreSQL (Supabase)"],
               sub=["28 relational tables · full-text search (tsvector)", "business photos stored as processed binary rows", "managed backups · TLS connection"])
    s.box(1310, 380, 360, 100, ["Alembic migrations"], fill=LIGHT,
          sub=["versioned schema, upgrade to head", "on deployment"], size=14)

    # External
    ex = [
        ("Claude API (Anthropic)", "chatbot answer generation", 590),
        ("Photon / Nominatim · OpenRouteService", "geocoding · routes", 650),
        ("Firebase Cloud Messaging", "push notifications → device", 710),
        ("Google Sign-In  ·  SMTP mail server", "ID-token check · OTP e-mail", 770),
        ("OpenFreeMap tiles (OSM data)", "vector map tiles → app (direct)", 830),
    ]
    for t, d, y in ex:
        s.box(1300, y, 380, 52, [t], fill="#fff", sub=[d], size=13, rx=6, subsize=11)

    # connections
    # actors -> app
    for y in (250, 450, 650):
        s.line(108, y - 8, 178, y - 8, sw=1.3, end="open")
    # app -> backend (REST / WSS)
    arrow(s, [(560, 380), (680, 380)], both=True)
    s.label(620, 366, "HTTPS", size=11)
    s.label(620, 396, "REST/JSON", size=11)
    arrow(s, [(560, 520), (680, 520)], both=True)
    s.label(620, 506, "WSS", size=11)
    s.label(620, 536, "chat events", size=11)
    # backend -> db
    arrow(s, [(1180, 270), (1310, 270)], both=True)
    s.label(1245, 256, "SQL / TLS", size=11)
    # backend -> external services: one bus
    s.line(1155, 814, 1235, 814, sw=1.3)
    s.line(1235, 616, 1235, 814, sw=1.3)
    for y in (616, 676, 736, 796):
        s.line(1235, y, 1298, y, sw=1.3, end="open", dash="5 4" if y == 616 else None)
    s.label(1195, 802, "HTTPS", size=11)
    # app -> map tiles directly
    s.poly([(370, 890), (370, 985), (1285, 985), (1285, 856), (1298, 856)], dash="6 4", end="open")
    s.label(830, 975, "map tiles, Google sign-in and the FCM device token go straight from the app to the service", size=11.5)
    s.text(40, 1005, "Dashed purple box / dashed link = AI services (Modules 7 and 10) and the Claude API; the backend never relays map tiles.", size=12, fill=GREY, anchor="start")
    return s


# ----------------------------------------------------------------------------------------------------------
def layered():
    s = Svg(1500, 1060, "Layered architecture of Khojlo",
            "Each layer only calls the layer directly below it; the security layer cuts across all of them")
    X, W = 150, 1050

    def layer(y, h, name, desc, items, fill):
        s.rect(X, y, W, h, fill=fill, sw=1.6, rx=8)
        s.text(X + 24, y + 30, name, size=16, weight="bold", anchor="start")
        s.text(X + 24, y + 50, desc, size=12, anchor="start", fill=GREY)
        n = len(items)
        gap = 14
        bw = (W - 48 - gap * (n - 1)) / n
        for i, (t, sub) in enumerate(items):
            s.box(X + 24 + i * (bw + gap), y + 68, bw, h - 86, [t], fill="#fff", sub=sub, size=13, rx=6)

    layer(110, 150, "1  Presentation layer  (Flutter app)", "What the user sees and touches",
          [("Screens & widgets", ["features/*/presentation"]), ("State providers", ["Riverpod · features/*/providers"]),
           ("Navigation", ["go_router · role guard"]), ("Design system", ["core/theme · core/ui · core/widgets"])], BLUE)
    layer(290, 150, "2  Client data & device layer  (Flutter app)", "Talks to the server and to the phone hardware",
          [("Repositories", ["features/*/data"]), ("HTTP / WebSocket", ["core/network · core/realtime"]),
           ("Location & maps", ["core/location · core/maps"]), ("Storage & push", ["core/storage · core/push · core/media"])], GREEN)
    layer(470, 150, "3  API layer  (FastAPI routers)", "HTTP/WebSocket endpoints, request validation, authentication dependencies",
          [("Routers", ["app/api/*"]), ("Schemas", ["app/schemas · Pydantic DTOs"]),
           ("Dependencies", ["api/deps.py · current user · role"])], AMBER)
    layer(650, 170, "4  Business logic layer  (services)", "All rules live here, independent of HTTP",
          [("Business & verification", ["verification_service · moderation_rules"]), ("Search & discovery", ["services/search · ranking"]),
           ("Social & messaging", ["review · chat · notification"]), ("Integrations & AI", ["geocoding · routing · push", "RAG chatbot · recommender"])], PURPLE)
    layer(850, 150, "5  Data access & storage layer", "Persistence and the managed database",
          [("ORM models", ["app/models · SQLAlchemy 2"]), ("Sessions & migrations", ["core/database · Alembic"]),
           ("PostgreSQL (Supabase)", ["28 tables · full-text indexes"])], ROSE)

    # cross-cutting security bar
    s.rect(1235, 110, 210, 890, fill=LIGHT, sw=1.6, rx=8)
    s.text(1340, 140, "Cross-cutting", size=15, weight="bold")
    s.text(1340, 160, "security & configuration", size=13, weight="bold")
    items = ["TLS (HTTPS / WSS)", "JWT access + refresh", "bcrypt password hashing", "Role-based access", "Input validation", "Secure token storage", "Rate & size limits", "Secrets in environment"]
    for i, t in enumerate(items):
        s.box(1252, 190 + i * 92, 176, 70, [t], fill="#fff", size=12.5, rx=6)

    # call arrows down
    for yy in (260, 440, 620, 820):
        s.line(X + W / 2, yy, X + W / 2, yy + 30, sw=1.8, end="filled")
    s.label(X + W / 2 + 48, 281, "calls", size=11)
    s.text(X + W / 2, 1040, "Layers 1–2 run on the phone; layers 3–5 run on the server (Fig. deployment).", size=13, fill=GREY)
    return s


if __name__ == "__main__":
    conceptual().save(os.path.join(HERE, "architecture_conceptual.svg"))
    layered().save(os.path.join(HERE, "architecture_layered.svg"))
    print("ok")
