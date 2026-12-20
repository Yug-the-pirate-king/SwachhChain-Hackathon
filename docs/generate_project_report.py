"""Regenerate the SecureLoop / SwachhChain project PDF from captured UI screenshots."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "docs" / "screenshots"
OUTPUT = ROOT / "docs" / "SECURELOOP_SWACHHCHAIN_PROJECT_REPORT.pdf"
FONT_REGULAR = Path("C:/Windows/Fonts/segoeui.ttf")
FONT_BOLD = Path("C:/Windows/Fonts/segoeuib.ttf")

NAVY = (16, 40, 73)
BLUE = (25, 62, 98)
TEAL = (91, 194, 174)
CORAL = (233, 121, 83)
INK = (38, 55, 48)
MUTED = (103, 120, 110)
PALE = (243, 248, 244)
LINE = (222, 231, 225)
WHITE = (255, 255, 255)


class ProjectPDF(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_draw_color(*LINE)
        self.line(14, 12, 196, 12)
        self.set_xy(14, 6)
        self.set_text_color(*MUTED)
        self.set_font("Segoe", "B", 7)
        self.cell(110, 5, "SECURELOOP  /  SWACHHCHAIN 2.0")
        self.set_font("Segoe", "", 7)
        self.cell(72, 5, "Project & panel guide", align="R")

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-11)
        self.set_draw_color(*LINE)
        self.line(14, self.get_y(), 196, self.get_y())
        self.set_y(-9)
        self.set_text_color(*MUTED)
        self.set_font("Segoe", "", 7)
        self.cell(120, 5, "Prepared from the running local demo · 20 Dec 2026")
        self.cell(62, 5, f"Page {self.page_no()}", align="R")


pdf = ProjectPDF(format="A4")
pdf.set_margins(14, 17, 14)
pdf.set_auto_page_break(auto=False, margin=13)
pdf.add_font("Segoe", "", str(FONT_REGULAR))
pdf.add_font("Segoe", "B", str(FONT_BOLD))
pdf.set_title("SecureLoop — SwachhChain 2.0 Project Report")
pdf.set_author("SwachhChain Hackathon Team")


def add_title(kicker: str, title: str, subtitle: str | None = None):
    pdf.set_xy(14, 18)
    pdf.set_text_color(*TEAL)
    pdf.set_font("Segoe", "B", 8)
    pdf.cell(0, 5, kicker.upper())
    pdf.ln(7)
    pdf.set_text_color(*NAVY)
    pdf.set_font("Segoe", "B", 21)
    pdf.multi_cell(182, 9, title)
    if subtitle:
        pdf.ln(1)
        pdf.set_text_color(*MUTED)
        pdf.set_font("Segoe", "", 9)
        pdf.multi_cell(182, 5, subtitle)
    pdf.ln(3)


def add_paragraph(text: str, size: float = 9, color=MUTED, line_height: float = 4.8):
    pdf.set_text_color(*color)
    pdf.set_font("Segoe", "", size)
    pdf.multi_cell(182, line_height, text)
    pdf.ln(2)


def add_bullets(items: list[str], size: float = 8.5, gap: float = 1.5):
    for item in items:
        y = pdf.get_y()
        pdf.set_fill_color(*CORAL)
        pdf.ellipse(15, y + 1.9, 1.8, 1.8, style="F")
        pdf.set_xy(20, y)
        pdf.set_text_color(*INK)
        pdf.set_font("Segoe", "", size)
        pdf.multi_cell(176, 4.5, item)
        pdf.ln(gap)


def add_screenshot(filename: str, width: float = 180, max_height: float = 145):
    path = SCREENSHOTS / filename
    if not path.is_file():
        add_paragraph(f"Screenshot unavailable: {filename}", 8, CORAL)
        return
    with Image.open(path) as image:
        pixel_width, pixel_height = image.size
    scale = min(width / pixel_width, max_height / pixel_height)
    draw_width, draw_height = pixel_width * scale, pixel_height * scale
    x = (210 - draw_width) / 2
    y = pdf.get_y()
    pdf.set_draw_color(*LINE)
    pdf.rect(x - 1, y - 1, draw_width + 2, draw_height + 2)
    pdf.image(str(path), x=x, y=y, w=draw_width, h=draw_height)
    pdf.set_y(y + draw_height + 4)


def add_panel_page(kicker: str, title: str, purpose: str, screenshot: str, bullets: list[str], width=180, height=135):
    pdf.add_page()
    add_title(kicker, title, purpose)
    add_screenshot(screenshot, width=width, max_height=height)
    add_bullets(bullets, size=8.2, gap=1.0)


def draw_box(x: float, y: float, w: float, h: float, title: str, lines: str, fill, accent):
    pdf.set_fill_color(*fill)
    pdf.set_draw_color(*LINE)
    pdf.rect(x, y, w, h, style="DF")
    pdf.set_fill_color(*accent)
    pdf.rect(x, y, 2.5, h, style="F")
    pdf.set_xy(x + 6, y + 5)
    pdf.set_text_color(*NAVY)
    pdf.set_font("Segoe", "B", 9)
    pdf.multi_cell(w - 10, 5, title)
    pdf.set_x(x + 6)
    pdf.set_text_color(*MUTED)
    pdf.set_font("Segoe", "", 7.3)
    pdf.multi_cell(w - 10, 4.2, lines)


def arrow(x1: float, y: float, x2: float):
    pdf.set_draw_color(*TEAL)
    pdf.set_line_width(1.1)
    pdf.line(x1, y, x2 - 2, y)
    pdf.line(x2 - 5, y - 2, x2 - 2, y)
    pdf.line(x2 - 5, y + 2, x2 - 2, y)


# Cover
pdf.add_page()
pdf.set_fill_color(*NAVY)
pdf.rect(0, 0, 210, 297, style="F")
pdf.set_fill_color(*TEAL)
pdf.rect(14, 20, 12, 2.2, style="F")
pdf.set_xy(14, 28)
pdf.set_text_color(151, 225, 211)
pdf.set_font("Segoe", "B", 9)
pdf.cell(0, 6, "SECURELOOP  /  HACKATHON PROJECT")
pdf.set_xy(14, 43)
pdf.set_text_color(*WHITE)
pdf.set_font("Segoe", "B", 30)
pdf.multi_cell(180, 13, "SwachhChain 2.0")
pdf.set_xy(14, 84)
pdf.set_text_color(136, 225, 209)
pdf.set_font("Segoe", "B", 17)
pdf.multi_cell(180, 8, "Bridging trust, efficiency and sustainability")
pdf.set_xy(14, 105)
pdf.set_text_color(219, 232, 239)
pdf.set_font("Segoe", "", 11)
pdf.multi_cell(178, 6, "A closed, evidence-backed waste journey: report litter, route the response, verify collection, and prove the material reached recovery.")
pdf.set_xy(14, 145)
pdf.set_fill_color(29, 61, 96)
pdf.rect(14, 145, 182, 28, style="F")
pdf.set_xy(20, 151)
pdf.set_text_color(*WHITE)
pdf.set_font("Segoe", "B", 9)
pdf.cell(55, 6, "TRUST")
pdf.cell(55, 6, "EFFICIENCY")
pdf.cell(55, 6, "SUSTAINABILITY")
pdf.set_xy(20, 159)
pdf.set_text_color(190, 213, 224)
pdf.set_font("Segoe", "", 7.5)
pdf.cell(55, 5, "SHA-256 evidence + QR")
pdf.cell(55, 5, "Local AI + optimized route")
pdf.cell(55, 5, "Verified recovery + CO2e")
cover = SCREENSHOTS / "01-dashboard-proof-loop.png"
if cover.is_file():
    pdf.set_y(180)
    add_screenshot("01-dashboard-proof-loop.png", width=174, max_height=78)
pdf.set_xy(14, 273)
pdf.set_text_color(173, 196, 208)
pdf.set_font("Segoe", "", 8)
pdf.cell(180, 5, "Project walkthrough & evidence report  |  Mumbai, Maharashtra  |  20 December 2026")

# Theme, problem, and end-to-end loop
pdf.add_page()
add_title("01 · Theme and problem", "Close the waste-to-recovery loop", "The problem is not only spotting waste; it is ensuring every report is acted on and the final recovery claim can be verified.")
add_paragraph("SecureLoop asks teams to bridge trust, efficiency and sustainability. SwachhChain 2.0 applies that theme to municipal waste operations: citizens contribute local evidence, crews get risk-prioritized work, auditors inspect suspicious claims, and facilities confirm recovered material.")
steps = [
    ("1  REPORT", "Citizen photo, location and local model suggestion"),
    ("2  COLLECT", "Ward queue, simulated bin signals and route"),
    ("3  AUDIT", "Evidence hashes, risk flags and human decision"),
    ("4  RECOVER", "Facility receipt, waste passport and citizen confirmation"),
]
box_w = 43
gap = 3
for index, (heading, body) in enumerate(steps):
    x = 14 + index * (box_w + gap)
    draw_box(x, pdf.get_y() + 2, box_w, 43, heading, body, PALE, [TEAL, CORAL, (153, 132, 210), (104, 163, 112)][index])
    if index < 3:
        arrow(x + box_w, pdf.get_y() + 23, x + box_w + gap)
pdf.ln(53)
add_bullets([
    "Trust: evidence hashes and previous-hash links make report, handover and recovery records tamper-evident; a QR makes a report easy to inspect.",
    "Efficiency: local inference triages photos; spatial clusters and routes combine citizen reports with high-fill simulated bins.",
    "Sustainability: verified destination and received weight connect collection to circular recovery; CO2e is shown as an estimate.",
])
add_paragraph("Outcome: the demo makes both the operational handoff and its proof visible to the citizen, collector, auditor and facility.", 8.5, NAVY)

# Architecture
pdf.add_page()
add_title("02 · Architecture", "One lightweight, local-first operations loop", "Existing projects contributed the model, workflow, heatmap and route ideas; SwachhChain joins them behind one FastAPI service.")
diagram_y = pdf.get_y() + 3
draw_box(14, diagram_y, 53, 43, "React + Vite UI", "Citizen report · collector\nmunicipal · auditor · facility\nTACO & classifier labs", (242, 248, 246), TEAL)
draw_box(78, diagram_y, 53, 43, "FastAPI workflow", "Multipart photo input\nreport, risk, route, passport\nhealth + model endpoints", (242, 248, 246), CORAL)
draw_box(142, diagram_y, 54, 43, "SQLite + IDLI", "Reports, credits, passports\nSHA-256 previous-hash chain\nlocal QR proofs", (242, 248, 246), (146, 132, 206))
arrow(67, diagram_y + 21, 78)
arrow(131, diagram_y + 21, 142)
row2 = diagram_y + 58
draw_box(14, row2, 53, 46, "Local vision", "MobileNetV2 classifier\n+ optional YOLO-seg TACO\nCPU, no cloud AI key", (244, 247, 252), (97, 146, 196))
draw_box(78, row2, 53, 46, "Efficient routing", "2-opt fallback\noptional OR-Tools TSP\nOSRM road geometry", (244, 247, 252), TEAL)
draw_box(142, row2, 54, 46, "City data surfaces", "Leaflet + heat layer\nTACO COCO masks\nsimulated IoT fill feed", (244, 247, 252), CORAL)
arrow(67, row2 + 23, 78)
arrow(131, row2 + 23, 142)
pdf.set_y(row2 + 55)
add_paragraph("The frontend has no AI provider key. The MobileNetV2 and TACO detector run in the local API process. OpenStreetMap tiles and optional public OSRM directions are network services; the IoT sensors are explicitly simulated.", 8.5)
pdf.set_text_color(*NAVY)
pdf.set_font("Segoe", "B", 9)
pdf.cell(0, 6, "Technology stack")
pdf.ln(7)
for line in [
    "Frontend: React 18, Vite, Tailwind CSS, Leaflet, Leaflet.heat, OpenStreetMap",
    "Backend: Python FastAPI, SQLite/WAL, local uploads, hashlib SHA-256, QR generation",
    "Vision: MobileNetV2 CPU classifier; Ultralytics YOLO-seg TACO detector (optional runtime)",
    "Routing: local 2-opt, optional OR-Tools; OSRM public road router if reachable",
]:
    add_paragraph("- " + line, 8)

# Dashboard overview
add_panel_page(
    "03 · Municipal dashboard",
    "Command center: one view across the loop",
    "The overview answers what is open, where it is, who should act next, and what verified recovery has been recorded.",
    "01-dashboard-proof-loop.png",
    [
        "Four workflow cards send judges directly to report, collect/prove, audit and recovery steps.",
        "KPI cards summarize open pickups, audit holds, verified recovery/CO2e estimates and citizen credits.",
        "The Mumbai hotspot map combines citizen reports, spatial clusters, simulated IoT bins and an optional heat layer.",
        "The priority queue sorts by risk/volume; report rows open their evidence and ledger proof.",
    ],
    width=180,
    height=133,
)

# Dashboard impact panel
add_panel_page(
    "04 · Resource efficiency",
    "Hotspots, recovery streams and monsoon watch",
    "This panel pairs the spatial response with the downstream material and ward context.",
    "02-dashboard-operations-impact.png",
    [
        "Hotspot clusters group nearby reports; the route optimizer includes open reports and bins above the fill threshold.",
        "When the public OSRM endpoint responds, the map shows road geometry; otherwise 2-opt reports a straight-line estimate.",
        "The composition chart counts reports by source category; circular-stream pills show where collected batches were sent.",
        "Monsoon/drain-risk scores are a simulated baseline from rainfall input and ward backlog, not a live weather forecast.",
    ],
    width=180,
    height=135,
)

# Citizen reporting
add_panel_page(
    "05 · Step 1 — Citizen",
    "Report waste with local evidence",
    "A report carries a photo, coordinates, an optional citizen volume estimate and a model suggestion that a person can correct.",
    "03-citizen-report.png",
    [
        "JPG/PNG/WEBP upload is checked, duplicate image hashes are rejected, and MobileNetV2 classifies locally.",
        "The model supports Dry, E-waste, Plastic and Wet in the current manifest; low-confidence cases go to human review.",
        "Location can use browser GPS or manually editable coordinates; the app records a citizen-provided volume estimate.",
        "Credits are staged: +2 for a report, +8 on verified collection, and a citizen-confirmation bonus closes the loop.",
    ],
    width=147,
    height=177,
)

# Collection flow
add_panel_page(
    "06 · Step 2 — Collector",
    "Plan, verify and prove a pickup",
    "Collectors work from a risk-ranked queue and a combined citizen-report / simulated-bin route.",
    "12-collector-live-view.png",
    [
        "The demo feed has six simulated fill sensors; currently high-fill bins appear as route candidates. No physical hardware is connected.",
        "A collector verifies a report before closing it. The collection proof captures collector, recovery destination, weight/GPS fields and an optional cleanup photo.",
        "The after-cleanup photo hash and destination are added to the audit trail; a successful handover releases the staged citizen credits.",
        "OR-Tools is optional; the default local route planner is 2-opt with a public OSRM road-route attempt.",
    ],
    width=180,
    height=132,
)

# Audit screen
add_panel_page(
    "07 · Step 3 — Fraud and audit",
    "Flag anomalies; keep the decision human",
    "Evidence-risk signals are triage inputs, not an automatic fraud verdict.",
    "05-fraud-and-audit.png",
    [
        "The fraud engine can flag GPS mismatch, quantity anomalies and perceptually near-duplicate photo evidence.",
        "The controlled ghost-pickup demo contrasts a suspicious claim with a legitimate pickup and passport.",
        "Audit holds keep claims visible for a municipal decision; a reviewer can reject or resolve a claim.",
        "Contractor reliability and dispute panels support accountability across repeated work.",
    ],
    width=170,
    height=142,
)

# Passports
add_panel_page(
    "08 · Step 4 — Waste passport",
    "Follow material to a verified facility",
    "The passport records the handoff from street collection to facility receipt, rather than stopping at a marked pickup.",
    "06-waste-passports.png",
    [
        "Each batch includes a digital ID, material stream, origin report, recovery destination and facility confirmation.",
        "The demo shows 2 verified batches: 17.7 kg incoming and 16.3 kg reported recovered (7.9% processing loss).",
        "The 14.2 kg CO2e figure is a modelled estimate based on category coefficients, not a certified lifecycle assessment.",
        "Facility-receipt events join the same ledger, and citizens can confirm the cleanup after collection.",
    ],
    width=170,
    height=140,
)

# Fraud/collector screenshot not unique? okay.
# Local classifier/model card
add_panel_page(
    "09 · Local AI model",
    "MobileNetV2: offline household-waste triage",
    "The bundled model is separate from TACO's object-level litter detector.",
    "10-local-classifier-model-card.png",
    [
        "The current checkpoint classifies Dry, E-waste, Plastic and Wet; the API runs the weights on CPU with no cloud model key.",
        "The current manifest records 98.0% validation accuracy and 96.83% test accuracy.",
        "The original MobileNet checkpoint does not record the number of training images, so the training-data volume is unknown and is not guessed here.",
        "The 60% confidence threshold is a demo review gate, not a calibrated guarantee. This model has no non-waste class and does not estimate volume.",
    ],
    width=137,
    height=186,
)

# TACO dataset explorer
add_panel_page(
    "10 · TACO field-litter data",
    "Ground-truth objects in context",
    "Unlike the city classifier, TACO identifies fine-grained litter instances and their masks in real-world scenes.",
    "08-taco-dataset-ground-truth.png",
    [
        "The bundled COCO annotations cover 1,500 images, 4,784 instances and 60 original category labels.",
        "The gallery overlays TACO ground-truth masks on public TACO-hosted previews; these are annotations, not model predictions.",
        "The included map_10 class map groups sparse source labels into 10 broader classes for the detector.",
        "Image bytes are not mirrored in this app; the gallery uses the TACO image host and carries dataset attribution.",
    ],
    width=178,
    height=130,
)

# TACO trained model
add_panel_page(
    "11 · TACO instance segmentation",
    "YOLO-seg detector: fine-grained street litter",
    "A separately trained Ultralytics segmentation checkpoint is wired into the TACO lab. Its scores are useful for a demo, but show why human review still matters.",
    "09-taco-model-taxonomy.png",
    [
        "The trained model exposes 10 mapped litter groups (for example Bottle, Can, Cigarette, Cup and Plastic bag + wrapper).",
        "Saved held-out metrics: box mAP50 19.2%, mask mAP50 18.7%, box mAP50–95 13.1%, mask mAP50–95 11.0%.",
        "Saved precision/recall are about 44.8% / 23.6%; test-split image count was not included in the manifest.",
        "These are checkpoint-manifest values, not independently re-evaluated in this report. Do not claim production-grade street detection.",
    ],
    width=178,
    height=130,
)

# Trust ledger
add_panel_page(
    "12 · Evidence and integrity",
    "IDLI: every handover leaves a verifiable link",
    "IDLI means Immutable Data Ledger & Integrity in the UI; technically this is a local SHA-256 hash chain, not a public blockchain.",
    "14-trust-ledger-live.png",
    [
        "Report image bytes, handovers, cleanup-photo hashes, recovery destination and citizen confirmation are linked to the previous ledger hash.",
        "QRs open a report proof view or a public bin reporting flow; the tamper demo edits a copy and confirms the production chain remains intact.",
        "Duplicate evidence checks and audit flags help prevent credit farming and expose suspicious claims.",
        "SQLite is locally writable by an operator; this is tamper-evident application logging, not a decentralized or hardware-secured ledger.",
    ],
    width=180,
    height=135,
)

# Architecture / data limits
pdf.add_page()
add_title("13 · Data, metrics and honest limits", "What the demo proves—and what it does not", "The strongest judge story is an end-to-end working loop with transparent model and simulation boundaries.")
architecture_y = pdf.get_y() + 2
draw_box(14, architecture_y, 87, 38, "SecureLoop proof path", "Citizen evidence -> local classification -> risk triage -> collection proof -> facility passport -> citizen closeout", (242, 248, 246), TEAL)
draw_box(109, architecture_y, 87, 38, "Shared stack", "React/Vite/Leaflet -> FastAPI -> SQLite + SHA-256; local MobileNetV2 + TACO YOLO-seg; OSRM/2-opt route", (242, 248, 246), CORAL)
pdf.set_y(architecture_y + 43)
pdf.ln(49)
add_bullets([
    "Demo seed data: 8 city reports, 6 simulated IoT bins, seeded collectors/facilities and two recovery passports. Sensor values are generated in memory, not received from real bins.",
    "MobileNet training set image count is not recorded in the supplied checkpoint/manifest. Its saved test score is reported above; do not infer dataset size from model-file size.",
    "TACO base annotations contain 1,500 scenes and 4,784 litter instances. The exact train/validation/test counts used for the YOLO-seg artifact are not recorded in its manifest.",
    "TACO scores are modest; image previews require internet to the TACO host. The local segmentation weights and MobileNet weights run without an AI API key.",
    "The 2-opt/OSRM route savings, volume-to-mass and CO2e coefficients, and monsoon risk are demo estimates. Recalibrate with municipal fleet, facility and emissions data before operational use.",
    "The role selector is a demo view switch, not production authentication/RBAC. Free-host SQLite/uploads may be ephemeral; local execution is the reliable presentation setup.",
])
pdf.set_y(max(pdf.get_y() + 2, 235))
pdf.set_fill_color(*NAVY)
pdf.rect(14, pdf.get_y(), 182, 28, style="F")
pdf.set_xy(20, pdf.get_y() + 5)
pdf.set_text_color(*WHITE)
pdf.set_font("Segoe", "B", 10)
pdf.cell(0, 6, "SecureLoop takeaway")
pdf.set_xy(20, pdf.get_y() + 7)
pdf.set_text_color(210, 228, 236)
pdf.set_font("Segoe", "", 8)
pdf.multi_cell(170, 4.4, "A report is not the outcome. The outcome is a verified, efficiently routed, traceable recovery event.")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
pdf.output(str(OUTPUT))
print(f"Wrote {OUTPUT}")
