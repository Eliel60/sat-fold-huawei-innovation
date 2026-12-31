"""Draw docs/architecture.svg (system architecture for the entry form and slides).

Run:  python docs/tools/make_architecture.py
Solid = built (code + automated tests). Dashed = planned, not built yet.
"""
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1600, 900
INK, INK2, MUTED = "#1f2933", "#52606d", "#8a96a3"
HUAWEI = "#c7000b"
out = []


def text(x, y, s, size=13, weight="normal", fill=INK2, anchor="start"):
    out.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}">{escape(s)}</text>'
    )


def zone(x, y, w, h, title, fill, stroke):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    text(x + 16, y + 28, title, 14, "bold", stroke)


def box(x, y, w, h, title, lines, planned=False, accent=INK, title_size=15):
    dash = ' stroke-dasharray="7 5"' if planned else ""
    stroke = MUTED if planned else accent
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#ffffff" stroke="{stroke}" stroke-width="1.6"{dash}/>')
    text(x + 12, y + 23, title, title_size, "bold", MUTED if planned else INK)
    for i, line in enumerate(lines):
        text(x + 12, y + 44 + i * 18, line, 12.5, "normal", MUTED if planned else INK2)


def arrow(d, planned=False, both=False):
    dash = ' stroke-dasharray="7 5"' if planned else ""
    color = MUTED if planned else INK
    marker = "url(#arrow-p)" if planned else "url(#arrow)"
    start = f' marker-start="{marker}"' if both else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="{marker}"{start}/>')


def label(x, y, lines, anchor="middle", fill=INK2):
    for i, s in enumerate(lines):
        text(x, y + i * 14, s, 11.5, "normal", fill, anchor)


out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Arial, Helvetica, sans-serif">')
out.append("""<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#1f2933"/></marker>
<marker id="arrow-p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#8a96a3"/></marker>
</defs>""")
out.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(30, 48, "Livestock Monitor: system architecture", 26, "bold", INK)
text(30, 74, "Collar data goes through Huawei Cloud IoTDA to the server; the AI flags cows that differ from their own normal; the farmer checks and tells the vet.", 14, "normal", INK2)

# Zones
zone(30, 90, 280, 670, "ON THE FARM", "#f1f7ee", "#3f7d3a")
zone(400, 90, 300, 670, "HUAWEI CLOUD", "#fdf1f1", HUAWEI)
zone(790, 90, 400, 670, "LIVESTOCK MONITOR SERVER  (Django 6, Python)", "#eef3fa", "#2f5f9e")
zone(1280, 90, 290, 670, "PEOPLE", "#f6f3fb", "#6a4c93")

# Farm
box(45, 140, 250, 230, "Smart collar", [
    "LILYGO T-Beam (ESP32), C++",
    "• GPS position",
    "• Temperature (DS18B20)",
    "• Activity (MPU6050)",
    "• Heart rate (MAX30102,",
    "   experimental)",
    "• Keeps readings when offline",
    "Code compiles; not yet run",
    "on a real board",
])
box(45, 430, 250, 80, "LoRaWAN gateway", ["Long range, no mobile network", "needed on the farm"], planned=True)
box(45, 600, 250, 130, "Herd simulator (Python)", [
    "Simulated cows for the demo,",
    "always marked as simulated",
    "Sends like a collar (MQTTS),",
    "or HTTP straight to Django",
])

# Huawei Cloud
box(415, 140, 270, 200, "IoTDA (IoT Device Access)", [
    "Collars connect by MQTTS (8883)",
    "One device per collar",
    "Data forwarding rule:",
    "HTTPS push to the server,",
    "checked with a signed token",
    "Code + tests ready; live run",
    "needs a Huawei Cloud account",
], accent=HUAWEI)
box(415, 380, 270, 80, "ModelArts", ["Run the AI scoring in the cloud"], planned=True)
box(415, 472, 270, 80, "SMN (Simple Message Notification)", ["Send the SMS to the vet"], planned=True, title_size=13.5)
box(415, 564, 270, 80, "RDS for MySQL", ["Managed database (the server", "already runs on MySQL)"], planned=True)
box(415, 656, 270, 80, "OBS (Object Storage)", ["Model files and backups"], planned=True)

