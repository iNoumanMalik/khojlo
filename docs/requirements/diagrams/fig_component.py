"""Figure: UML component diagram of Khojlo (provided / required interfaces)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from uml_kit import *

HERE = os.path.dirname(__file__)


def build():
    s = Svg(2200, 940, "Component diagram of Khojlo",
            "Ball = provided interface, socket = required interface. Dashed components are the AI modules (Modules 7 and 10)")

    # column x ranges
    C1, C2, C3, C4, C5, C6 = (40, 260), (370, 610), (740, 1070), (1190, 1390), (1560, 1800), (1960, 2170)

    # ---- phone
    s.component(C1[0], 140, C1[1] - C1[0], 750, ["Khojlo Mobile App"], fill=BLUE, top=True,
                sub=["Flutter · Riverpod · go_router", "UI screens · API client", "WebSocket client · map view", "secure token store"])

    # ---- col 2
    s.component(C2[0], 140, C2[1] - C2[0], 190, ["REST API Layer"], fill=GREEN, top=True,
                sub=["FastAPI routers", "JWT check · role guard", "request validation"])
    s.component(C2[0], 390, C2[1] - C2[0], 150, ["Realtime Hub"], fill=GREEN, top=True,
                sub=["WebSocket /ws", "chat events"])
    s.component(C2[0], 590, C2[1] - C2[0], 62, ["Map tile server"], fill="#fff", sub=["OpenFreeMap (OSM)"])
    s.component(C2[0], 690, C2[1] - C2[0], 62, ["Google Sign-In SDK"], fill="#fff", sub=["on-device"])
    s.component(C2[0], 790, C2[1] - C2[0], 62, ["Firebase Messaging SDK"], fill="#fff", sub=["on-device"])

    # ---- domain services frame with nested components
    s.component(C3[0], 140, C3[1] - C3[0], 740, ["Domain services"], fill=LIGHT, top=True)
    nested = [("Auth & Account", False), ("Business & Verification", False), ("Moderation", False),
              ("Search & Discovery", False), ("Reviews", False), ("Promotions", False),
              ("Chat", False), ("Notifications", False), ("AI Chatbot (RAG)", True), ("Recommender", True)]
    for i, (n, ai) in enumerate(nested):
        col, row = i % 2, i // 2
        x = C3[0] + 18 + col * 156
        y = 188 + row * 135
        s.rect(x, y, 140, 90, fill=PURPLE if ai else "#fff", dash="6 4" if ai else None, rx=3, sw=1.3)
        s.text(x + 70, y + 40, n, size=11.5, weight="bold")
        s.text(x + 70, y + 60, "«component»", size=10, fill=GREY)

    # ---- data access + db
    s.component(C4[0], 140, C4[1] - C4[0], 190, ["Data Access"], fill=AMBER, top=True, sub=["SQLAlchemy ORM", "Alembic migrations", "full-text queries"])
    s.cylinder(C5[0], 140, C5[1] - C5[0], 190, ["PostgreSQL"], sub=["Supabase", "28 tables"])

    # ---- adapters
    s.component(C5[0], 390, C5[1] - C5[0], 80, ["Geo Adapter"], fill=AMBER, sub=["geocoding · routing"])
    s.component(C5[0], 500, C5[1] - C5[0], 100, ["Messaging Adapter"], fill=AMBER, sub=["push · e-mail OTP"])
    s.component(C5[0], 620, C5[1] - C5[0], 60, ["Identity Adapter"], fill=AMBER, sub=["Google ID token"])
    s.component(C5[0], 710, C5[1] - C5[0], 60, ["LLM Client"], fill=PURPLE, dash="6 4", sub=["Claude API"])

    # ---- external systems
    ext = [(["Photon · Nominatim", "OpenRouteService"], 400, 60), ("Firebase Cloud Messaging", 500, 50), ("SMTP mail server", 565, 50),
           ("Google token endpoint", 635, 50), ("Claude API (Anthropic)", 715, 50)]
    for n, y, h in ext:
        s.component(C6[0], y, C6[1] - C6[0], h, n if isinstance(n, list) else [n], fill="#fff", size=12, stereo=False)

    # ------------------------------ interfaces
    # app -> REST / WS
    s.assembly(C1[1], C2[0], 240, "IRest", ball_back=40)
    s.assembly(C1[1], C2[0], 460, "IWebSocket", ball_back=40)
    s.assembly(C1[1], C2[0], 621, "ITiles", ball_back=40)
    s.assembly(C1[1], C2[0], 721, "ISignIn", ball_back=40)
    s.assembly(C1[1], C2[0], 821, "IPushDevice", ball_back=40)
    # REST -> domain; hub -> domain
    s.assembly(C2[1], C3[0], 240, "IBusinessOps", ball_back=45)
    s.assembly(C2[1], C3[0], 460, "IChatOps", ball_back=45)
    # domain -> data access / adapters
    s.assembly(C3[1], C4[0], 240, "IRepository", ball_back=45)
    s.assembly(C4[1], C5[0], 240, "ISql", ball_back=45)
    s.assembly(C3[1], C5[0], 430, "IGeo", ball_back=60)
    s.assembly(C3[1], C5[0], 550, "IMessaging", ball_back=60)
    s.assembly(C3[1], C5[0], 650, "IIdTokenCheck", ball_back=60)
    s.assembly(C3[1], C5[0], 740, "ILLM", ball_back=60)
    # adapters -> externals
    s.assembly(C5[1], C6[0], 430, "HTTPS", ball_back=40)
    s.assembly(C5[1], C6[0], 525, "HTTPS (FCM API)", ball_back=60)
    s.assembly(C5[1], C6[0], 590, "SMTP/TLS", ball_back=40)
    s.assembly(C5[1], C6[0], 660, "HTTPS", ball_back=40)
    s.assembly(C5[1], C6[0], 740, "HTTPS", ball_back=40)

    s.text(40, 920, "Domain services is expanded to show its internal components; they share the interfaces on its boundary. Only Data Access talks to PostgreSQL (ISql), so no other component calls the database directly.",
           size=12, fill=GREY, anchor="start")
    return s


if __name__ == "__main__":
    build().save(os.path.join(HERE, "component_diagram.svg"))
    print("ok")
