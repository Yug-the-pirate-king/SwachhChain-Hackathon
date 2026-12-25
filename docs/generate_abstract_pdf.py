"""Generate the SwachhChain 2.0 Hackathon Abstract PDF."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "SWACHHCHAIN_PROJECT_ABSTRACT.pdf"
FONT_REGULAR = Path("C:/Windows/Fonts/segoeui.ttf")
FONT_BOLD = Path("C:/Windows/Fonts/segoeuib.ttf")

NAVY = (16, 40, 73)
TEAL = (45, 158, 138)
CORAL = (233, 121, 83)
INK = (38, 55, 48)
MUTED = (96, 112, 103)
PALE = (243, 248, 245)
PALE_BLUE = (240, 245, 252)
LINE = (218, 228, 222)
WHITE = (255, 255, 255)


class AbstractPDF(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_draw_color(*LINE)
        self.line(15, 12, 195, 12)
        self.set_xy(15, 6)
        self.set_text_color(*MUTED)
        self.set_font("Segoe", "B", 7.5)
        self.cell(110, 5, "SWACHHCHAIN 2.0  ·  PROJECT ABSTRACT")
        self.set_font("Segoe", "", 7.5)
        self.cell(70, 5, "Track: Sustainability", align="R")
        self.set_y(18)

    def footer(self):
        self.set_y(-12)
        self.set_draw_color(*LINE)
        self.line(15, self.get_y(), 195, self.get_y())
        self.set_y(-9.5)
        self.set_text_color(*MUTED)
        self.set_font("Segoe", "", 7.5)
        self.cell(120, 5, "SwachhChain 2.0 · Mumbai Proof-of-Outcome & Predictive Waste Intelligence")
        self.cell(60, 5, f"Page {self.page_no()}", align="R")


pdf = AbstractPDF(format="A4")
pdf.set_margins(15, 20, 15)
pdf.set_auto_page_break(auto=True, margin=16)
pdf.add_font("Segoe", "", str(FONT_REGULAR))
pdf.add_font("Segoe", "B", str(FONT_BOLD))
pdf.set_title("SwachhChain 2.0 — Project Abstract")
pdf.set_author("SwachhChain Hackathon Team")


def add_section_heading(num: str, title: str):
    if pdf.get_y() > 252:
        pdf.add_page()
    pdf.ln(2)
    y = pdf.get_y()
    pdf.set_fill_color(*TEAL)
    pdf.rect(15, y + 1.2, 2.5, 5.2, style="F")
    pdf.set_xy(20, y)
    pdf.set_text_color(*NAVY)
    pdf.set_font("Segoe", "B", 11.5)
    pdf.cell(175, 7, f"{num}. {title}" if num else title)
    pdf.ln(8)


def add_sub_heading(title: str):
    if pdf.get_y() > 260:
        pdf.add_page()
    pdf.set_text_color(*TEAL)
    pdf.set_font("Segoe", "B", 9.5)
    pdf.cell(180, 5.5, title)
    pdf.ln(6)


def add_paragraph(text: str, size: float = 9.0, color=INK, line_height: float = 4.8):
    pdf.set_text_color(*color)
    pdf.set_font("Segoe", "", size)
    pdf.multi_cell(180, line_height, text)
    pdf.ln(2)


def add_bullets(items: list[tuple[str, str]], size: float = 8.8, gap: float = 1.5):
    for lead, body in items:
        if pdf.get_y() > 266:
            pdf.add_page()
        y = pdf.get_y()
        pdf.set_fill_color(*CORAL)
        pdf.ellipse(16.5, y + 1.8, 1.8, 1.8, style="F")
        pdf.set_xy(21, y)
        pdf.set_text_color(*INK)
        pdf.set_font("Segoe", "", size)
        text = f"**{lead}:** {body}" if lead else body
        pdf.multi_cell(174, 4.6, text, markdown=True)
        pdf.ln(gap)


def add_callout(kicker: str, body: str, bg=PALE, accent=TEAL):
    y = pdf.get_y()
    pdf.set_font("Segoe", "", 8.7)
    lines = pdf.multi_cell(168, 4.5, body, dry_run=True, output="LINES")
    box_h = 11 + len(lines) * 4.5
    if y + box_h > 274:
        pdf.add_page()
        y = pdf.get_y()
    pdf.set_fill_color(*bg)
    pdf.set_draw_color(*LINE)
    pdf.rect(15, y, 180, box_h, style="FD")
    pdf.set_fill_color(*accent)
    pdf.rect(15, y, 3, box_h, style="F")
    pdf.set_xy(21, y + 3)
    pdf.set_text_color(*accent)
    pdf.set_font("Segoe", "B", 7.8)
    pdf.cell(170, 4.5, kicker.upper())
    pdf.set_xy(21, y + 8)
    pdf.set_text_color(*INK)
    pdf.set_font("Segoe", "", 8.7)
    pdf.multi_cell(170, 4.5, body)
    pdf.set_y(y + box_h + 4)


# --- Page 1: Hero Banner, Track & Executive Summary ---
pdf.add_page()
pdf.set_fill_color(*NAVY)
pdf.rect(0, 0, 210, 44, style="F")
pdf.set_xy(15, 10)
pdf.set_text_color(*TEAL)
pdf.set_font("Segoe", "B", 8.5)
pdf.cell(180, 5, "PROJECT ABSTRACT  ·  SECURELOOP HACKATHON")
pdf.set_xy(15, 16)
pdf.set_text_color(*WHITE)
pdf.set_font("Segoe", "B", 20)
pdf.cell(180, 9, "SwachhChain 2.0")
pdf.set_xy(15, 26.5)
pdf.set_text_color(210, 224, 238)
pdf.set_font("Segoe", "", 10)
pdf.cell(180, 6, "Forensic Proof-of-Cleanup & Predictive Urban Waste Intelligence for Mumbai")

pdf.set_y(50)
add_callout(
    "Recommended Track: Sustainability (Secondary Synergy: Open Innovation)",
    "SwachhChain 2.0 directly addresses urban solid-waste management, circular material recovery (MRFs, compost plants, e-waste/hazmat facilities), phantom-tonnage fraud prevention, CO2e reduction, and monsoon stormwater drain-clogging prevention.",
    bg=PALE,
    accent=TEAL,
)

add_section_heading("", "Executive Summary")
add_paragraph(
    "Urban municipalities face two interconnected failures in waste management: reactive, unverified cleanup operations "
    "(vulnerable to camera-pan spoofing, out-of-time photo replays, phantom tonnage billing, and contractor collusion) and a "
    "lack of predictive visibility into where and why garbage accumulates. SwachhChain 2.0 is a full-stack civic "
    "waste-intelligence platform for Mumbai that closes the loop across citizen reporting, offline AI classification, "
    "cryptographic SHA-256 ledgering, and cradle-to-grave Waste Passports. We elevate this with four forensic & operational "
    "AI breakthroughs - Geometric Proof-of-Cleanup, Single-Photo 3D Volumetrics, Open-Set Solar-Physics Replay Gating, and "
    "Collusion-Ring Graph ML + Capacitated Routing - paired with an XGBoost + GeoPandas 24-72-hour hotspot forecaster."
)

add_section_heading("1", "Problem Clarity and Relevance")
add_bullets([
    ("Camera-Pan & Replay Spoofing", "GPS has 10-30 m urban drift and dHash only catches exact/near-identical files; dishonest collectors can step 2 m sideways onto clean pavement or replay a clean photo from a different time of day."),
    ("Phantom Tonnage & Drain Blindness", "Manual weight claims let contractors bill 90 kg for a 15 kg pile, while generic detectors miss mixed street piles adjacent to stormwater drain grates."),
    ("Spam, Collusion Rings & Reactive Dispatch", "Classifiers without a non-waste gate mislabel selfies/screens as trash, hardcoded fraud thresholds miss coordinated citizen-contractor rings, and reactive cleanups ignore root causes."),
])

add_section_heading("2", "Originality and Innovation — 4 Core Breakthroughs")
add_bullets([
    ("1. Geometric Proof-of-Cleanup (XFeat + MAGSAC++ + DINOv2-Small)", "Masks out the waste pile, matches static background landmarks (curbs, tiles, walls, drain grates) between Before and After photos using XFeat (~5 MB, ~250 ms CPU), aligns viewpoints via OpenCV MAGSAC++ RANSAC Homography, and compares DINOv2-Small patch embeddings inside the warped mask to prove physical removal."),
    ("2. Single-Photo 3D Volumetrics & Drain Assay (YOLOE-s-seg + Depth Anything V2)", "YOLOE-s-seg (~30 MB) generates zero-shot open-vocabulary masks for mixed piles and nearby storm drain grates. Depth-Anything-V2-Metric-Outdoor-Small (~98 MB) fits a RANSAC ground plane to surrounding pavement and integrates pixel height into 3D volume (L) and a physics-bounded weight envelope [W_min, W_max]."),
    ("3. Open-Set Spam & Solar-Physics Replay Gate (MobileCLIP-S1 + Astral/Pysolar)", "MobileCLIP-S1 (~85 MB, ~50 ms CPU) runs zero-shot cosine gates to reject non-waste photos and screen-recapture spoofs. Astral/pysolar computes Mumbai's exact solar elevation and azimuth for (lat, lon, timestamp) to catch out-of-time clean-photo replays."),
    ("4. Collusion-Ring Graph ML & Drain-Risk CVRP (NetworkX + Isolation Forest + SHAP + OR-Tools)", "Models Citizen <-> Report <-> Collector <-> Facility as a bipartite graph, flagging collusion rings via Isolation Forest + SHAP, and upgrades routing to Capacitated VRP (CVRP) using 3D-estimated weights, drain proximity, and live Open-Meteo rain forecasts."),
])

# --- Page 2: Predictive AI/ML, Feasibility & Impact ---
pdf.add_page()
add_section_heading("3", "Meaningful Application of AI / ML & Predictive Forecasting")

add_sub_heading("A. Implemented Foundation + Forensic AI Pipeline")
add_paragraph(
    "Built on an operational FastAPI + SQLite (WAL) + React/Leaflet prototype already featuring offline MobileNetV2 waste "
    "classification (Dry, E-waste, Plastic, Wet), TACO COCO exploration, dHash/geofence fraud triage, Waste Passports, "
    "and a tamper-evident SHA-256 hash chain, the 4 forensic modules turn every photo into verifiable physical and "
    "environmental telemetry running locally on CPU."
)

add_sub_heading("B. Predictive Hotspot & Accumulation Engine (XGBoost + GeoPandas + Folium/Leaflet)")
add_paragraph(
    "To shift municipalities from reactive cleanup to preventive intervention, the forecasting model analyzes: "
    "(1) historical waste reports & accumulation frequency, (2) population and footfall proxies, (3) proximity to markets, "
    "railway stations, and commercial areas, (4) collection frequency, and (5) weather/rainfall patterns, time of day, and day of week."
)
add_bullets([
    ("Hotspot Recurrence Prediction", "Predicts the probability of a new or returning waste hotspot developing in a specific micro-zone."),
    ("24-72-Hour Accumulation Forecast", "Short-horizon volume and incident forecasts to stage collection fleets before bins overflow."),
    ("Neighbourhood Risk Heatmap", "Interactive spatial risk layers rendered with GeoPandas and Leaflet/Folium."),
    ("Automatic Priority Ranking", "Ranks wards and micro-zones automatically for municipal intervention."),
    ("Root-Cause Intervention Alerts", "Flags locations where repeated cleanups fail to solve recurrence, distinguishing between areas needing higher collection frequency vs. permanent structural fixes (additional bins or schedule changes)."),
])

add_section_heading("4", "Technical Feasibility and Implementation Approach")
add_bullets([
    ("Edge & CPU-First Footprint", "XFeat (~5 MB), YOLOE-s-seg (~30 MB), Depth-Anything-V2-Small (~98 MB), MobileCLIP-S1 (~85 MB), and DINOv2-Small run locally on CPU without external AI API keys, eliminating per-request cloud inference costs."),
    ("End-to-End Operational Loop", "CV outputs (3D weight envelope [W_min, W_max], drain-grate proximity, geometric verification score) feed directly into SQLite, NetworkX/Isolation Forest + SHAP audit triage, and OR-Tools CVRP dispatch."),
    ("Spatial-Temporal Forecasting", "GeoPandas aggregates reports and urban POI layers onto ward/hex grids; XGBoost ingests time-series lag features and Open-Meteo rainfall data to serve 24h/48h/72h Leaflet heatmap overlays."),
])

add_section_heading("5", "Potential Impact, Scalability & Future Vision")
add_bullets([
    ("Measurable Civic Impact", "Eliminates camera-pan spoofs, photo replays, and phantom-tonnage billing; increases verified MRF/compost recovery (kg) and CO2e savings; cuts fuel via CVRP; and protects monsoon-critical storm drains."),
    ("Scalability", "City-agnostic ward/grid architecture scales to any Indian Urban Local Body (ULB) by swapping ward GeoJSONs, depot coordinates, and weather feeds on PostgreSQL/PostGIS + object storage."),
])

add_callout(
    "Long-Term Vision: Citywide Heatmap, Sewage & Urban Water AI",
    "Beyond a dynamic citywide garbage heatmap, the same spatio-temporal ML, depth/segmentation, and sensor-fusion architecture will expand to AI-managed sewage and urban water systems - monitoring stormwater drains, predicting sewage chokepoints, detecting waterlogging early, and uniting sanitation and water-management teams on one civic intelligence platform.",
    bg=PALE_BLUE,
    accent=NAVY,
)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
pdf.output(str(OUTPUT))
print(f"Generated {OUTPUT}")