# Server
box(805, 140, 370, 70, "1. Data intake", ["Checks the token, stores every reading"])
box(805, 234, 370, 100, "2. AI anomaly score", [
    "Isolation Forest (default) or autoencoder",
    "Compares each cow with its own normal",
    "and with the herd. Never a diagnosis.",
])
box(805, 358, 370, 90, "3. Alerts", [
    "3 abnormal readings in a row = alert",
    "Also: out of pasture, collar offline, herd",
])
box(805, 472, 370, 120, "4. Farmer web app (phone friendly)", [
    "My cows table, map (works without",
    "internet), 3D cow guide, AI feedback",
    "Guided check, treatment history",
    "After the check: SMS + e-mail to the vet",
])
box(805, 640, 370, 90, "Database", [
    "SQLite (local) or MySQL",
    "Readings, alerts, checks, treatments",
])

# People
box(1295, 140, 260, 240, "Farmer", [
    "The only user of the app",
    "(phone or PC browser)",
    "• Sees which cow needs a check",
    "• Does the guided check",
    "• Records what the vet gave",
    "• Gets the alert on the phone",
    "• Sees the farm map, even",
    "   without internet",
], accent="#6a4c93")
box(1295, 560, 260, 170, "Veterinarian", [
    "No app to learn",
    "• Gets an SMS and an e-mail",
    "   with what the farmer saw",
    "• Decides and treats",
], accent="#6a4c93")

# Arrows: farm -> IoTDA
arrow("M295,220 H413")
label(355, 192, ["MQTTS", "(Wi-Fi now)"])
arrow("M170,370 V428", planned=True)
label(178, 403, ["LoRa radio"], anchor="start", fill=MUTED)
arrow("M295,470 H355 V300 H413", planned=True)
label(302, 486, ["LoRaWAN"], anchor="start", fill=MUTED)
arrow("M295,665 H370 V322 H413")
label(303, 657, ["demo data"], anchor="start")

# IoTDA -> server
arrow("M685,240 H745 V175 H803")
label(745, 160, ["HTTPS push"])

# Inside the server
arrow("M990,210 V232")
arrow("M990,334 V356")
arrow("M990,448 V470")
arrow("M990,594 V638", both=True)

# Planned Huawei links
arrow("M685,420 H745 V300 H803", planned=True)
arrow("M803,560 H745 V512 H687", planned=True)
arrow("M685,604 H745 V685 H803", planned=True)

# Server <-> people
arrow("M1175,420 H1235 V350 H1293")
label(1206, 437, ["alert"])
arrow("M1360,380 V532 H1177")
label(1228, 524, ["uses the app"])
arrow("M1175,575 H1235 V635 H1293")
label(1210, 552, ["SMS +", "e-mail"])
arrow("M1293,262 H1177")
label(1235, 225, ["check result:", "true alert or", "false alarm"])
label(1235, 282, ["the AI learns"])

# Legend and rule
y = 800
out.append(f'<line x1="30" y1="{y}" x2="80" y2="{y}" stroke="{INK}" stroke-width="2"/>')
text(90, y + 5, "Built: code and automated tests", 13, "normal", INK2)
out.append(f'<line x1="330" y1="{y}" x2="380" y2="{y}" stroke="{MUTED}" stroke-width="2" stroke-dasharray="7 5"/>')
text(390, y + 5, "Planned: not built yet", 13, "normal", INK2)
out.append(f'<rect x="580" y="{y - 10}" width="22" height="20" rx="4" fill="#fdf1f1" stroke="{HUAWEI}" stroke-width="1.5"/>')
text(612, y + 5, "Huawei Cloud service", 13, "normal", INK2)
text(30, y + 40, "Rule: the system helps the farmer spot a sick cow and tell the vet. It never makes a diagnosis.", 14, "bold", INK)
text(30, y + 64, "Languages: C++ (collar firmware), Python (Django server, AI, simulator), HTML/CSS/JavaScript (web app).", 13, "normal", INK2)

out.append("</svg>")
dest = Path(__file__).resolve().parents[1] / "architecture.svg"
dest.write_text("\n".join(out), encoding="utf-8")
print(dest)
